from fastapi.testclient import TestClient

from lifecopilot.api.app import create_app


def test_llm_status():
    client = TestClient(create_app())
    resp = client.get("/api/v1/llm/status")
    assert resp.status_code == 200
    data = resp.json()
    assert "provider" in data
    assert "model_type" in data
