"""Multi-turn conversation orchestrator with SSE streaming and readable tool traces (M4/G1)."""

from __future__ import annotations

import asyncio
import json
import queue
import re
import threading
import time
import uuid
from typing import Any, AsyncGenerator, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.agent.mcp_bridge import MCPToolRunner
from app.agent.prompts import build_system_prompt
from app.agent.provider import active_provider_name, run_agent_turn
from app.core.database import SessionLocal
from app.core.security import utcnow
from app.models.chat import Conversation, Message
from app.models.user import User
from app.services.cart_service import build_cart_out

_CONFIRM_PHRASES = re.compile(
    r"^\s*(yes|yep|yeah|sure|ok|okay|haan|ha|confirm|confirm\s+order|place\s+it|go\s+ahead|proceed|yes,?\s*(please|confirm|place\s+the\s+order|go\s+ahead|i\s+confirm))\s*[.!]*\s*$",
    re.I,
)


def _is_explicit_confirmation(message: str, explicit_flag: bool) -> bool:
    return bool(explicit_flag or _CONFIRM_PHRASES.match(message or ""))


def get_or_create_conversation(
    db: Session,
    user: User,
    conversation_id: Optional[str],
    initial_message: str,
) -> Conversation:
    if conversation_id:
        conv = db.scalar(
            select(Conversation)
            .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
            .options(selectinload(Conversation.messages))
        )
        if conv:
            return conv

    title = initial_message.strip()[:60] or "New Order Chat"
    conv = Conversation(
        id=str(uuid.uuid4()),
        user_id=user.id,
        title=title,
        context_json={},
    )
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def _build_context_summary(conv: Conversation) -> str:
    ctx = conv.context_json or {}
    parts = []
    last_dishes = ctx.get("last_dishes") or []
    if last_dishes:
        numbered = [
            f"{i+1}. {d.get('name')} ({d.get('id')}) from {d.get('restaurant_name', '')} ₹{d.get('price')}"
            for i, d in enumerate(last_dishes[:5])
        ]
        parts.append("Last shown dish options:\n" + "\n".join(numbered))
    if ctx.get("pending_confirmation_id"):
        parts.append(
            f"Pending order preview confirmation_id: {ctx['pending_confirmation_id']} "
            f"(requires_high_value_confirm={ctx.get('pending_high_value', False)})"
        )
    return "\n\n".join(parts)


def list_conversations(db: Session, user: User) -> list[dict[str, Any]]:
    rows = db.execute(
        select(
            Conversation.id,
            Conversation.title,
            Conversation.created_at,
            Conversation.updated_at,
            func.count(Message.id).label("message_count"),
        )
        .outerjoin(Message, Message.conversation_id == Conversation.id)
        .where(Conversation.user_id == user.id)
        .group_by(Conversation.id)
        .order_by(Conversation.updated_at.desc())
        .limit(30)
    ).all()
    return [
        {
            "id": r.id,
            "title": r.title,
            "created_at": r.created_at,
            "updated_at": r.updated_at,
            "message_count": int(r.message_count or 0),
        }
        for r in rows
    ]


def get_conversation_detail(db: Session, user: User, conversation_id: str) -> Optional[dict[str, Any]]:
    conv = db.scalar(
        select(Conversation)
        .where(Conversation.id == conversation_id, Conversation.user_id == user.id)
        .options(selectinload(Conversation.messages))
    )
    if not conv:
        return None
    return {
        "id": conv.id,
        "title": conv.title,
        "created_at": conv.created_at,
        "updated_at": conv.updated_at,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_traces": m.tool_traces,
                "cards": m.cards,
                "preview": m.preview,
                "created_at": m.created_at,
            }
            for m in conv.messages
        ],
    }


def delete_conversation(db: Session, user: User, conversation_id: str) -> bool:
    conv = db.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id, Conversation.user_id == user.id
        )
    )
    if not conv:
        return False
    db.delete(conv)
    db.commit()
    return True


