"""Tests for cart isolation, preview_order confirmation security, lifecycle, and cancellation."""

from datetime import timedelta

from app.core.database import SessionLocal
from app.core.security import utcnow
from app.models.commerce import OrderConfirmation
from app.services.order_service import advance_active_orders
from tests.conftest import auth_headers


def test_place_order_confirmation_security_and_cross_user_isolation(client, make_eval_token):
    token_a = make_eval_token(diet="veg", city="Bengaluru", budget=1000)
    token_b = make_eval_token(diet="veg", city="Bengaluru", budget=1000)

    # 1. Invalid confirmation ID rejected
    bad = client.post("/api/orders", json={"confirmation_id": "cfm_fake_1234"}, headers=auth_headers(token_a))
    assert bad.status_code == 400

    # 2. Add D0001 to User A's cart
    add_a = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token_a))
    assert add_a.status_code == 200
    assert add_a.json()["item_count"] == 1

    # User B's cart is completely isolated and empty
    cart_b = client.get("/api/cart", headers=auth_headers(token_b))
    assert cart_b.status_code == 200
    assert cart_b.json()["item_count"] == 0

    # 3. Preview order for User A
    prev1 = client.post("/api/cart/preview", json={}, headers=auth_headers(token_a))
    assert prev1.status_code == 200
    cid1 = prev1.json()["confirmation_id"]

    # User B cannot use User A's confirmation ID
    steal = client.post("/api/orders", json={"confirmation_id": cid1}, headers=auth_headers(token_b))
    assert steal.status_code == 403

    # 4. Modifying cart invalidates previous confirmation ID
    upd = client.patch("/api/cart/items/D0001", json={"quantity": 2}, headers=auth_headers(token_a))
    assert upd.status_code == 200
    stale = client.post("/api/orders", json={"confirmation_id": cid1}, headers=auth_headers(token_a))
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "CONFIRMATION_INVALIDATED"

    # 5. Expired confirmation ID rejected
    prev2 = client.post("/api/cart/preview", json={}, headers=auth_headers(token_a))
    cid2 = prev2.json()["confirmation_id"]
    db = SessionLocal()
    try:
        conf = db.get(OrderConfirmation, cid2)
        conf.expires_at = utcnow() - timedelta(minutes=5)
        db.commit()
    finally:
        db.close()

    expired = client.post("/api/orders", json={"confirmation_id": cid2}, headers=auth_headers(token_a))
    assert expired.status_code == 409
    assert expired.json()["detail"]["code"] == "CONFIRMATION_EXPIRED"

    # 6. Fresh preview -> successful place_order -> duplicate rejected
    prev3 = client.post("/api/cart/preview", json={}, headers=auth_headers(token_a))
    cid3 = prev3.json()["confirmation_id"]
    placed = client.post("/api/orders", json={"confirmation_id": cid3}, headers=auth_headers(token_a))
    assert placed.status_code == 201
    order_id = placed.json()["id"]
    assert placed.json()["status"] == "PLACED"

    # Duplicate submission blocked
    dup = client.post("/api/orders", json={"confirmation_id": cid3}, headers=auth_headers(token_a))
    assert dup.status_code == 409
    assert dup.json()["detail"]["code"] == "CONFIRMATION_ALREADY_USED"

    # Cross-user order access blocked
    other_read = client.get(f"/api/orders/{order_id}", headers=auth_headers(token_b))
    assert other_read.status_code == 403

    # 7. Order lifecycle advancement PLACED -> ACCEPTED -> PREPARING -> OUT_FOR_DELIVERY -> DELIVERED
    db = SessionLocal()
    try:
        for expected in ("ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"):
            changed = advance_active_orders(db, step_seconds=0)
            assert changed >= 1
            status_now = client.get(f"/api/orders/{order_id}", headers=auth_headers(token_a)).json()["status"]
            assert status_now == expected
    finally:
        db.close()


def test_order_cancellation_flow(client, make_eval_token):
    token = make_eval_token(diet="veg", city="Bengaluru", budget=1000)
    client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token))
    cid = client.post("/api/cart/preview", json={}, headers=auth_headers(token)).json()["confirmation_id"]
    order_id = client.post("/api/orders", json={"confirmation_id": cid}, headers=auth_headers(token)).json()["id"]

    cancelled = client.post(
        f"/api/orders/{order_id}/cancel",
        json={"reason": "Changed my mind"},
        headers=auth_headers(token),
    )
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "CANCELLED"

    # Double cancel rejected
    again = client.post(f"/api/orders/{order_id}/cancel", headers=auth_headers(token))
    assert again.status_code == 409


def test_cart_rejects_items_from_different_restaurants(client, make_eval_token):
    from sqlalchemy import select
    from app.models.catalog import Dish

    token = make_eval_token(diet="veg", city="Bengaluru", budget=1000)
    r1 = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token))
    assert r1.status_code == 200

    # Pick a veg dish from R002 (different open restaurant)
    db = SessionLocal()
    try:
        other_dish = db.scalar(
            select(Dish).where(Dish.restaurant_id == "R002", Dish.veg_type == "veg")
        )
        assert other_dish is not None
        other_id = other_dish.id
    finally:
        db.close()

    r2 = client.post("/api/cart/items", json={"dish_id": other_id, "quantity": 1}, headers=auth_headers(token))
    assert r2.status_code == 409
    assert r2.json()["detail"]["code"] == "RESTAURANT_MISMATCH"
