import threading
import time
from dataclasses import dataclass
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.exceptions import TranscriptionFailedError, TranscriptionModelUnavailableError
from app.main import app
from app.services.transcriber import Transcriber


@dataclass
class FakeSegment:
    id: int
    text: str
    start: float
    end: float


@dataclass
class FakeInfo:
    language: str | None = "en"
    language_probability: float | None = 0.9876


class FakeModel:
    def __init__(self, segments: list[FakeSegment], info: FakeInfo | None = None) -> None:
        self.segments = segments
        self.info = info or FakeInfo()
        self.calls: list[dict[str, object]] = []
        self.consumed = False

    def transcribe(self, path: str, **kwargs: object) -> tuple[object, FakeInfo]:
        self.calls.append({"path": path, **kwargs})

        def generate() -> object:
            for segment in self.segments:
                yield segment
            self.consumed = True

        return generate(), self.info


def test_health_does_not_load_model() -> None:
    called = False

    def provider(*args: object, **kwargs: object) -> FakeModel:
        nonlocal called
        called = True
        return FakeModel([])

    Transcriber(Settings(), model_provider=provider)
    response = TestClient(app).get("/health")

    assert response.status_code == 200
    assert called is False


def test_model_loads_lazily_and_uses_configured_options(tmp_path: Path) -> None:
    calls: list[tuple[tuple[object, ...], dict[str, object]]] = []
    model = FakeModel([FakeSegment(0, " Hello world ", 0, 1.25)])

    def provider(*args: object, **kwargs: object) -> FakeModel:
        calls.append((args, kwargs))
        return model

    settings = Settings(
        whisper_model="small",
        whisper_device="cpu",
        whisper_compute_type="int8",
        whisper_beam_size=7,
        whisper_vad_filter=False,
        whisper_model_download_root="C:/models",
    )
    transcriber = Transcriber(settings, model_provider=provider)
    assert calls == []

    result = transcriber.transcribe(tmp_path / "normalized.wav")

    assert calls == [
        (("small",), {"device": "cpu", "compute_type": "int8", "download_root": "C:/models"})
    ]
    assert model.calls[0]["beam_size"] == 7
    assert model.calls[0]["vad_filter"] is False
    assert model.calls[0]["word_timestamps"] is False
    assert result.text == "Hello world"
    assert result.language == "en"
    assert result.language_probability == 0.9876
    assert result.model == "small"
    assert model.consumed is True


def test_blank_download_root_is_not_passed(tmp_path: Path) -> None:
    calls: list[dict[str, object]] = []

    def provider(*args: object, **kwargs: object) -> FakeModel:
        calls.append(kwargs)
        return FakeModel([])

    Transcriber(Settings(whisper_model_download_root=""), model_provider=provider).transcribe(
        tmp_path / "normalized.wav"
    )

    assert "download_root" not in calls[0]


def test_model_is_reused_for_second_transcription(tmp_path: Path) -> None:
    call_count = 0
    model = FakeModel([FakeSegment(0, "one", 0, 1)])

    def provider(*args: object, **kwargs: object) -> FakeModel:
        nonlocal call_count
        call_count += 1
        return model

    transcriber = Transcriber(Settings(), model_provider=provider)
    transcriber.transcribe(tmp_path / "one.wav")
    transcriber.transcribe(tmp_path / "two.wav")

    assert call_count == 1
    assert len(model.calls) == 2


def test_concurrent_first_access_creates_one_model(tmp_path: Path) -> None:
    call_count = 0
    model = FakeModel([])
    lock = threading.Lock()

    def provider(*args: object, **kwargs: object) -> FakeModel:
        nonlocal call_count
        time.sleep(0.02)
        with lock:
            call_count += 1
        return model

    transcriber = Transcriber(Settings(), model_provider=provider)
    threads = [
        threading.Thread(target=transcriber.transcribe, args=(tmp_path / f"{index}.wav",))
        for index in range(5)
    ]

    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert call_count == 1


def test_failed_initialization_is_not_cached(tmp_path: Path) -> None:
    calls = 0

    def provider(*args: object, **kwargs: object) -> FakeModel:
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("download failed")
        return FakeModel([])

    transcriber = Transcriber(Settings(), model_provider=provider)
    with pytest.raises(TranscriptionModelUnavailableError):
        transcriber.transcribe(tmp_path / "normalized.wav")

    transcriber.transcribe(tmp_path / "normalized.wav")
    assert calls == 2


def test_transcript_text_normalization_unicode_and_empty_segments(tmp_path: Path) -> None:
    model = FakeModel(
        [
            FakeSegment(0, "  Héllo   world  ", -0.001, 1.2),
            FakeSegment(1, "   ", 1.2, 1.4),
            FakeSegment(2, "again", 1.4, 1.1),
        ]
    )

    result = Transcriber(Settings(), model_provider=lambda *args, **kwargs: model).transcribe(
        tmp_path / "normalized.wav"
    )

    assert result.text == "Héllo world again"
    assert len(result.segments) == 2
    assert result.segments[0].start_seconds == 0.0
    assert result.segments[1].end_seconds == result.segments[1].start_seconds


def test_empty_audio_returns_empty_transcript(tmp_path: Path) -> None:
    model = FakeModel([], FakeInfo(language="en", language_probability=0.5))

    result = Transcriber(Settings(), model_provider=lambda *args, **kwargs: model).transcribe(
        tmp_path / "normalized.wav"
    )

    assert result.text == ""
    assert result.language is None
    assert result.language_probability is None
    assert result.segments == ()


def test_transcription_exception_is_converted(tmp_path: Path) -> None:
    class BrokenModel:
        def transcribe(self, path: str, **kwargs: object) -> tuple[object, FakeInfo]:
            raise RuntimeError("inference failed")

    with pytest.raises(TranscriptionFailedError):
        Transcriber(Settings(), model_provider=lambda *args, **kwargs: BrokenModel()).transcribe(
            tmp_path / "normalized.wav"
        )


def test_segment_iteration_exception_is_converted(tmp_path: Path) -> None:
    class BrokenModel:
        def transcribe(self, path: str, **kwargs: object) -> tuple[object, FakeInfo]:
            def generate() -> object:
                raise RuntimeError("iteration failed")
                yield

            return generate(), FakeInfo()

    with pytest.raises(TranscriptionFailedError):
        Transcriber(Settings(), model_provider=lambda *args, **kwargs: BrokenModel()).transcribe(
            tmp_path / "normalized.wav"
        )
