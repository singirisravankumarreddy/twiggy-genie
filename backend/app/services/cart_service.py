"""Shopping cart service with per-user isolation, restaurant compatibility,
backend-recalculated totals, and automatic invalidation of stale order confirmations.
"""

from __future__ import annotations

import hashlib
import json
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.core.security import utcnow
from app.models.catalog import Dish, Restaurant
from app.models.commerce import Cart, CartItem, OrderConfirmation
from app.models.user import User
from app.schemas.commerce import CartItemOut, CartOut
from app.services.catalog_service import calculate_eta_minutes
from app.services.guardrails import (
    GuardrailViolation,
    check_budget_warning,
    enforce_dish_can_be_ordered,
    is_high_value_order,
)


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(
        select(Cart)
        .where(Cart.user_id == user.id)
        .options(selectinload(Cart.items).selectinload(CartItem.dish))
    )
    if cart is None:
        cart = Cart(id=str(uuid.uuid4()), user_id=user.id, restaurant_id=None, version=1)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def invalidate_cart_confirmations(db: Session, cart: Cart, reason: str = "Cart modified") -> None:
    """Invalidate every unconsumed confirmation associated with this cart."""
    now = utcnow()
    stale = db.scalars(
        select(OrderConfirmation).where(
            OrderConfirmation.cart_id == cart.id,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
    ).all()
    for conf in stale:
        conf.invalidated_at = now
        conf.invalidation_reason = reason


def compute_cart_hash(cart: Cart) -> str:
    """Deterministic SHA-256 hash of restaurant + sorted (dish_id, quantity)."""
    payload = {
        "restaurant_id": cart.restaurant_id or "",
        "items": sorted(
            [(item.dish_id, int(item.quantity)) for item in cart.items],
            key=lambda x: x[0],
        ),
    }
    encoded = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _bump_cart_version(db: Session, cart: Cart, reason: str) -> None:
    cart.version = int(cart.version) + 1
    cart.updated_at = utcnow()
    invalidate_cart_confirmations(db, cart, reason=reason)


def calculate_totals(subtotal: float) -> tuple[float, float, float]:
    """Return (delivery_fee, tax, total) calculated strictly on the backend."""
    settings = get_settings()
    if subtotal <= 0:
        return 0.0, 0.0, 0.0
    delivery_fee = (
        0.0 if subtotal >= settings.free_delivery_above_inr else settings.base_delivery_fee_inr
    )
    tax = round(subtotal * settings.tax_rate, 2)
    total = round(subtotal + delivery_fee + tax, 2)
    return round(delivery_fee, 2), tax, total


def build_cart_out(db: Session, user: User, cart: Cart | None = None) -> CartOut:
    settings = get_settings()
    if cart is None:
        cart = get_or_create_cart(db, user)

    # Refresh items with dish details
    items_rows = list(
        db.scalars(
            select(CartItem)
            .where(CartItem.cart_id == cart.id)
            .options(selectinload(CartItem.dish))
            .order_by(CartItem.created_at)
        ).all()
    )

    rest: Restaurant | None = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    item_outs: list[CartItemOut] = []
    subtotal = 0.0
    max_prep = 0
    total_qty = 0

    for row in items_rows:
        dish = row.dish
        line_total = round(float(dish.price) * int(row.quantity), 2)
        subtotal += line_total
        total_qty += int(row.quantity)
        max_prep = max(max_prep, int(dish.prep_minutes))
        item_outs.append(
            CartItemOut(
                dish_id=dish.id,
                dish_name=dish.name,
                veg_type=dish.veg_type,
                jain_friendly=dish.jain_friendly,
                spice_level=dish.spice_level,
                allergens=dish.allergens,
                unit_price=round(float(dish.price), 2),
                quantity=int(row.quantity),
                line_total=line_total,
                prep_minutes=int(dish.prep_minutes),
                rating=float(dish.rating),
            )
        )

    subtotal = round(subtotal, 2)
    delivery_fee, tax, total = calculate_totals(subtotal)
    eta_minutes = 0
    if rest and item_outs:
        _dist, eta_minutes = calculate_eta_minutes(max_prep, user.lat, user.lng, rest.lat, rest.lng)

    return CartOut(
        restaurant_id=rest.id if rest else None,
        restaurant_name=rest.name if rest else None,
        restaurant_city=rest.city if rest else None,
        restaurant_is_open=rest.is_open if rest else None,
        version=int(cart.version),
        items=item_outs,
        item_count=total_qty,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        tax=tax,
        total=total,
        eta_minutes=eta_minutes,
        free_delivery_threshold=settings.free_delivery_above_inr,
        budget_warning=check_budget_warning(total, user.default_budget) if total > 0 else None,
        requires_high_value_confirm=is_high_value_order(total),
    )


def add_item_to_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
) -> CartOut:
    if quantity < 1 or quantity > 25:
        raise GuardrailViolation("INVALID_QUANTITY", "Quantity must be between 1 and 25.", 400)

    did = dish_id.strip().upper()
    dish = db.get(Dish, did) or db.get(Dish, dish_id.strip())
    if not dish:
        raise GuardrailViolation("DISH_NOT_FOUND", f"Dish '{dish_id}' was not found.", 404)

    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant:
        raise GuardrailViolation("RESTAURANT_NOT_FOUND", "Restaurant for this dish was not found.", 404)

    # Mandatory M5 backend safety gates: closed restaurant, diet, allergen (conservative)
    enforce_dish_can_be_ordered(dish, restaurant, user)

    cart = get_or_create_cart(db, user)

    if cart.restaurant_id and cart.restaurant_id != restaurant.id:
        existing_count = len(
            list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all())
        )
        if existing_count > 0 and not replace_cart:
            other_rest = db.get(Restaurant, cart.restaurant_id)
            other_name = other_rest.name if other_rest else cart.restaurant_id
            raise GuardrailViolation(
                code="RESTAURANT_MISMATCH",
                message=(
                    f"Your cart currently contains items from '{other_name}' ({cart.restaurant_id}). "
                    f"You can only order from one restaurant at a time. Clear cart or pass replace_cart=true."
                ),
                status_code=409,
            )
        # Replace cart contents cleanly
        for ci in list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()):
            db.delete(ci)
        db.flush()

    cart.restaurant_id = restaurant.id
    existing_item = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
    )
    if existing_item:
        new_qty = existing_item.quantity + quantity
        if new_qty > 50:
            raise GuardrailViolation("MAX_QUANTITY", "Maximum 50 portions per dish allowed.", 400)
        existing_item.quantity = new_qty
    else:
        db.add(
            CartItem(
                id=str(uuid.uuid4()),
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
            )
        )

    _bump_cart_version(db, cart, reason=f"Added {dish.name}")
    db.commit()
    return build_cart_out(db, user, cart)


