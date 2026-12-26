"""End-to-end tests for the real Streamable HTTP MCP Server at /mcp and all 8 exact tools."""

import json
import pytest

from tests.conftest import auth_headers

EXPECTED_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _mcp_rpc(client, method: str, params: dict | None = None, token: str | None = None):
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        body["params"] = params
    return client.post("/mcp", headers=headers, json=body)


def _extract_tool_json(resp) -> dict:
    assert resp.status_code == 200, f"Unexpected HTTP {resp.status_code}: {resp.text}"
    payload = resp.json()
    assert "result" in payload, payload
    res = payload["result"]
    if res.get("structuredContent"):
        return res["structuredContent"]
    content = res.get("content") or []
    if content and content[0].get("type") == "text":
        return json.loads(content[0]["text"])
    return res


def test_mcp_requires_bearer_auth(client):
    r_no_auth = _mcp_rpc(client, "tools/list", token=None)
    assert r_no_auth.status_code == 401

    r_bad_auth = _mcp_rpc(client, "tools/list", token="invalid_token_xyz")
    assert r_bad_auth.status_code == 401


def test_mcp_exposes_exact_eight_tools(client, make_eval_token):
    token = make_eval_token(diet="veg", allergens=["peanut"], city="Bengaluru")
    resp = _mcp_rpc(client, "tools/list", token=token)
    assert resp.status_code == 200, resp.text
    tools = resp.json()["result"]["tools"]
    names = {t["name"] for t in tools}
    assert names == EXPECTED_TOOLS
    for t in tools:
        assert "inputSchema" in t


def test_mcp_full_end_to_end_order_flow(client, make_eval_token):
    token = make_eval_token(diet="veg", allergens=["peanut"], city="Bengaluru", budget=1000)

    # 1. search_restaurants
    s_resp = _mcp_rpc(
        client,
        "tools/call",
        {"name": "search_restaurants", "arguments": {"city": "Bengaluru", "open_only": True, "limit": 5}},
        token=token,
    )
    s_data = _extract_tool_json(s_resp)
    assert s_data["total"] >= 1
    assert len(s_data["restaurants"]) >= 1

    # 2. get_menu on R001
    m_resp = _mcp_rpc(
        client,
        "tools/call",
        {"name": "get_menu", "arguments": {"restaurant_id": "R001", "safe_only": True}},
        token=token,
    )
    m_data = _extract_tool_json(m_resp)
    assert m_data["restaurant_id"] == "R001"
    assert any(d["id"] == "D0001" for d in m_data["dishes"])

    # 3. add_to_cart D0001
    a_resp = _mcp_rpc(
        client,
        "tools/call",
        {"name": "add_to_cart", "arguments": {"dish_id": "D0001", "quantity": 1}},
        token=token,
    )
    a_data = _extract_tool_json(a_resp)
    assert a_data["ok"] is True
    assert a_data["item_count"] == 1

    # 3b. Guardrail enforcement via MCP: non-veg dish D0002 blocked for veg user!
    bad_add = _mcp_rpc(
        client,
        "tools/call",
        {"name": "add_to_cart", "arguments": {"dish_id": "D0002", "quantity": 1}},
        token=token,
    )
    assert bad_add.status_code == 200
    assert bad_add.json()["result"].get("isError") is True

    # 4. view_cart
    v_resp = _mcp_rpc(client, "tools/call", {"name": "view_cart", "arguments": {}}, token=token)
    v_data = _extract_tool_json(v_resp)
    assert v_data["item_count"] == 1
    assert v_data["subtotal"] > 0

    # 5. place_order WITHOUT confirmation_id fails inside MCP
    no_conf = _mcp_rpc(
        client,
        "tools/call",
        {"name": "place_order", "arguments": {"confirmation_id": "invalid_id"}},
        token=token,
    )
    assert no_conf.json()["result"].get("isError") is True

    # 6. preview_order mints valid confirmation_id
    p_resp = _mcp_rpc(client, "tools/call", {"name": "preview_order", "arguments": {}}, token=token)
    p_data = _extract_tool_json(p_resp)
    assert p_data["ok"] is True
    cid = p_data["confirmation_id"]
    assert cid.startswith("cfm_")

    # 7. place_order succeeds with confirmation_id
    o_resp = _mcp_rpc(
        client,
        "tools/call",
        {"name": "place_order", "arguments": {"confirmation_id": cid}},
        token=token,
    )
    o_data = _extract_tool_json(o_resp)
    assert o_data["ok"] is True
    assert o_data["status"] == "PLACED"
    order_id = o_data["order_id"]

    # 8. track_order
    t_resp = _mcp_rpc(
        client,
        "tools/call",
        {"name": "track_order", "arguments": {"order_id": order_id}},
        token=token,
    )
    t_data = _extract_tool_json(t_resp)
    assert t_data["order_id"] == order_id
    assert t_data["status"] == "PLACED"

    # 9. cancel_order
    c_resp = _mcp_rpc(
        client,
        "tools/call",
        {"name": "cancel_order", "arguments": {"order_id": order_id, "reason": "MCP test cleanup"}},
        token=token,
    )
    c_data = _extract_tool_json(c_resp)
    assert c_data["status"] == "CANCELLED"
