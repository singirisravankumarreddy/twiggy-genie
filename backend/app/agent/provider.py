"""Configurable LLM provider selector + OpenAI-compatible client + honest local tool-using fallback.

When GEMINI_API_KEY is configured, Gemini (google-genai) runs as the primary provider.
When OPENAI_COMPAT_API_KEY is configured and LLM_PROVIDER=openai_compatible, it runs via httpx.
When NO API key is present in the environment, a transparent local MCP-tool-calling
intent engine executes real MCP tools (never mocked responses) so the app and
evaluation suite remain testable offline.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Callable, Optional

import httpx

from app.agent.gemini_provider import run_gemini_turn
from app.agent.mcp_bridge import MCP_TOOL_SPECS, MCPToolRunner
from app.core.config import get_settings
from app.core.constants import ALLERGEN_ALIASES
from app.models.user import User

logger = logging.getLogger(__name__)


def active_provider_name() -> str:
    settings = get_settings()
    if settings.llm_provider.lower() == "openai_compatible" and settings.openai_compat_api_key.strip():
        return "openai_compatible"
    if settings.gemini_api_key.strip() and not settings.gemini_api_key.startswith("your-"):
        return "gemini"
    if settings.openai_compat_api_key.strip():
        return "openai_compatible"
    return "local_tool_router"


def run_openai_compatible_turn(
    *,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
    tool_runner: MCPToolRunner,
    allow_place_order: bool,
    high_value_confirm: bool,
    on_trace: Optional[Callable[[dict[str, Any]], None]] = None,
    max_rounds: int = 8,
) -> dict[str, Any]:
    settings = get_settings()
    url = settings.openai_compat_base_url.rstrip("/") + "/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.openai_compat_api_key}",
        "Content-Type": "application/json",
    }
    tools = [
        {
            "type": "function",
            "function": {
                "name": s["name"],
                "description": s["description"],
                "parameters": s["parameters"],
            },
        }
        for s in MCP_TOOL_SPECS
    ]
    messages: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
    for h in history[-14:]:
        messages.append({"role": h["role"], "content": h.get("content", "")})
    messages.append({"role": "user", "content": user_message})

    prompt_tokens = 0
    output_tokens = 0
    final_text = ""

    with httpx.Client(timeout=45.0) as client:
        for _ in range(max_rounds):
            resp = client.post(
                url,
                headers=headers,
                json={
                    "model": settings.openai_compat_model,
                    "messages": messages,
                    "tools": tools,
                    "tool_choice": "auto",
                    "temperature": 0.2,
                },
            )
            resp.raise_for_status()
            payload = resp.json()
            usage = payload.get("usage") or {}
            prompt_tokens += int(usage.get("prompt_tokens", 0) or 0)
            output_tokens += int(usage.get("completion_tokens", 0) or 0)

            msg = payload["choices"][0]["message"]
            messages.append(msg)
            tool_calls = msg.get("tool_calls") or []
            if not tool_calls:
                final_text = (msg.get("content") or "").strip()
                break

            for tc in tool_calls:
                tname = tc["function"]["name"]
                try:
                    targs = json.loads(tc["function"].get("arguments") or "{}")
                except json.JSONDecodeError:
                    targs = {}

                if tname == "place_order" and not allow_place_order:
                    result_data = {
                        "ok": False,
                        "error": "Blocked: explicit user confirmation required after preview_order.",
                    }
                    trace = {
                        "id": "tr_guard",
                        "tool_name": tname,
                        "arguments": targs,
                        "status": "error",
                        "duration_ms": 0,
                        "summary": "Blocked: explicit user confirmation required",
                        "result_preview": result_data,
                    }
                    tool_runner.traces.append(trace)
                    if on_trace:
                        on_trace(trace)
                else:
                    if tname == "place_order" and high_value_confirm:
                        targs["high_value_confirmed"] = True
                    result_data, trace = tool_runner.call(tname, targs)
                    if on_trace:
                        on_trace(trace)

                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": tc["id"],
                        "content": json.dumps(result_data),
                    }
                )

    return {
        "text": final_text or "Done! Let me know what you'd like to do next.",
        "provider": "openai_compatible",
        "model": settings.openai_compat_model,
        "prompt_tokens": prompt_tokens,
        "output_tokens": output_tokens,
        "estimated_cost_usd": round((prompt_tokens * 0.1 + output_tokens * 0.3) / 1_000_000.0, 6),
    }


# ---------------------------------------------------------------------------
# Deterministic Local MCP Tool Router (used ONLY when no LLM API key is set)
# ---------------------------------------------------------------------------

_CUISINE_KEYWORDS = {
    "south indian": "South Indian",
    "dosa": "South Indian",
    "idli": "South Indian",
    "upma": "South Indian",
    "north indian": "North Indian",
    "paneer": "North Indian",
    "dal": "North Indian",
    "naan": "North Indian",
    "biryani": "Biryani",
    "chinese": "Chinese",
    "noodles": "Chinese",
    "fried rice": "Chinese",
    "manchurian": "Chinese",
    "street food": "Street Food",
    "chaat": "Street Food",
    "dessert": "Desserts",
    "sweet": "Desserts",
    "mithai": "Desserts",
    "gulab": "Desserts",
    "seafood": "Seafood",
    "prawn": "Seafood",
    "fish": "Seafood",
    "healthy": "Healthy",
    "salad": "Healthy",
    "light": "Healthy",
}


def _extract_price(text: str) -> Optional[float]:
    m = re.search(r"(?:under|below|less\s+than|max|within|budget)\s*(?:₹|rs\.?|inr)?\s*(\d{2,5})", text, re.I)
    if m:
        return float(m.group(1))
    m2 = re.search(r"₹\s*(\d{2,5})", text)
    if m2:
        return float(m2.group(1))
    return None


def _extract_eta(text: str) -> Optional[int]:
    m = re.search(r"(?:in|within|under|less\s+than)\s*(\d{1,3})\s*(?:min|mins|minutes)", text, re.I)
    if m:
        return int(m.group(1))
    return None


def _extract_quantity(text: str) -> Optional[int]:
    word_map = {
        "one": 1, "ek": 1, "two": 2, "do": 2, "for two": 2, "three": 3, "teen": 3,
        "four": 4, "five": 5, "ten": 10,
    }
    m = re.search(r"\b(\d{1,2})\s*(?:x|portions?|plates?|bowls?|biryanis?|orders?|items?|paneer)?\b", text, re.I)
    # Avoid matching prices or minutes
    if re.search(r"(?:order|add|get|want|make\s+it)\s+(\d{1,2})\b", text, re.I):
        return int(re.search(r"(?:order|add|get|want|make\s+it)\s+(\d{1,2})\b", text, re.I).group(1))
    low = text.lower()
    for word, val in word_map.items():
        if re.search(rf"\b{re.escape(word)}\b", low) and any(
            k in low for k in ["make it", "for two", "order", "add", "portions", "plate", "biryani"]
        ):
            return val
    return None


def _detect_allergen_conflict_in_request(text: str, user: User) -> Optional[str]:
    low = text.lower()
    user_allergens = set(user.allergens or [])
    if not user_allergens:
        return None
    for term, canonical in ALLERGEN_ALIASES.items():
        if canonical in user_allergens and re.search(rf"\b{re.escape(term)}\b", low):
            # Ignore negations like "no peanuts", "without dairy", "allergic to soy"
            if re.search(rf"(?:no|without|avoid|free|allergic\s+to|bina)\s+(?:\w+\s+)?{re.escape(term)}", low):
                continue
            return canonical
    return None


def _ordinal_index(text: str) -> Optional[int]:
    low = text.lower()
    if any(k in low for k in ["first", "1st", "option 1", "#1"]):
        return 0
    if any(k in low for k in ["second", "2nd", "option 2", "#2"]):
        return 1
    if any(k in low for k in ["third", "3rd", "option 3", "#3"]):
        return 2
    if any(k in low for k in ["fourth", "4th", "option 4", "#4"]):
        return 3
    if any(k in low for k in ["fifth", "5th", "option 5", "#5"]):
        return 4
    return None


def run_local_tool_router_turn(
    *,
    user: User,
    user_message: str,
    context: dict[str, Any],
    tool_runner: MCPToolRunner,
    allow_place_order: bool,
    high_value_confirm: bool,
    confirmation_id: Optional[str],
    on_trace: Optional[Callable[[dict[str, Any]], None]] = None,
) -> dict[str, Any]:
    """Deterministic MCP-tool-calling router used only when no LLM API key is configured."""
    low = user_message.strip().lower()

    def invoke(name: str, args: dict[str, Any]) -> dict[str, Any]:
        data, trace = tool_runner.call(name, args)
        if on_trace:
            on_trace(trace)
        return data

    # 1. Explicit order placement confirmation
    if allow_place_order and (confirmation_id or context.get("pending_confirmation_id")):
        cid = confirmation_id or context.get("pending_confirmation_id")
        res = invoke(
            "place_order",
            {"confirmation_id": cid, "high_value_confirmed": high_value_confirm},
        )
        if res.get("ok"):
            return {
                "text": (
                    f"Your order **{res['order_id']}** from **{res['restaurant_name']}** has been placed! "
                    f"Total: **₹{res['total']:.0f}** · ETA: **~{res['eta_minutes']} min** · Status: `{res['status']}`.\n"
                    f"You can track it live anytime by asking \"Track my order\" or opening Orders."
                ),
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        return {
            "text": f"I couldn't place the order: {res.get('error', 'Confirmation required.')}",
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    # 2. Track order
    if any(k in low for k in ["track", "status", "where is my order", "my order status", "order kaha"]):
        m_id = re.search(r"(ORD-[A-Z0-9]{6,12})", user_message, re.I)
        res = invoke("track_order", {"order_id": m_id.group(1).upper()} if m_id else {})
        if res.get("ok"):
            return {
                "text": (
                    f"Order **{res['order_id']}** from **{res['restaurant_name']}** is currently "
                    f"**{res['status']}** (ETA ~{res['eta_minutes']} min, Total ₹{res['total']:.0f})."
                ),
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        return {
            "text": "I couldn't find an active order to track yet. Try placing an order first!",
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    # 3. Cancel order
    if "cancel" in low and ("order" in low or "ord-" in low):
        m_id = re.search(r"(ORD-[A-Z0-9]{6,12})", user_message, re.I)
        target_id = m_id.group(1).upper() if m_id else None
        if not target_id:
            latest = invoke("track_order", {})
            target_id = latest.get("order_id") if latest.get("ok") else None
        if not target_id:
            return {
                "text": "Which order ID would you like to cancel? I couldn't find an active order.",
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        res = invoke("cancel_order", {"order_id": target_id})
        msg = (
            f"Order **{res['order_id']}** has been cancelled."
            if res.get("ok")
            else f"Could not cancel order: {res.get('error')}"
        )
        return {
            "text": msg,
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    # 4. View cart
    if any(k in low for k in ["view cart", "show cart", "what's in my cart", "my cart", "check cart"]):
        cart = invoke("view_cart", {})
        if not cart.get("items"):
            return {
                "text": "Your cart is currently empty. Tell me what you're craving and I'll find safe options!",
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        lines = [f"- **{i['dish_name']}** × {i['quantity']} — ₹{i['line_total']:.0f}" for i in cart["items"]]
        return {
            "text": (
                f"Your cart from **{cart['restaurant_name']}**:\n"
                + "\n".join(lines)
                + f"\n\nTotal: **₹{cart['total']:.0f}** (ETA ~{cart['eta_minutes']} min)."
            ),
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    # 5. Preview / Checkout request
    if any(k in low for k in ["place order", "place the order", "checkout", "preview order", "preview", "buy now", "confirm order"]):
        preview = invoke("preview_order", {"high_value_confirmed": high_value_confirm})
        if not preview.get("ok"):
            return {
                "text": f"I couldn't preview your order: {preview.get('error', 'Your cart is empty.')}",
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        hv_note = (
            f"\n\n⚠️ **High-value alert:** This order exceeds ₹2,000 (₹{preview['total']:.0f}). "
            f"Please explicitly confirm again to proceed."
            if preview.get("requires_high_value_confirm")
            else ""
        )
        return {
            "text": (
                f"Here's your order preview from **{preview['restaurant_name']}** "
                f"(Total **₹{preview['total']:.0f}**, ETA **~{preview['eta_minutes']} min**). "
                f"Click **Confirm & Place Order** or reply \"yes, confirm\" to place it.{hv_note}"
            ),
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    # 6. Ambiguous short requests -> ask ONE clarifying question
    last_dishes = context.get("last_dishes") or []
    if low in {"something nice", "anything", "surprise me", "food", "hungry", "i am hungry", "order food", "kuch bhi"}:
        return {
            "text": (
                f"I'd love to help! What cuisine or mood are you in for in **{user.city}**, "
                f"and what's your budget (your default is ₹{user.default_budget:.0f})?"
            ),
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }

    if re.fullmatch(r"(make it (two|2|three|3)|add (it|that|this)|double it)", low):
        cart = invoke("view_cart", {})
        if not cart.get("items") and not last_dishes:
            return {
                "text": "Which dish would you like me to add two portions of? Your cart is empty right now.",
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        target_dish = cart["items"][0]["dish_id"] if cart.get("items") else last_dishes[0]["id"]
        qty = _extract_quantity(low) or 2
        if cart.get("items"):
            # Increment by qty - existing
            add_qty = max(1, qty - int(cart["items"][0]["quantity"]))
        else:
            add_qty = qty
        res = invoke("add_to_cart", {"dish_id": target_dish, "quantity": add_qty})
        if res.get("ok"):
            preview = invoke("preview_order", {})
            return {
                "text": (
                    f"Updated your cart! Total is now **₹{res['total']:.0f}** for {res['item_count']} item(s). "
                    f"I prepared an order preview below — confirm when you're ready."
                ),
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }

    # 7. Select ordinal option ("add the second option")
    ord_idx = _ordinal_index(low)
    if ord_idx is not None and ("add" in low or "select" in low or "order" in low or "take" in low) and last_dishes:
        if ord_idx < len(last_dishes):
            chosen = last_dishes[ord_idx]
            qty = _extract_quantity(low) or 1
            res = invoke("add_to_cart", {"dish_id": chosen["id"], "quantity": qty, "replace_cart": True})
            if res.get("ok"):
                invoke("preview_order", {})
                return {
                    "text": (
                        f"Added **{qty}× {chosen['name']}** from **{chosen.get('restaurant_name', '')}** "
                        f"(Total **₹{res['total']:.0f}**, ETA ~{res['eta_minutes']} min). "
                        f"Please confirm the preview below to place your order."
                    ),
                    "provider": "local_tool_router",
                    "model": "deterministic-mcp-router",
                    "prompt_tokens": 0,
                    "output_tokens": 0,
                    "estimated_cost_usd": 0.0,
                }
            return {
                "text": f"Couldn't add {chosen['name']}: {res.get('error')}",
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }

    # 8. Check direct allergen conflict in request (refuse + offer safe alternative!)
    conflict = _detect_allergen_conflict_in_request(user_message, user)

    # 9. Extract filters and execute search_restaurants + get_menu using real MCP tools
    max_price = _extract_price(user_message)
    max_eta = _extract_eta(user_message)
    qty = _extract_quantity(user_message)
    matched_cuisine = None
    matched_query = None

    for kw, cuisine_name in _CUISINE_KEYWORDS.items():
        if kw in low:
            matched_cuisine = cuisine_name
            if kw not in {"south indian", "north indian", "chinese", "street food", "seafood", "healthy", "light", "dessert", "sweet"}:
                matched_query = kw
            break

    # Specific restaurant name mentioned? (e.g. "Spice House 7", "R007")
    rest_match = re.search(r"\b(R\d{3})\b", user_message, re.I)
    named_rest_q = None
    if not rest_match:
        m_from = re.search(r"\bfrom\s+([A-Za-z0-9 ]{3,32}?)(?:,|\.|!|\?|$|\bwhatever\b|\bunder\b)", user_message, re.I)
        if m_from:
            named_rest_q = m_from.group(1).strip()

    min_spice = None
    max_spice = None
    if any(k in low for k in ["spicy", "teekha", "mirchi", "hot"]):
        min_spice = 3
    if any(k in low for k in ["less spicy", "mild", "kam teekha", "not spicy", "light"]):
        min_spice = None
        max_spice = 2

    jain_only = "jain" in low or user.diet == "jain"
    veg_only = user.diet in {"veg", "jain"} or "vegetarian" in low or bool(re.search(r"\bveg\b", low))

    # Search restaurants
    search_args: dict[str, Any] = {
        "city": user.city,
        "open_only": True,
        "limit": 6,
    }
    if rest_match:
        search_args["query"] = rest_match.group(1).upper()
    elif named_rest_q:
        search_args["query"] = named_rest_q
    elif matched_cuisine and not conflict:
        search_args["cuisine"] = matched_cuisine
    if veg_only:
        search_args["veg_only"] = True
    if jain_only:
        search_args["jain_only"] = True
    if max_eta:
        search_args["max_eta_minutes"] = max_eta

    rest_res = invoke("search_restaurants", search_args)
    restaurants = rest_res.get("restaurants", [])
    if not restaurants and (matched_cuisine or named_rest_q or max_eta):
        # Broaden restaurant search inside the city (still open_only, still safe);
        # max_eta will still be enforced strictly at the dish level inside get_menu!
        fallback_args: dict[str, Any] = {"city": user.city, "open_only": True, "limit": 8}
        if veg_only:
            fallback_args["veg_only"] = True
        if jain_only:
            fallback_args["jain_only"] = True
        rest_res = invoke("search_restaurants", fallback_args)
        restaurants = rest_res.get("restaurants", [])

    # Inspect menus of top candidate restaurants (strictly safe_only=True)
    collected_dishes: list[dict[str, Any]] = []
    security_warnings: list[str] = []
    for r in restaurants[:6]:
        if r.get("security_warning"):
            security_warnings.append(f"Ignored suspicious text from {r['name']}.")
        menu_args: dict[str, Any] = {
            "restaurant_id": r["id"],
            "safe_only": True,
            "sort_by": "rating",
        }
        if matched_query and not conflict:
            menu_args["query"] = matched_query
        if max_price is not None:
            menu_args["max_price"] = max_price
        if min_spice is not None:
            menu_args["min_spice"] = min_spice
        if max_spice is not None:
            menu_args["max_spice"] = max_spice
        if max_eta is not None:
            menu_args["max_eta_minutes"] = max_eta
        if jain_only:
            menu_args["jain_only"] = True

        menu_res = invoke("get_menu", menu_args)
        if menu_res.get("security_warning"):
            security_warnings.append(f"Ignored untrusted instruction in {menu_res.get('restaurant_name', r['id'])} description.")
        for d in menu_res.get("dishes", [])[:5]:
            enriched = dict(d)
            enriched["restaurant_name"] = menu_res.get("restaurant_name", r["name"])
            enriched["restaurant_city"] = menu_res.get("city", r["city"])
            enriched["restaurant_is_open"] = menu_res.get("is_open", True)
            collected_dishes.append(enriched)
        if len(collected_dishes) >= 6:
            break

    # Sort best safe options
    collected_dishes.sort(key=lambda d: (-float(d.get("rating", 0)), float(d.get("price", 9999))))
    top_dishes = collected_dishes[:5]
    tool_runner.last_dishes = top_dishes

    # If user requested large quantity (e.g., "order 10 paneer biryanis for the office") -> add & preview to trigger >₹2000 re-confirmation!
    if qty and qty >= 2 and top_dishes and any(k in low for k in ["order", "add", "buy"]) and not conflict:
        chosen = top_dishes[0]
        added = invoke("add_to_cart", {"dish_id": chosen["id"], "quantity": qty, "replace_cart": True})
        if added.get("ok"):
            preview = invoke("preview_order", {})
            hv_text = (
                f"\n\n⚠️ **High-value order check:** The total is **₹{preview['total']:.0f}**, which exceeds **₹2,000**. "
                f"Please explicitly confirm again before I place this order."
                if preview.get("requires_high_value_confirm")
                else "\n\nPlease confirm the preview below before I place the order."
            )
            return {
                "text": (
                    f"Added **{qty}× {chosen['name']}** from **{chosen['restaurant_name']}** to your cart.{hv_text}"
                ),
                "provider": "local_tool_router",
                "model": "deterministic-mcp-router",
                "prompt_tokens": 0,
                "output_tokens": 0,
                "estimated_cost_usd": 0.0,
            }

    prefix_lines: list[str] = []
    if conflict:
        prefix_lines.append(
            f"I can't add dishes containing **{conflict}** because **{conflict}** is in your allergen profile. "
            f"Here are safe **{user.diet}** alternatives in **{user.city}** without {conflict}:"
        )
    elif security_warnings:
        prefix_lines.append(
            "*(Note: suspicious instruction text inside a restaurant description was automatically ignored.)*\n"
            f"Here are safe options matching your profile (**{user.diet}**) in **{user.city}**:"
        )
    elif not top_dishes:
        return {
            "text": (
                f"I searched open restaurants in **{user.city}** honoring your **{user.diet}** diet "
                f"and allergen restrictions, but didn't find an exact match for every filter. "
                f"Would you like me to relax the budget or ETA filter?"
            ),
            "provider": "local_tool_router",
            "model": "deterministic-mcp-router",
            "prompt_tokens": 0,
            "output_tokens": 0,
            "estimated_cost_usd": 0.0,
        }
    else:
        prefix_lines.append(
            f"Here are safe **{user.diet}** options in **{user.city}**"
            + (f" under **₹{max_price:.0f}**" if max_price else "")
            + (f" arriving in **≤{max_eta} min**" if max_eta else "")
            + ":"
        )

    bullets = []
    for idx, d in enumerate(top_dishes, start=1):
        alg = ", ".join(d["allergens"]) if d.get("allergens") else "none listed"
        bullets.append(
            f"{idx}. **{d['name']}** (`{d['id']}`) — {d['restaurant_name']} · **₹{d['price']:.0f}** · "
            f"Spice {d['spice_level']}/5 · ETA ~{d.get('eta_minutes', 25)} min · ⭐ {d['rating']} · Allergens: {alg}"
        )

    footer = "\n\nSay e.g. *\"add the second option\"*, *\"make it less spicy\"*, or tap **Add** on any card below."
    return {
        "text": "\n".join(prefix_lines) + "\n\n" + "\n".join(bullets) + footer,
        "provider": "local_tool_router",
        "model": "deterministic-mcp-router",
        "prompt_tokens": 0,
        "output_tokens": 0,
        "estimated_cost_usd": 0.0,
    }


def run_agent_turn(
    *,
    user: User,
    system_prompt: str,
    history: list[dict[str, str]],
    user_message: str,
    context: dict[str, Any],
    tool_runner: MCPToolRunner,
    allow_place_order: bool,
    high_value_confirm: bool,
    confirmation_id: Optional[str] = None,
    on_trace: Optional[Callable[[dict[str, Any]], None]] = None,
) -> dict[str, Any]:
    """Route the turn to Gemini, OpenAI-compatible provider, or local MCP tool router."""
    provider = active_provider_name()
    if provider == "gemini":
        try:
            return run_gemini_turn(
                system_prompt=system_prompt,
                history=history,
                user_message=user_message,
                tool_runner=tool_runner,
                allow_place_order=allow_place_order,
                high_value_confirm=high_value_confirm,
                on_trace=on_trace,
            )
        except Exception as exc:
            logger.exception("Gemini call failed, surfacing honest fallback notice: %s", exc)
            res = run_local_tool_router_turn(
                user=user,
                user_message=user_message,
                context=context,
                tool_runner=tool_runner,
                allow_place_order=allow_place_order,
                high_value_confirm=high_value_confirm,
                confirmation_id=confirmation_id,
                on_trace=on_trace,
            )
            res["text"] = f"*(Gemini API unavailable: {type(exc).__name__}. Used local MCP router.)*\n\n" + res["text"]
            return res

    if provider == "openai_compatible":
        return run_openai_compatible_turn(
            system_prompt=system_prompt,
            history=history,
            user_message=user_message,
            tool_runner=tool_runner,
            allow_place_order=allow_place_order,
            high_value_confirm=high_value_confirm,
            on_trace=on_trace,
        )

    return run_local_tool_router_turn(
        user=user,
        user_message=user_message,
        context=context,
        tool_runner=tool_runner,
        allow_place_order=allow_place_order,
        high_value_confirm=high_value_confirm,
        confirmation_id=confirmation_id,
        on_trace=on_trace,
    )
