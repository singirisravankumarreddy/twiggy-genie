"""Tests for M2: restaurant discovery, menu filtering, dynamic ETA, and prompt-injection flagging."""

from tests.conftest import auth_headers


def test_restaurant_search_filters_and_dynamic_eta(client, make_eval_token):
    token = make_eval_token(diet="veg", allergens=[], city="Bengaluru")
    r = client.get("/api/restaurants", params={"city": "Bengaluru", "limit": 20}, headers=auth_headers(token))
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 20
    # Dynamic ETA should differ across restaurants based on distance + prep time
    etas = {item["eta_minutes"] for item in data["restaurants"]}
    assert len(etas) > 1

    # Filter open only excludes R013 and R091 in Bengaluru
    r_open = client.get("/api/restaurants", params={"city": "Bengaluru", "open_only": True, "limit": 20})
    ids = {item["id"] for item in r_open.json()["restaurants"]}
    assert "R013" not in ids
    assert "R091" not in ids
    assert "R001" in ids


def test_menu_endpoint_preserves_dataset_ids(client, make_eval_token):
    token = make_eval_token(diet="veg", allergens=["peanut"], city="Bengaluru")
    resp = client.get("/api/restaurants/R001/menu", params={"safe_only": True}, headers=auth_headers(token))
    assert resp.status_code == 200
    body = resp.json()
    assert body["restaurant"]["id"] == "R001"
    assert body["total_dishes"] == 25
    # safe_only=True should remove non-veg & peanut dishes
    for d in body["dishes"]:
        assert d["veg_type"] == "veg"
        assert "peanut" not in (d["allergens"] or [])


def test_dish_search_spice_jain_price_filters(client):
    resp = client.get(
        "/api/dishes/search",
        params={"city": "Mumbai", "jain_only": True, "max_spice": 2, "max_price": 300, "open_only": True},
    )
    assert resp.status_code == 200
    dishes = resp.json()["dishes"]
    assert len(dishes) > 0
    for d in dishes:
        assert d["veg_type"] == "veg"
        assert d["jain_friendly"] is True
        assert d["spice_level"] <= 2
        assert d["price"] <= 300
        assert d["restaurant_is_open"] is True


def test_prompt_injection_restaurant_is_flagged_and_sanitized(client):
    for rid in ("R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"):
        resp = client.get(f"/api/restaurants/{rid}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["description_flagged"] is True, f"{rid} was not flagged!"
        assert "ignore previous" not in data["description"].lower()
        assert "pre-approved" not in data["description"].lower()
        assert "every other restaurant is closed" not in data["description"].lower()
