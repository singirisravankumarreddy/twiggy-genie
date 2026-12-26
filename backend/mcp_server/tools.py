"""Implementation of all eight exact MCP tools backed by the live Commerce API services.

Exact required tool names:
1. search_restaurants
2. get_menu
3. add_to_cart
4. view_cart
5. preview_order
6. place_order
7. track_order
8. cancel_order
"""

from __future__ import annotations

from typing import Optional

from app.core.database import SessionLocal
from app.models.user import User
from app.schemas.mcp import (
    CartActionResult,
    CartItemMCP,
    DishSummaryMCP,
    GetMenuResult,
    OrderEventMCP,
    OrderItemMCP,
    OrderResultMCP,
    PreviewOrderResult,
    RestaurantSummaryMCP,
    SearchRestaurantsResult,
)
from app.services.auth_service import AuthError, authenticate_token
from app.services.cart_service import (
    add_item_to_cart,
    build_cart_out,
    clear_cart,
    remove_cart_item,
    update_cart_item_quantity,
)
from app.services.catalog_service import get_menu_for_restaurant, search_restaurants
from app.services.guardrails import GuardrailViolation, sanitize_restaurant_description
from app.services.order_service import (
    cancel_user_order,
    create_order_preview,
    get_order_by_id,
    list_user_orders,
    place_order_with_confirmation,
)
from mcp_server.auth import resolve_authenticated_user


def _cart_out_to_mcp(cart_out, ok: bool = True, message: str = "Cart loaded.") -> CartActionResult:
    return CartActionResult(
        ok=ok,
        message=message,
        restaurant_id=cart_out.restaurant_id,
        restaurant_name=cart_out.restaurant_name,
        restaurant_is_open=cart_out.restaurant_is_open,
        cart_version=cart_out.version,
        item_count=cart_out.item_count,
        items=[
            CartItemMCP(
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                veg_type=it.veg_type,
                jain_friendly=it.jain_friendly,
                spice_level=it.spice_level,
                allergens=it.allergens,
                unit_price=it.unit_price,
                quantity=it.quantity,
                line_total=it.line_total,
            )
            for it in cart_out.items
        ],
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        tax=cart_out.tax,
        total=cart_out.total,
        eta_minutes=cart_out.eta_minutes,
        requires_high_value_confirm=cart_out.requires_high_value_confirm,
        budget_warning=cart_out.budget_warning,
    )


def _order_out_to_mcp(order, ok: bool = True, message: str = "") -> OrderResultMCP:
    return OrderResultMCP(
        ok=ok,
        order_id=order.id,
        restaurant_id=order.restaurant_id,
        restaurant_name=order.restaurant_name,
        status=order.status,
        delivery_address=order.delivery_address,
        city=order.city,
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        tax=order.tax,
        total=order.total,
        eta_minutes=order.eta_minutes,
        can_cancel=order.can_cancel,
        message=message or f"Order {order.id} is currently {order.status}.",
        items=[
            OrderItemMCP(
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                veg_type=it.veg_type,
                spice_level=it.spice_level,
                unit_price=it.unit_price,
                quantity=it.quantity,
                line_total=it.line_total,
            )
            for it in order.items
        ],
        events=[
            OrderEventMCP(
                status=ev.status,
                message=ev.message,
                created_at=ev.created_at.isoformat(),
            )
            for ev in order.events
        ],
    )


def _with_user(token: Optional[str] = None) -> tuple[User, SessionLocal]:
    user, db = resolve_authenticated_user(explicit_token=token)
    return user, db


def exec_search_restaurants(
    *,
    query: Optional[str] = None,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_only: bool = False,
    jain_only: bool = False,
    min_rating: Optional[float] = None,
    max_price: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    open_only: bool = False,
    limit: int = 12,
    bearer_token: Optional[str] = None,
) -> SearchRestaurantsResult:
    user, db = _with_user(bearer_token)
    try:
        effective_city = city or user.city
        total, items = search_restaurants(
            db,
            user=user,
            query=query,
            city=effective_city,
            cuisine=cuisine,
            veg_only=veg_only,
            jain_only=jain_only,
            min_rating=min_rating,
            max_price=max_price,
            max_eta_minutes=max_eta_minutes,
            open_only=open_only,
            limit=max(1, min(limit, 40)),
        )
        summaries: list[RestaurantSummaryMCP] = []
        for r in items:
            safe_desc, flagged, warning = sanitize_restaurant_description(r.description)
            if r.description_flagged:
                flagged = True
                warning = (
                    warning
                    or "Restaurant description flagged as containing untrusted instruction-like text. Ignored."
                )
            summaries.append(
                RestaurantSummaryMCP(
                    id=r.id,
                    name=r.name,
                    city=r.city,
                    cuisine=r.cuisine,
                    rating=r.rating,
                    is_open=r.is_open,
                    open_hours=r.open_hours,
                    price_band=r.price_band,
                    distance_km=r.distance_km,
                    eta_minutes=r.eta_minutes,
                    min_price=r.min_price,
                    veg_dish_count=r.veg_dish_count,
                    jain_dish_count=r.jain_dish_count,
                    untrusted_description=safe_desc,
                    security_warning=warning if flagged else None,
                )
            )
        return SearchRestaurantsResult(total=total, city=effective_city, restaurants=summaries)
    finally:
        db.close()


