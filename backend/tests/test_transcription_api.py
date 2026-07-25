import pytest
from fastapi.testclient import TestClient

from app.exceptions import (
    AudioNormalizationFailedError,
    AudioNormalizationTimeoutError,
    ExtractionFailedError,
    MissingRuntimeDependencyError,
    TranscriptionFailedError,
    TranscriptionModelUnavailableError,
)
from app.main import app, transcription_pipeline
from app.services.transcription_pipeline import (
    PipelineClip,
    PipelineSegment,
    PipelineTranscriptionResult,
)


client = TestClient(app)


def successful_result(segments: tuple[PipelineSegment, ...] | None = None) -> PipelineTranscriptionResult:
    return PipelineTranscriptionResult(
        status="ok",
        text="This is a transcript.",
        language="en",
        language_probability=0.9876,
        model="small",
        clip=PipelineClip(start_seconds=60.0, end_seconds=90.0, duration_seconds=30.0),
        segments=segments
        if segments is not None
        else (
            PipelineSegment(
                id=0,
                text="This is a transcript.",
                start_seconds=0.0,
                end_seconds=4.2,
                source_start_seconds=60.0,
                source_end_seconds=64.2,
            ),
        ),
    )


def test_successful_transcription_response(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(transcription_pipeline, "transcribe", lambda **kwargs: successful_result())

    response = client.post(
        "/api/transcribe",
        json={
            "youtube_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "start_seconds": 60,
            "end_seconds": 90,
            "include_segments": True,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["text"] == "This is a transcript."
    assert data["language"] == "en"
    assert data["language_probability"] == 0.9876
    assert data["model"] == "small"
    assert data["clip"] == {
        "start_seconds": 60.0,
        "end_seconds": 90.0,
        "duration_seconds": 30.0,
    }
    assert data["segments"][0]["source_start_seconds"] == 60.0
    assert data["segments"][0]["source_end_seconds"] == 64.2
    assert "path" not in str(data).lower()


def test_include_segments_false_returns_null_segments(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(transcription_pipeline, "transcribe", lambda **kwargs: successful_result())

    response = client.post(
        "/api/transcribe",
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "start_seconds": 60,
            "end_seconds": 90,
            "include_segments": False,
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["text"] == "This is a transcript."
    assert data["segments"] is None


def test_silent_audio_returns_200_with_empty_text(monkeypatch: pytest.MonkeyPatch) -> None:
    silent = PipelineTranscriptionResult(
        status="ok",
        text="",
        language=None,
        language_probability=None,
        model="small",
        clip=PipelineClip(start_seconds=60.0, end_seconds=90.0, duration_seconds=30.0),
        segments=(),
    )
    monkeypatch.setattr(transcription_pipeline, "transcribe", lambda **kwargs: silent)

    response = client.post(
        "/api/transcribe",
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "start_seconds": 60,
            "end_seconds": 90,
        },
    )

    assert response.status_code == 200
    assert response.json()["text"] == ""
    assert response.json()["language"] is None
    assert response.json()["segments"] == []


def test_invalid_transcription_request_returns_422() -> None:
    response = client.post(
        "/api/transcribe",
        json={
            "youtube_url": "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
        },
    )

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("error", "status_code", "code"),
    [
        (ExtractionFailedError(), 502, "EXTRACTION_FAILED"),
        (MissingRuntimeDependencyError("ffmpeg"), 503, "MISSING_RUNTIME_DEPENDENCY"),
        (AudioNormalizationTimeoutError(), 504, "AUDIO_NORMALIZATION_TIMEOUT"),
        (AudioNormalizationFailedError(), 500, "AUDIO_NORMALIZATION_FAILED"),
        (TranscriptionModelUnavailableError(), 503, "TRANSCRIPTION_MODEL_UNAVAILABLE"),
        (TranscriptionFailedError(), 500, "TRANSCRIPTION_FAILED"),
    ],
)
def test_transcription_errors_map_to_safe_responses(
    monkeypatch: pytest.MonkeyPatch,
    error: Exception,
    status_code: int,
    code: str,
) -> None:
    def fail(**kwargs: object) -> PipelineTranscriptionResult:
        raise error

    monkeypatch.setattr(transcription_pipeline, "transcribe", fail)

    response = client.post(
        "/api/transcribe",
        json={
            "youtube_url": "https://youtu.be/dQw4w9WgXcQ",
            "start_seconds": 0,
            "end_seconds": 5,
        },
    )

    assert response.status_code == status_code
    body = response.json()
    assert body["detail"]["code"] == code
    assert "traceback" not in str(body).lower()
    assert "stderr" not in str(body).lower()
    assert "C:\\" not in str(body)