def update_cart_item_quantity(db: Session, user: User, dish_id: str, quantity: int) -> CartOut:
    cart = get_or_create_cart(db, user)
    did = dish_id.strip().upper()
    item = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == did)
    )
    if not item:
        raise GuardrailViolation("ITEM_NOT_IN_CART", f"Dish '{dish_id}' is not in your cart.", 404)

    if quantity <= 0:
        db.delete(item)
        db.flush()
    else:
        if quantity > 50:
            raise GuardrailViolation("MAX_QUANTITY", "Maximum 50 portions per dish allowed.", 400)
        # Re-verify safety guardrails when updating quantity
        dish = db.get(Dish, item.dish_id)
        rest = db.get(Restaurant, dish.restaurant_id) if dish else None
        if dish and rest:
            enforce_dish_can_be_ordered(dish, rest, user)
        item.quantity = quantity

    remaining = list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all())
    if not remaining:
        cart.restaurant_id = None

    _bump_cart_version(db, cart, reason=f"Updated {did} quantity to {quantity}")
    db.commit()
    return build_cart_out(db, user, cart)


def remove_cart_item(db: Session, user: User, dish_id: str) -> CartOut:
    return update_cart_item_quantity(db, user, dish_id, quantity=0)


def clear_cart(db: Session, user: User) -> CartOut:
    cart = get_or_create_cart(db, user)
    for ci in list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all()):
        db.delete(ci)
    cart.restaurant_id = None
    _bump_cart_version(db, cart, reason="Cart cleared")
    db.commit()
    return build_cart_out(db, user, cart)
