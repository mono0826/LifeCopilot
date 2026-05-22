import json

from fastapi.testclient import TestClient

from lifecopilot.api.app import create_app

HEADERS = {"X-API-Key": "test-key"}


def _parse_sse_events(raw: str) -> list[dict]:
    events = []
    for block in raw.split("\n\n"):
        line = next((l for l in block.split("\n") if l.startswith("data:")), None)
        if not line:
            continue
        events.append(json.loads(line[5:].strip()))
    return events


def test_chat_stream_requires_auth():
    client = TestClient(create_app())
    resp = client.post("/api/v1/chat/stream", json={"message": "你好"})
    assert resp.status_code == 401


def test_chat_stream_sse_events():
    client = TestClient(create_app())
    with client.stream(
        "POST",
        "/api/v1/chat/stream",
        json={"message": "你好"},
        headers=HEADERS,
    ) as resp:
        assert resp.status_code == 200
        assert "text/event-stream" in resp.headers.get("content-type", "")
        body = resp.read().decode("utf-8")

    events = _parse_sse_events(body)
    types = [e.get("type") for e in events]
    assert "session" in types
    assert "token" in types
    assert "done" in types
    done = next(e for e in events if e.get("type") == "done")
    assert done.get("reply")
    assert done.get("session_id")
