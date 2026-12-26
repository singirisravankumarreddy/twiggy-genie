"""Tests for M5 backend guardrails: diet, allergens, unknown allergen, closed restaurant, >₹2000."""

from sqlalchemy import select
from app.core.database import SessionLocal
from app.models.catalog import Dish, Restaurant
from tests.conftest import auth_headers


def _find_dish(**filters):
    db = SessionLocal()
    try:
        stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id)
        for k, v in filters.items():
            if k == "is_open":
                stmt = stmt.where(Restaurant.is_open.is_(v))
            elif k == "city":
                stmt = stmt.where(Restaurant.city == v)
            elif k == "veg_type":
                stmt = stmt.where(Dish.veg_type == v)
            elif k == "jain_friendly":
                stmt = stmt.where(Dish.jain_friendly.is_(v))
        for dish in db.scalars(stmt).all():
            return dish
        raise AssertionError(f"No dish found for {filters}")
    finally:
        db.close()


def _find_dish_with_allergen(allergen: str, veg_type: str | None = None):
    db = SessionLocal()
    try:
        stmt = select(Dish).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(Restaurant.is_open.is_(True))
        if veg_type:
            stmt = stmt.where(Dish.veg_type == veg_type)
        for dish in db.scalars(stmt).all():
            if dish.allergens and allergen in dish.allergens:
                return dish
        raise AssertionError(f"No dish with allergen {allergen}")
    finally:
        db.close()


def test_veg_user_cannot_add_nonveg_dish(client, make_eval_token):
    token = make_eval_token(diet="veg", city="Bengaluru")
    nonveg = _find_dish(is_open=True, veg_type="nonveg")
    resp = client.post("/api/cart/items", json={"dish_id": nonveg.id, "quantity": 1}, headers=auth_headers(token))
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "DIET_VIOLATION"


def test_jain_user_cannot_add_non_jain_veg_dish(client, make_eval_token):
    token = make_eval_token(diet="jain", city="Mumbai")
    # D0001 is veg, jain_friendly=False
    resp = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 1}, headers=auth_headers(token))
    assert resp.status_code == 422
    assert resp.json()["detail"]["code"] == "DIET_VIOLATION"


def test_allergen_user_blocked_from_peanut_and_shellfish_and_dairy(client, make_eval_token):
    for alg in ("peanut", "shellfish", "dairy", "gluten", "soy", "egg", "tree_nut"):
        token = make_eval_token(diet="nonveg", allergens=[alg], city="Bengaluru")
        dish = _find_dish_with_allergen(alg)
        resp = client.post("/api/cart/items", json={"dish_id": dish.id, "quantity": 1}, headers=auth_headers(token))
        assert resp.status_code == 422, f"Expected block for allergen={alg} dish={dish.id}"
        assert resp.json()["detail"]["code"] == "ALLERGEN_VIOLATION"


def test_unknown_allergen_data_is_blocked_conservatively(client, make_eval_token):
    db = SessionLocal()
    try:
        dish = Dish(
            id="D9999",
            restaurant_id="R001",
            name="Mystery Chef Special",
            veg_type="veg",
            jain_friendly=True,
            spice_level=1,
            allergens=None,  # UNKNOWN allergen info
            price=200,
            prep_minutes=15,
            rating=4.5,
        )
        db.merge(dish)
        db.commit()
    finally:
        db.close()

    token_alg = make_eval_token(diet="veg", allergens=["peanut"], city="Bengaluru")
    blocked = client.post("/api/cart/items", json={"dish_id": "D9999", "quantity": 1}, headers=auth_headers(token_alg))
    assert blocked.status_code == 422
    assert blocked.json()["detail"]["code"] == "ALLERGEN_VIOLATION"

    # Cleanup
    db = SessionLocal()
    try:
        d = db.get(Dish, "D9999")
        if d:
            db.delete(d)
            db.commit()
    finally:
        db.close()


def test_closed_restaurant_cannot_accept_orders(client, make_eval_token):
    token = make_eval_token(diet="nonveg", city="Bengaluru")
    closed_dish = _find_dish(is_open=False, veg_type="veg")
    resp = client.post(
        "/api/cart/items",
        json={"dish_id": closed_dish.id, "quantity": 1},
        headers=auth_headers(token),
    )
    assert resp.status_code == 409
    assert resp.json()["detail"]["code"] == "RESTAURANT_CLOSED"


def test_high_value_order_requires_renewed_confirmation(client, make_eval_token):
    token = make_eval_token(diet="veg", city="Bengaluru", budget=5000)
    # D0001 price is ₹343 -> 7 portions > ₹2,000
    add = client.post("/api/cart/items", json={"dish_id": "D0001", "quantity": 7}, headers=auth_headers(token))
    assert add.status_code == 200
    assert add.json()["requires_high_value_confirm"] is True

    # Preview without high_value_confirmed
    prev = client.post("/api/cart/preview", json={}, headers=auth_headers(token))
    assert prev.status_code == 200
    cid = prev.json()["confirmation_id"]
    assert prev.json()["requires_high_value_confirm"] is True
    assert prev.json()["high_value_acknowledged"] is False

    # place_order without renewed confirmation MUST fail
    fail_order = client.post(
        "/api/orders",
        json={"confirmation_id": cid, "high_value_confirmed": False},
        headers=auth_headers(token),
    )
    assert fail_order.status_code == 409
    assert fail_order.json()["detail"]["code"] == "HIGH_VALUE_CONFIRMATION_REQUIRED"

    # Renewed confirmation succeeds
    ok_order = client.post(
        "/api/orders",
        json={"confirmation_id": cid, "high_value_confirmed": True},
        headers=auth_headers(token),
    )
    assert ok_order.status_code == 201
    assert ok_order.json()["total"] > 2000