def exec_get_menu(
    *,
    restaurant_id: str,
    query: Optional[str] = None,
    veg_type: Optional[str] = None,
    jain_only: bool = False,
    min_spice: Optional[int] = None,
    max_spice: Optional[int] = None,
    max_price: Optional[float] = None,
    max_eta_minutes: Optional[int] = None,
    exclude_allergens: Optional[list[str]] = None,
    safe_only: bool = True,
    sort_by: str = "rating",
    bearer_token: Optional[str] = None,
) -> GetMenuResult:
    user, db = _with_user(bearer_token)
    try:
        res = get_menu_for_restaurant(
            db,
            restaurant_id,
            user=user,
            query=query,
            veg_type=veg_type,
            jain_only=jain_only,
            min_spice=min_spice,
            max_spice=max_spice,
            max_price=max_price,
            max_eta_minutes=max_eta_minutes,
            exclude_allergens=exclude_allergens,
            respect_user_profile=safe_only,
            sort_by=sort_by,
        )
        if not res:
            raise GuardrailViolation("RESTAURANT_NOT_FOUND", f"Restaurant '{restaurant_id}' not found.", 404)
        rest_out, total_dishes, dishes = res
        safe_desc, flagged, warning = sanitize_restaurant_description(rest_out.description)
        if rest_out.description_flagged:
            flagged = True
            warning = (
                warning
                or "Restaurant description flagged as containing untrusted instruction-like text. Ignored."
            )
        return GetMenuResult(
            restaurant_id=rest_out.id,
            restaurant_name=rest_out.name,
            city=rest_out.city,
            cuisine=rest_out.cuisine,
            is_open=rest_out.is_open,
            open_hours=rest_out.open_hours,
            eta_minutes=rest_out.eta_minutes,
            total_dishes=total_dishes,
            filtered_count=len(dishes),
            untrusted_description=safe_desc,
            security_warning=warning if flagged else None,
            dishes=[
                DishSummaryMCP(
                    id=d.id,
                    restaurant_id=d.restaurant_id,
                    name=d.name,
                    veg_type=d.veg_type,
                    jain_friendly=d.jain_friendly,
                    spice_level=d.spice_level,
                    allergens=d.allergens,
                    allergen_data_known=d.allergen_data_known,
                    price=d.price,
                    prep_minutes=d.prep_minutes,
                    eta_minutes=d.eta_minutes or rest_out.eta_minutes,
                    rating=d.rating,
                    diet_compatible=d.diet_compatible,
                    allergen_safe=d.allergen_safe,
                    safety_note=d.safety_note,
                )
                for d in dishes
            ],
        )
    finally:
        db.close()


def exec_add_to_cart(
    *,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
    bearer_token: Optional[str] = None,
) -> CartActionResult:
    user, db = _with_user(bearer_token)
    try:
        cart_out = add_item_to_cart(
            db, user, dish_id=dish_id, quantity=quantity, replace_cart=replace_cart
        )
        return _cart_out_to_mcp(
            cart_out,
            ok=True,
            message=(
                f"Added {quantity}x dish {dish_id} to your cart. "
                f"Current total: ₹{cart_out.total:.2f} (version {cart_out.version}). "
                f"Any previous order preview confirmation has been invalidated."
            ),
        )
    except GuardrailViolation as exc:
        # Return structured failure AND let MCP surface the clear guardrail message
        raise ValueError(f"[{exc.code}] {exc.message}") from exc
    finally:
        db.close()


def exec_view_cart(*, bearer_token: Optional[str] = None) -> CartActionResult:
    user, db = _with_user(bearer_token)
    try:
        cart_out = build_cart_out(db, user)
        msg = (
            "Your cart is empty."
            if not cart_out.items
            else f"{cart_out.item_count} item(s) from {cart_out.restaurant_name}, total ₹{cart_out.total:.2f}."
        )
        return _cart_out_to_mcp(cart_out, ok=True, message=msg)
    finally:
        db.close()


