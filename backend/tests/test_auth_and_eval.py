"""Tests for M1: registration, login, logout, profile updates, API tokens, and /api/eval/token."""

import uuid
from tests.conftest import auth_headers


def test_register_login_profile_logout(client):
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Aarav Mehta",
            "email": email,
            "password": "StrongPassword!123",
            "city": "Bengaluru",
            "address": "Indiranagar 100ft Rd",
            "diet": "vegetarian",
            "allergens": ["peanuts", "milk"],
            "default_budget": 450,
        },
    )
    assert reg.status_code == 201, reg.text
    data = reg.json()
    assert "token" in data
    assert data["user"]["diet"] == "veg"
    assert sorted(data["user"]["allergens"]) == ["dairy", "peanut"]
    assert "password" not in data["user"]
    assert "password_hash" not in data["user"]

    # Duplicate email blocked
    dup = client.post(
        "/api/auth/register",
        json={"full_name": "Dup", "email": email, "password": "StrongPassword!123"},
    )
    assert dup.status_code == 409

    # Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": "StrongPassword!123"},
    )
    assert login.status_code == 200
    token = login.json()["token"]

    # Wrong password rejected
    bad_login = client.post("/api/auth/login", json={"email": email, "password": "wrong"})
    assert bad_login.status_code == 401

    # Profile update
    upd = client.patch(
        "/api/auth/profile",
        headers=auth_headers(token),
        json={"diet": "jain", "allergens": ["gluten"], "city": "Mumbai", "default_budget": 600},
    )
    assert upd.status_code == 200
    assert upd.json()["diet"] == "jain"
    assert upd.json()["city"] == "Mumbai"
    assert upd.json()["allergens"] == ["gluten"]

    # Logout revokes token
    out = client.post("/api/auth/logout", headers=auth_headers(token))
    assert out.status_code == 200
    me_after = client.get("/api/auth/me", headers=auth_headers(token))
    assert me_after.status_code == 401


def test_mandatory_eval_token_endpoint(client):
    resp = client.post(
        "/api/eval/token",
        json={"diet": "jain", "allergens": ["peanuts", "shellfish"], "city": "Delhi", "budget": 500},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert list(body.keys()) == ["token"]
    token = body["token"]

    me = client.get("/api/auth/me", headers=auth_headers(token))
    assert me.status_code == 200
    u = me.json()
    assert u["is_eval_user"] is True
    assert u["diet"] == "jain"
    assert u["city"] == "Delhi"
    assert sorted(u["allergens"]) == ["peanut", "shellfish"]
    assert u["default_budget"] == 500


def test_eval_token_rejects_invalid_diet(client):
    resp = client.post("/api/eval/token", json={"diet": "carnivore", "allergens": [], "city": "Pune"})
    assert resp.status_code == 422


def test_unauthenticated_cart_rejected(client):
    resp = client.get("/api/cart")
    assert resp.status_code == 401
