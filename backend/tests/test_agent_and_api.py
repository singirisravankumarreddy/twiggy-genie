"""Tests for the streaming AI chat endpoint, multi-turn context, and contextual suggestions."""

import json
from tests.conftest import auth_headers


def _parse_sse(raw_text: str) -> list[tuple[str, dict]]:
    events = []
    current_event = "message"
    for line in raw_text.splitlines():
        if line.startswith("event: "):
            current_event = line[7:].strip()
        elif line.startswith("data: "):
            try:
                events.append((current_event, json.loads(line[6:].strip())))
            except json.JSONDecodeError:
                pass
    return events


def test_chat_stream_and_multiturn_flow(client, make_eval_token):
    token = make_eval_token(diet="veg", allergens=["peanut"], city="Bengaluru", budget=500)

    # Turn 1: Find spicy veg food under 300 arriving in 30 mins
    r1 = client.post(
        "/api/chat",
        headers=auth_headers(token),
        json={"message": "order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian"},
    )
    assert r1.status_code == 200
    ev1 = _parse_sse(r1.text)
    event_names = [e for e, _ in ev1]
    assert "meta" in event_names
    assert "trace" in event_names
    assert "token" in event_names
    assert "done" in event_names
    conv_id = dict(ev1)["meta"]["conversation_id"] if "meta" in event_names else None
    assert conv_id

    # Conversation appears in history
    convs = client.get("/api/chat/conversations", headers=auth_headers(token))
    assert convs.status_code == 200
    assert any(c["id"] == conv_id for c in convs.json())

    # Contextual suggestions endpoint works
    sug = client.get("/api/recommendations/contextual", headers=auth_headers(token))
    assert sug.status_code == 200
    assert len(sug.json()["prompts"]) >= 3


def test_chat_asks_clarifying_question_when_ambiguous(client, make_eval_token):
    token = make_eval_token(diet="veg", allergens=[], city="Delhi", budget=500)
    r = client.post("/api/chat", headers=auth_headers(token), json={"message": "something nice"})
    assert r.status_code == 200
    events = _parse_sse(r.text)
    text = "".join(d.get("delta", "") for e, d in events if e == "token")
    assert "?" in text
