from fastapi.testclient import TestClient

from lifecopilot.api.app import create_app

HEADERS = {"X-API-Key": "test-key"}


def test_session_messages_roundtrip():
    client = TestClient(create_app())
    chat = client.post(
        "/api/v1/chat",
        json={"message": "记住我喜欢跑步", "user_id": "u1"},
        headers=HEADERS,
    )
    assert chat.status_code == 200
    sid = chat.json()["session_id"]

    detail = client.get(f"/api/v1/session/{sid}", headers=HEADERS)
    assert detail.status_code == 200
    data = detail.json()
    assert len(data["messages"]) >= 2
    assert data["messages"][0]["role"] == "user"
    assert "跑步" in data["messages"][0]["content"]

    listed = client.get("/api/v1/session?user_id=u1", headers=HEADERS)
    assert sid in [s["session_id"] for s in listed.json()["sessions"]]


def test_delete_session():
    client = TestClient(create_app())
    r = client.post("/api/v1/chat", json={"message": "hi"}, headers=HEADERS)
    sid = r.json()["session_id"]
    assert client.delete(f"/api/v1/session/{sid}", headers=HEADERS).status_code == 200
    assert client.get(f"/api/v1/session/{sid}", headers=HEADERS).status_code == 404
