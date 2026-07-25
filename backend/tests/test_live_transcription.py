import os
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app


@pytest.mark.live
def test_live_backend_transcription_smoke() -> None:
    live_url = os.getenv("LIVE_YOUTUBE_URL")
    if not live_url:
        pytest.skip("LIVE_YOUTUBE_URL is not set.")

    start = float(os.getenv("LIVE_START_SECONDS", "30"))
    end = float(os.getenv("LIVE_END_SECONDS", "60"))
    client = TestClient(app)

    response = client.post(
        "/api/transcribe",
        json={"youtube_url": live_url, "start_seconds": start, "end_seconds": end, "include_segments": True},
    )

    assert response.status_code == 200
    assert response.headers.get("X-Request-ID")
    body = response.json()
    assert body["status"] == "ok"
    assert "stderr" not in str(body).lower()
    assert "traceback" not in str(body).lower()
    if body["segments"]:
        assert body["segments"][0]["source_start_seconds"] >= start

    settings = get_settings()
    root = Path(settings.temporary_processing_root or tempfile.gettempdir())
    assert not any(root.glob(f"{settings.temporary_directory_prefix}*"))
