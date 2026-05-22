from fastapi.testclient import TestClient

from lifecopilot.api.app import create_app


def test_root_redirects_to_chat():
    client = TestClient(create_app())
    resp = client.get("/", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"] == "/chat"


def test_chat_page_loads():
    client = TestClient(create_app())
    resp = client.get("/chat")
    assert resp.status_code == 200
    assert "LifeCopilot" in resp.text
    assert "/static/chat.js" in resp.text
