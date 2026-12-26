"""Order preview (confirmation token minting), placement, tracking, and cancellation."""

from __future__ import annotations

import secrets
import uuid
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.constants import CANCELLABLE_STATES, ORDER_STATES, ORDER_TERMINAL_STATES
from app.core.security import ensure_utc, utcnow
from app.models.catalog import Dish, Restaurant
from app.models.commerce import CartItem, Order, OrderConfirmation, OrderEvent, OrderItem
from app.models.user import User
from app.schemas.commerce import OrderEventOut, OrderItemOut, OrderOut, OrderPreviewOut
from app.services.cart_service import (
    build_cart_out,
    compute_cart_hash,
    get_or_create_cart,
    invalidate_cart_confirmations,
)
from app.services.guardrails import (
    GuardrailViolation,
    check_budget_warning,
    enforce_dish_can_be_ordered,
    is_high_value_order,
)


def _order_to_out(order: Order) -> OrderOut:
    return OrderOut(
        id=order.id,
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
        notes=order.notes,
        can_cancel=order.status in CANCELLABLE_STATES,
        created_at=order.created_at,
        status_updated_at=order.status_updated_at,
        cancelled_at=order.cancelled_at,
        delivered_at=order.delivered_at,
        items=[
            OrderItemOut(
                dish_id=it.dish_id,
                dish_name=it.dish_name,
                veg_type=it.veg_type,
                spice_level=it.spice_level,
                unit_price=it.unit_price,
                quantity=it.quantity,
                line_total=it.line_total,
                allergens=it.allergens,
            )
            for it in order.items
        ],
        events=[
            OrderEventOut(status=ev.status, message=ev.message, created_at=ev.created_at)
            for ev in order.events
        ],
    )


def create_order_preview(
    db: Session,
    user: User,
    delivery_address: str | None = None,
    high_value_confirmed: bool = False,
) -> OrderPreviewOut:
    """Validate complete cart and mint a short-lived server-side confirmation_id."""
    settings = get_settings()
    cart = get_or_create_cart(db, user)
    cart_out = build_cart_out(db, user, cart)

    if not cart_out.items or not cart.restaurant_id:
        raise GuardrailViolation(
            code="EMPTY_CART",
            message="Your cart is empty. Add at least one dish before previewing an order.",
            status_code=400,
        )

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant no longer exists.", 404)

    # Re-validate every item in the cart against restaurant status, diet, and allergens
    for ci in cart_out.items:
        dish = db.get(Dish, ci.dish_id)
        if not dish:
            raise GuardrailViolation(
                "DISH_NOT_FOUND", f"Dish '{ci.dish_id}' is no longer available.", 404
            )
        enforce_dish_can_be_ordered(dish, restaurant, user)

    address = (delivery_address or user.address or f"Central {user.city}").strip()
    requires_hv = is_high_value_order(cart_out.total)
    budget_warning = check_budget_warning(cart_out.total, user.default_budget)
    warnings: list[str] = []
    if budget_warning:
        warnings.append(budget_warning)
    if requires_hv and not high_value_confirmed:
        warnings.append(
            f"High-value order alert: total ₹{cart_out.total:.2f} exceeds ₹{settings.high_value_threshold_inr:.0f}. "
            f"Explicit renewed confirmation is required before placing this order."
        )

    # Invalidate older unconsumed confirmations for this cart
    invalidate_cart_confirmations(db, cart, reason="Replaced by newer preview")

    confirmation_id = f"cfm_{secrets.token_urlsafe(18)}"
    expires_at = utcnow() + timedelta(minutes=settings.confirmation_ttl_minutes)
    cart_hash = compute_cart_hash(cart)

    conf = OrderConfirmation(
        id=confirmation_id,
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=restaurant.id,
        cart_version=int(cart.version),
        cart_hash=cart_hash,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        tax=cart_out.tax,
        total=cart_out.total,
        eta_minutes=cart_out.eta_minutes,
        delivery_address=address,
        requires_high_value_confirm=requires_hv,
        high_value_acknowledged=bool(requires_hv and high_value_confirmed),
        expires_at=expires_at,
    )
    db.add(conf)
    db.commit()

    if requires_hv and not high_value_confirmed:
        msg = (
            f"Preview created (₹{cart_out.total:.2f} from {restaurant.name}, ETA ~{cart_out.eta_minutes} min). "
            f"Because this order exceeds ₹{settings.high_value_threshold_inr:.0f}, please explicitly confirm again "
            f"before calling place_order with high_value_confirmed=true."
        )
    else:
        msg = (
            f"Preview ready: {len(cart_out.items)} item(s) from {restaurant.name}, "
            f"total ₹{cart_out.total:.2f}, ETA ~{cart_out.eta_minutes} min. "
            f"Ask the user to confirm before calling place_order with confirmation_id='{confirmation_id}'."
        )

    return OrderPreviewOut(
        confirmation_id=confirmation_id,
        expires_at=expires_at,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        restaurant_is_open=restaurant.is_open,
        delivery_address=address,
        items=cart_out.items,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        tax=cart_out.tax,
        total=cart_out.total,
        eta_minutes=cart_out.eta_minutes,
        requires_high_value_confirm=requires_hv,
        high_value_acknowledged=bool(requires_hv and high_value_confirmed),
        budget_exceeded=bool(budget_warning),
        warnings=warnings,
        message=msg,
    )


