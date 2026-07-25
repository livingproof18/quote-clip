from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_root_returns_api_information() -> None:
    response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "YouTube Clip Transcriber API"
    assert data["status"] == "running"


def test_health_returns_ok_status() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["service"] == "backend"
