from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import tempfile

import pytest
from fastapi.testclient import TestClient

from app.exceptions import (
    ExtractionFailedError,
    ExtractionTimeoutError,
    MissingRuntimeDependencyError,
)
from app.main import app, audio_extractor
from app.services.audio_extractor import ExtractedAudio


client = TestClient(app)


@contextmanager
def successful_extraction(
    *,
    youtube_url: str,
    start_seconds: float,
    end_seconds: float,
) -> Iterator[ExtractedAudio]:
    with tempfile.TemporaryDirectory(prefix="api-test-") as temporary_directory:
        path = Path(temporary_directory) / "clip.webm"
        path.write_bytes(b"audio")
        yield ExtractedAudio(
            path=path,
            start_seconds=start_seconds,
            end_seconds=end_seconds,
            duration_seconds=end_seconds - start_seconds,
            filename=path.name,
            extension=path.suffix,
            size_bytes=path.stat().st_size,
        )


def test_successful_extract_response_contains_safe_metadata(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(audio_extractor, "extract", successful_extraction)

    response = client.post(
        "/api/extract",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "start_seconds": 60,
            "end_seconds": 90,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["message"] == "Audio section extracted successfully"
    assert data["clip"] == {
        "start_seconds": 60.0,
        "end_seconds": 90.0,
        "duration_seconds": 30.0,
        "filename": "clip.webm",
        "extension": ".webm",
        "size_bytes": 5,
    }
    assert "path" not in str(data).lower()
    assert "api-test" not in str(data)


def test_invalid_request_data_returns_422() -> None:
    response = client.post(
        "/api/extract",
        json={
            "youtube_url": "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
        },
    )

    assert response.status_code == 422


def test_exceeding_max_duration_returns_422() -> None:
    response = client.post(
        "/api/extract",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 601,
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "INVALID_TIME_RANGE"


def test_missing_dependency_returns_503(monkeypatch: pytest.MonkeyPatch) -> None:
    @contextmanager
    def missing_dependency(**kwargs: object) -> Iterator[ExtractedAudio]:
        raise MissingRuntimeDependencyError("ffmpeg")
        yield

    monkeypatch.setattr(audio_extractor, "extract", missing_dependency)

    response = client.post(
        "/api/extract",
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
        },
    )

    assert response.status_code == 503
    assert response.json()["detail"] == {
        "code": "MISSING_RUNTIME_DEPENDENCY",
        "message": "Required runtime dependency is unavailable: ffmpeg.",
    }


def test_extraction_failure_returns_502(monkeypatch: pytest.MonkeyPatch) -> None:
    @contextmanager
    def failed_extraction(**kwargs: object) -> Iterator[ExtractedAudio]:
        raise ExtractionFailedError()
        yield

    monkeypatch.setattr(audio_extractor, "extract", failed_extraction)

    response = client.post(
        "/api/extract",
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
        },
    )

    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "EXTRACTION_FAILED"


def test_extraction_timeout_returns_504(monkeypatch: pytest.MonkeyPatch) -> None:
    @contextmanager
    def timed_out_extraction(**kwargs: object) -> Iterator[ExtractedAudio]:
        raise ExtractionTimeoutError()
        yield

    monkeypatch.setattr(audio_extractor, "extract", timed_out_extraction)

    response = client.post(
        "/api/extract",
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
        },
    )

    assert response.status_code == 504
    assert response.json()["detail"]["code"] == "EXTRACTION_TIMEOUT"