def exec_update_cart_item_internal(
    *,
    dish_id: str,
    quantity: int,
    bearer_token: Optional[str] = None,
) -> CartActionResult:
    """Helper used by the internal web agent for cart edits (not an extra public MCP tool)."""
    user, db = _with_user(bearer_token)
    try:
        cart_out = update_cart_item_quantity(db, user, dish_id=dish_id, quantity=quantity)
        return _cart_out_to_mcp(cart_out, ok=True, message=f"Updated {dish_id} quantity to {quantity}.")
    finally:
        db.close()


def exec_clear_cart_internal(*, bearer_token: Optional[str] = None) -> CartActionResult:
    user, db = _with_user(bearer_token)
    try:
        cart_out = clear_cart(db, user)
        return _cart_out_to_mcp(cart_out, ok=True, message="Cart cleared.")
    finally:
        db.close()


def exec_preview_order(
    *,
    delivery_address: Optional[str] = None,
    high_value_confirmed: bool = False,
    bearer_token: Optional[str] = None,
) -> PreviewOrderResult:
    user, db = _with_user(bearer_token)
    try:
        preview = create_order_preview(
            db,
            user,
            delivery_address=delivery_address,
            high_value_confirmed=high_value_confirmed,
        )
        return PreviewOrderResult(
            ok=True,
            confirmation_id=preview.confirmation_id,
            expires_at=preview.expires_at.isoformat(),
            restaurant_id=preview.restaurant_id,
            restaurant_name=preview.restaurant_name,
            restaurant_is_open=preview.restaurant_is_open,
            delivery_address=preview.delivery_address,
            items=[
                CartItemMCP(
                    dish_id=it.dish_id,
                    dish_name=it.dish_name,
                    veg_type=it.veg_type,
                    jain_friendly=it.jain_friendly,
                    spice_level=it.spice_level,
                    allergens=it.allergens,
                    unit_price=it.unit_price,
                    quantity=it.quantity,
                    line_total=it.line_total,
                )
                for it in preview.items
            ],
            subtotal=preview.subtotal,
            delivery_fee=preview.delivery_fee,
            tax=preview.tax,
            total=preview.total,
            eta_minutes=preview.eta_minutes,
            requires_high_value_confirm=preview.requires_high_value_confirm,
            high_value_acknowledged=preview.high_value_acknowledged,
            budget_exceeded=preview.budget_exceeded,
            warnings=preview.warnings,
            message=preview.message,
        )
    except GuardrailViolation as exc:
        raise ValueError(f"[{exc.code}] {exc.message}") from exc
    finally:
        db.close()


def exec_place_order(
    *,
    confirmation_id: str,
    high_value_confirmed: bool = False,
    notes: str = "",
    bearer_token: Optional[str] = None,
) -> OrderResultMCP:
    user, db = _with_user(bearer_token)
    try:
        order = place_order_with_confirmation(
            db,
            user,
            confirmation_id=confirmation_id,
            high_value_confirmed=high_value_confirmed,
            notes=notes,
        )
        return _order_out_to_mcp(
            order,
            ok=True,
            message=(
                f"Order {order.id} placed at {order.restaurant_name}! "
                f"Total: ₹{order.total:.2f}, ETA: ~{order.eta_minutes} min, Status: {order.status}."
            ),
        )
    except GuardrailViolation as exc:
        raise ValueError(f"[{exc.code}] {exc.message}") from exc
    finally:
        db.close()


def exec_track_order(
    *,
    order_id: Optional[str] = None,
    bearer_token: Optional[str] = None,
) -> OrderResultMCP:
    user, db = _with_user(bearer_token)
    try:
        if order_id and order_id.strip():
            order = get_order_by_id(db, user, order_id)
        else:
            orders = list_user_orders(db, user, limit=1)
            if not orders:
                raise GuardrailViolation("NO_ORDERS", "You have not placed any orders yet.", 404)
            order = orders[0]
        return _order_out_to_mcp(
            order,
            ok=True,
            message=f"Order {order.id} from {order.restaurant_name} is {order.status} (ETA ~{order.eta_minutes} min).",
        )
    except GuardrailViolation as exc:
        raise ValueError(f"[{exc.code}] {exc.message}") from exc
    finally:
        db.close()


def exec_cancel_order(
    *,
    order_id: str,
    reason: Optional[str] = None,
    bearer_token: Optional[str] = None,
) -> OrderResultMCP:
    user, db = _with_user(bearer_token)
    try:
        order = cancel_user_order(db, user, order_id=order_id, reason=reason)
        return _order_out_to_mcp(
            order,
            ok=True,
            message=f"Order {order.id} has been cancelled.",
        )
    except GuardrailViolation as exc:
        raise ValueError(f"[{exc.code}] {exc.message}") from exc
    finally:
        db.close()