def place_order_with_confirmation(
    db: Session,
    user: User,
    confirmation_id: str,
    high_value_confirmed: bool = False,
    notes: str = "",
) -> OrderOut:
    """Strictly place an order only with a valid, unexpired, unconsumed preview confirmation."""
    cid = (confirmation_id or "").strip()
    if not cid:
        raise GuardrailViolation(
            code="CONFIRMATION_REQUIRED",
            message="place_order requires a valid confirmation_id generated by preview_order.",
            status_code=400,
        )

    conf = db.get(OrderConfirmation, cid)
    if not conf:
        raise GuardrailViolation(
            code="INVALID_CONFIRMATION",
            message="Confirmation ID was not found. Call preview_order first.",
            status_code=400,
        )

    # Strict cross-user isolation
    if conf.user_id != user.id:
        raise GuardrailViolation(
            code="INVALID_CONFIRMATION",
            message="Confirmation ID does not belong to the authenticated user.",
            status_code=403,
        )

    if conf.consumed_at is not None:
        raise GuardrailViolation(
            code="CONFIRMATION_ALREADY_USED",
            message="This confirmation ID has already been used (duplicate order blocked). Call preview_order for a new order.",
            status_code=409,
        )

    if conf.invalidated_at is not None:
        reason = conf.invalidation_reason or "Cart changed after preview"
        raise GuardrailViolation(
            code="CONFIRMATION_INVALIDATED",
            message=f"Confirmation ID is no longer valid ({reason}). Call preview_order again.",
            status_code=409,
        )

    now = utcnow()
    expires_at = ensure_utc(conf.expires_at)
    if expires_at is None or expires_at < now:
        conf.invalidated_at = now
        conf.invalidation_reason = "Expired"
        db.commit()
        raise GuardrailViolation(
            code="CONFIRMATION_EXPIRED",
            message="Confirmation ID has expired. Call preview_order to generate a fresh preview.",
            status_code=409,
        )

    # Re-fetch current cart and ensure zero drift since preview_order
    cart = get_or_create_cart(db, user)
    if cart.id != conf.cart_id or int(cart.version) != int(conf.cart_version):
        conf.invalidated_at = now
        conf.invalidation_reason = "Cart version changed"
        db.commit()
        raise GuardrailViolation(
            code="CART_CHANGED",
            message="Your cart changed after preview_order. Please preview your order again before placing it.",
            status_code=409,
        )

    current_hash = compute_cart_hash(cart)
    if current_hash != conf.cart_hash:
        conf.invalidated_at = now
        conf.invalidation_reason = "Cart contents changed"
        db.commit()
        raise GuardrailViolation(
            code="CART_CHANGED",
            message="Your cart contents changed after preview_order. Please preview your order again.",
            status_code=409,
        )

    cart_out = build_cart_out(db, user, cart)
    if not cart_out.items or not cart.restaurant_id:
        raise GuardrailViolation("EMPTY_CART", "Cannot place an order with an empty cart.", 400)

    restaurant = db.get(Restaurant, cart.restaurant_id)
    if not restaurant:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant not found.", 404)

    # Re-verify ALL guardrails at checkout time (restaurant might have closed, profile changed, etc.)
    for item in cart_out.items:
        dish = db.get(Dish, item.dish_id)
        if not dish:
            raise GuardrailViolation("DISH_NOT_FOUND", f"Dish '{item.dish_id}' unavailable.", 404)
        enforce_dish_can_be_ordered(dish, restaurant, user)

    # High-value (> ₹2,000) renewed confirmation gate enforced strictly in backend code
    settings = get_settings()
    if is_high_value_order(cart_out.total):
        if not (conf.high_value_acknowledged or high_value_confirmed):
            raise GuardrailViolation(
                code="HIGH_VALUE_CONFIRMATION_REQUIRED",
                message=(
                    f"Order total ₹{cart_out.total:.2f} exceeds ₹{settings.high_value_threshold_inr:.0f}. "
                    f"Renewed explicit user confirmation is required (high_value_confirmed=true)."
                ),
                status_code=409,
            )

    # Atomically consume confirmation, create order + items + initial event, and clear cart
    order_id = f"ORD-{uuid.uuid4().hex[:8].upper()}"
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=restaurant.id,
        restaurant_name=restaurant.name,
        confirmation_id=conf.id,
        status="PLACED",
        delivery_address=conf.delivery_address or user.address or f"Central {user.city}",
        city=restaurant.city,
        subtotal=cart_out.subtotal,
        delivery_fee=cart_out.delivery_fee,
        tax=cart_out.tax,
        total=cart_out.total,
        eta_minutes=cart_out.eta_minutes,
        notes=(notes or "").strip()[:400],
        status_updated_at=now,
        created_at=now,
    )
    db.add(order)

    for ci in cart_out.items:
        db.add(
            OrderItem(
                id=str(uuid.uuid4()),
                order_id=order_id,
                dish_id=ci.dish_id,
                dish_name=ci.dish_name,
                veg_type=ci.veg_type,
                spice_level=ci.spice_level,
                unit_price=ci.unit_price,
                quantity=ci.quantity,
                line_total=ci.line_total,
                allergens=ci.allergens,
            )
        )

    db.add(
        OrderEvent(
            id=str(uuid.uuid4()),
            order_id=order_id,
            status="PLACED",
            message=f"Order placed at {restaurant.name}. Waiting for restaurant acceptance.",
            created_at=now,
        )
    )

    conf.consumed_at = now
    for item_row in list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()):
        db.delete(item_row)
    cart.restaurant_id = None
    cart.version = int(cart.version) + 1
    cart.updated_at = now

    db.commit()
    return get_order_by_id(db, user, order_id)


