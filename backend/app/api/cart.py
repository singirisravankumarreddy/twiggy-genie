"""Shopping cart and order preview REST endpoints (per-user isolated)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.commerce import (
    AddToCartRequest,
    CartOut,
    OrderPreviewOut,
    OrderPreviewRequest,
    UpdateCartItemRequest,
)
from app.services.cart_service import (
    add_item_to_cart,
    build_cart_out,
    clear_cart,
    remove_cart_item,
    update_cart_item_quantity,
)
from app.services.guardrails import GuardrailViolation
from app.services.order_service import create_order_preview

cart_router = APIRouter(prefix="/api/cart", tags=["Cart"])


@cart_router.get("", response_model=CartOut)
def view_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return build_cart_out(db, user)


@cart_router.post("/items", response_model=CartOut)
def add_cart_item(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    try:
        return add_item_to_cart(
            db,
            user,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            replace_cart=payload.replace_cart,
        )
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@cart_router.patch("/items/{dish_id}", response_model=CartOut)
@cart_router.put("/items/{dish_id}", response_model=CartOut)
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    try:
        return update_cart_item_quantity(db, user, dish_id=dish_id, quantity=payload.quantity)
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@cart_router.delete("/items/{dish_id}", response_model=CartOut)
def delete_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    try:
        return remove_cart_item(db, user, dish_id=dish_id)
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@cart_router.delete("", response_model=CartOut)
def empty_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CartOut:
    return clear_cart(db, user)


@cart_router.post("/preview", response_model=OrderPreviewOut)
def preview_cart_order(
    payload: OrderPreviewRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderPreviewOut:
    req = payload or OrderPreviewRequest()
    try:
        return create_order_preview(
            db,
            user,
            delivery_address=req.delivery_address,
            high_value_confirmed=req.high_value_confirmed,
        )
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