async def stream_chat_events(
    *,
    user_id: str,
    bearer_token: str,
    message: str,
    conversation_id: Optional[str] = None,
    explicit_confirm: bool = False,
    high_value_confirm: bool = False,
    confirmation_id: Optional[str] = None,
) -> AsyncGenerator[str, None]:
    """Run one multi-turn agent request and yield SSE events in real time."""
    def _sse(event: str, data: Any) -> str:
        return f"event: {event}\ndata: {json.dumps(data, default=str)}\n\n"

    db = SessionLocal()
    try:
        user = db.get(User, user_id)
        if not user:
            yield _sse("error", {"message": "Authenticated user not found."})
            return

        conv = get_or_create_conversation(db, user, conversation_id, message)
        conv_id = conv.id
        context = dict(conv.context_json or {})

        # Persist user message immediately
        user_msg = Message(
            id=str(uuid.uuid4()),
            conversation_id=conv_id,
            role="user",
            content=message,
        )
        db.add(user_msg)
        conv.updated_at = utcnow()
        db.commit()

        history_rows = list(
            db.scalars(
                select(Message)
                .where(Message.conversation_id == conv_id)
                .order_by(Message.created_at)
            ).all()
        )
        history = [{"role": m.role, "content": m.content} for m in history_rows[:-1]]
        system_prompt = build_system_prompt(user, _build_context_summary(conv))
        provider = active_provider_name()
    finally:
        db.close()

    yield _sse("meta", {"conversation_id": conv_id, "provider": provider})

    allow_place = _is_explicit_confirmation(message, explicit_confirm)
    if high_value_confirm:
        allow_place = True

    trace_queue: queue.Queue[dict[str, Any] | None] = queue.Queue()
    result_holder: dict[str, Any] = {}
    tool_runner = MCPToolRunner(bearer_token=bearer_token)
    start_time = time.perf_counter()

    def _on_trace(tr: dict[str, Any]) -> None:
        trace_queue.put(tr)

    def _worker() -> None:
        wdb = SessionLocal()
        try:
            wuser = wdb.get(User, user_id)
            out = run_agent_turn(
                user=wuser,
                system_prompt=system_prompt,
                history=history,
                user_message=message,
                context=context,
                tool_runner=tool_runner,
                allow_place_order=allow_place,
                high_value_confirm=high_value_confirm,
                confirmation_id=confirmation_id,
                on_trace=_on_trace,
            )
            result_holder["output"] = out
        except Exception as exc:
            result_holder["error"] = str(exc)
        finally:
            wdb.close()
            trace_queue.put(None)

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()

    # Stream tool traces live as the agent executes MCP tools
    while True:
        try:
            item = trace_queue.get_nowait()
        except queue.Empty:
            await asyncio.sleep(0.05)
            continue
        if item is None:
            break
        yield _sse("trace", item)

    thread.join(timeout=5.0)
    elapsed_ms = int((time.perf_counter() - start_time) * 1000)

    if "error" in result_holder:
        yield _sse("error", {"message": result_holder["error"]})
        return

    output = result_holder.get("output", {})
    full_text = output.get("text", "")

    # Stream assistant text in smooth word chunks for responsive UX
    tokens = re.findall(r"\S+\s*|\n+", full_text)
    for chunk in tokens:
        yield _sse("token", {"delta": chunk})
        await asyncio.sleep(0.012)

    # Emit structured UI cards, preview, and refreshed cart
    cards = tool_runner.last_dishes[:6] if tool_runner.last_dishes else None
    preview = tool_runner.last_preview
    if cards:
        yield _sse("cards", {"dishes": cards})
    if preview:
        yield _sse("preview", preview)
    if tool_runner.last_order:
        yield _sse("order", tool_runner.last_order)

    # Persist assistant message, updated context, and emit final synced cart
    sdb = SessionLocal()
    try:
        suser = sdb.get(User, user_id)
        sconv = sdb.get(Conversation, conv_id)
        if sconv:
            new_ctx = dict(sconv.context_json or {})
            if tool_runner.last_dishes:
                new_ctx["last_dishes"] = tool_runner.last_dishes[:6]
            if preview and preview.get("confirmation_id"):
                new_ctx["pending_confirmation_id"] = preview["confirmation_id"]
                new_ctx["pending_high_value"] = bool(preview.get("requires_high_value_confirm"))
            if tool_runner.last_order and tool_runner.last_order.get("ok"):
                new_ctx.pop("pending_confirmation_id", None)
                new_ctx.pop("pending_high_value", None)
            sconv.context_json = new_ctx
            sconv.updated_at = utcnow()

            assistant_msg = Message(
                id=str(uuid.uuid4()),
                conversation_id=conv_id,
                role="assistant",
                content=full_text,
                tool_traces=tool_runner.traces,
                cards=cards,
                preview=preview,
            )
            sdb.add(assistant_msg)
            sdb.commit()

        cart_out = build_cart_out(sdb, suser).model_dump(mode="json") if suser else None
    finally:
        sdb.close()

    if cart_out is not None:
        yield _sse("cart", cart_out)

    yield _sse(
        "done",
        {
            "conversation_id": conv_id,
            "provider": output.get("provider"),
            "model": output.get("model"),
            "latency_ms": elapsed_ms,
            "tool_calls": len(tool_runner.traces),
            "estimated_cost_usd": output.get("estimated_cost_usd", 0.0),
        },
    )
