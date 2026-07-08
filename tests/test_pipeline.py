from fastapi.testclient import TestClient

from src.app import app


def test_index_route_renders():
    client = TestClient(app)
    response = client.get("/")

    assert response.status_code == 200
    assert "YieldGuard" in response.text


def test_generate_requires_prompt():
    client = TestClient(app)
    response = client.post("/api/generate", json={"prompt": ""})

    assert response.status_code == 400