def get_order_by_id(db: Session, user: User, order_id: str) -> OrderOut:
    # Lazily advance elapsed active orders (ensures progression works in serverless too)
    advance_active_orders(db)
    oid = order_id.strip()
    order = db.scalar(
        select(Order)
        .where(Order.id == oid)
        .options(selectinload(Order.items), selectinload(Order.events))
    )
    if not order:
        raise GuardrailViolation("ORDER_NOT_FOUND", f"Order '{order_id}' was not found.", 404)
    if order.user_id != user.id:
        raise GuardrailViolation("FORBIDDEN", "You do not have access to this order.", 403)
    return _order_to_out(order)


def list_user_orders(db: Session, user: User, limit: int = 30) -> list[OrderOut]:
    advance_active_orders(db)
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.user_id == user.id)
            .options(selectinload(Order.items), selectinload(Order.events))
            .order_by(Order.created_at.desc())
            .limit(max(1, min(limit, 100)))
        ).all()
    )
    return [_order_to_out(o) for o in orders]


def cancel_user_order(
    db: Session,
    user: User,
    order_id: str,
    reason: str | None = None,
) -> OrderOut:
    order = db.scalar(
        select(Order)
        .where(Order.id == order_id.strip())
        .options(selectinload(Order.items), selectinload(Order.events))
    )
    if not order:
        raise GuardrailViolation("ORDER_NOT_FOUND", f"Order '{order_id}' was not found.", 404)
    if order.user_id != user.id:
        raise GuardrailViolation("FORBIDDEN", "You do not have access to this order.", 403)

    if order.status == "CANCELLED":
        raise GuardrailViolation("ALREADY_CANCELLED", "This order is already cancelled.", 409)
    if order.status not in CANCELLABLE_STATES:
        raise GuardrailViolation(
            code="CANNOT_CANCEL",
            message=f"Order cannot be cancelled once it is {order.status}.",
            status_code=409,
        )

    now = utcnow()
    order.status = "CANCELLED"
    order.cancelled_at = now
    order.status_updated_at = now
    note = f"Order cancelled by user.{f' Reason: {reason.strip()}' if reason and reason.strip() else ''}"
    db.add(
        OrderEvent(
            id=str(uuid.uuid4()),
            order_id=order.id,
            status="CANCELLED",
            message=note[:240],
            created_at=now,
        )
    )
    db.commit()
    return get_order_by_id(db, user, order.id)


_STATE_MESSAGES = {
    "ACCEPTED": "Restaurant accepted your order and is queuing it.",
    "PREPARING": "Chef has started preparing your dishes fresh.",
    "OUT_FOR_DELIVERY": "Delivery partner picked up your order and is on the way.",
    "DELIVERED": "Order delivered! Enjoy your meal.",
}


def advance_active_orders(db: Session, step_seconds: int | None = None) -> int:
    """Advance eligible active orders one step along PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED."""
    settings = get_settings()
    interval = step_seconds if step_seconds is not None else settings.order_step_seconds
    now = utcnow()
    active_orders = list(
        db.scalars(
            select(Order).where(Order.status.not_in(list(ORDER_TERMINAL_STATES)))
        ).all()
    )
    updated = 0
    for order in active_orders:
        last_update = ensure_utc(order.status_updated_at) or ensure_utc(order.created_at) or now
        if (now - last_update).total_seconds() < interval:
            continue
        if order.status not in ORDER_STATES:
            continue
        idx = ORDER_STATES.index(order.status)
        if idx >= len(ORDER_STATES) - 1:
            continue
        next_state = ORDER_STATES[idx + 1]
        order.status = next_state
        order.status_updated_at = now
        if next_state == "DELIVERED":
            order.delivered_at = now
        db.add(
            OrderEvent(
                id=str(uuid.uuid4()),
                order_id=order.id,
                status=next_state,
                message=_STATE_MESSAGES.get(next_state, f"Status updated to {next_state}."),
                created_at=now,
            )
        )
        updated += 1

    if updated:
        db.commit()
    return updated
