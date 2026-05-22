from fastapi.testclient import TestClient

from lifecopilot.api.app import create_app


def test_health():
    client = TestClient(create_app())
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["app"] == "LifeCopilot"
    assert "version" in data


def test_root():
    client = TestClient(create_app())
    resp = client.get("/")
    assert resp.status_code == 200
    assert resp.json()["health"] == "/api/v1/health"
