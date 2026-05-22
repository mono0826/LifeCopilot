from fastapi.testclient import TestClient

from lifecopilot.api.app import create_app

HEADERS = {"X-API-Key": "test-key"}


def test_chat_requires_auth():
    client = TestClient(create_app())
    resp = client.post("/api/v1/chat", json={"message": "你好"})
    assert resp.status_code == 401


def test_chat_with_auth():
    client = TestClient(create_app())
    resp = client.post(
        "/api/v1/chat",
        json={"message": "你好"},
        headers=HEADERS,
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "reply" in data
    assert "session_id" in data


def test_chat_multi_turn():
    client = TestClient(create_app())
    r1 = client.post(
        "/api/v1/chat",
        json={"message": "我叫小明"},
        headers=HEADERS,
    )
    sid = r1.json()["session_id"]
    r2 = client.post(
        "/api/v1/chat",
        json={"message": "我叫什么", "session_id": sid},
        headers=HEADERS,
    )
    assert r2.status_code == 200
    assert r2.json()["session_id"] == sid
    assert r2.json()["metadata"]["message_count"] >= 4
