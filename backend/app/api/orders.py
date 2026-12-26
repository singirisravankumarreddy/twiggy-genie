"""Order placement, listing, tracking, cancellation, and SSE live tracking stream (G3)."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_user_for_sse
from app.core.constants import ORDER_TERMINAL_STATES
from app.core.database import SessionLocal, get_db
from app.models.user import User
from app.schemas.commerce import (
    CancelOrderRequest,
    OrderListResponse,
    OrderOut,
    PlaceOrderRequest,
)
from app.services.guardrails import GuardrailViolation
from app.services.order_service import (
    cancel_user_order,
    get_order_by_id,
    list_user_orders,
    place_order_with_confirmation,
)

orders_router = APIRouter(prefix="/api/orders", tags=["Orders"])


@orders_router.get("", response_model=OrderListResponse)
def get_orders(
    limit: int = 30,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    items = list_user_orders(db, user, limit=limit)
    return OrderListResponse(total=len(items), orders=items)


@orders_router.post("", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
def place_order(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    try:
        return place_order_with_confirmation(
            db,
            user,
            confirmation_id=payload.confirmation_id,
            high_value_confirmed=payload.high_value_confirmed,
            notes=payload.notes,
        )
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@orders_router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    try:
        return get_order_by_id(db, user, order_id)
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@orders_router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: str,
    payload: CancelOrderRequest | None = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrderOut:
    req = payload or CancelOrderRequest()
    try:
        return cancel_user_order(db, user, order_id, reason=req.reason)
    except GuardrailViolation as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc


@orders_router.get("/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    request: Request,
    user: User = Depends(get_user_for_sse),
) -> StreamingResponse:
    """Server-Sent Events (SSE) stream pushing live order status transitions."""
    # Validate ownership immediately before opening the stream
    db = SessionLocal()
    try:
        initial = get_order_by_id(db, user, order_id)
    except GuardrailViolation as exc:
        db.close()
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    finally:
        db.close()

    async def event_generator():
        last_key = ""
        # Emit initial snapshot immediately
        payload = initial.model_dump(mode="json")
        last_key = f"{initial.status}:{len(initial.events)}"
        yield f"event: order\ndata: {json.dumps(payload)}\n\n"
        if initial.status in ORDER_TERMINAL_STATES:
            yield f"event: done\ndata: {json.dumps({'status': initial.status})}\n\n"
            return

        # Poll DB gently for up to 10 minutes
        for _ in range(300):
            if await request.is_disconnected():
                break
            await asyncio.sleep(2.0)
            poll_db = SessionLocal()
            try:
                current = get_order_by_id(poll_db, user, order_id)
            except GuardrailViolation:
                break
            finally:
                poll_db.close()

            curr_key = f"{current.status}:{len(current.events)}"
            if curr_key != last_key:
                last_key = curr_key
                yield f"event: order\ndata: {json.dumps(current.model_dump(mode='json'))}\n\n"
            else:
                yield ": keepalive\n\n"

            if current.status in ORDER_TERMINAL_STATES:
                yield f"event: done\ndata: {json.dumps({'status': current.status})}\n\n"
                break

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
