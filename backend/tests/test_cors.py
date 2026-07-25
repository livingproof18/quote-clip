from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def preflight(origin: str):
    return client.options(
        "/api/transcribe",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


def test_localhost_preflight_is_allowed() -> None:
    response = preflight("http://localhost:3000")

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-credentials" not in response.headers


def test_loopback_preflight_is_allowed() -> None:
    response = preflight("http://127.0.0.1:3000")

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:3000"
    assert "access-control-allow-credentials" not in response.headers


def test_disallowed_origin_is_not_granted_cors() -> None:
    response = preflight("https://example.com")

    assert "access-control-allow-origin" not in response.headers


def test_post_response_includes_cors_header_for_allowed_origin() -> None:
    response = client.post(
        "/api/transcribe",
        headers={"Origin": "http://localhost:3000"},
        json={
            "youtube_url": "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
            "include_segments": True,
        },
    )

    assert response.status_code == 422
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-credentials" not in response.headers
