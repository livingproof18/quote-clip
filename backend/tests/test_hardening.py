import subprocess
from pathlib import Path

import pytest

from app.config import Settings
from app.exceptions import (
    ExtractedAudioTooLargeError,
    InsufficientTemporaryStorageError,
    InvalidMediaError,
    ServiceBusyError,
    VideoPrivateError,
)
from app.schemas.extraction import ExtractionRequest
from app.services.audio_extractor import AudioExtractor
from app.services.audio_normalizer import AudioNormalizer
from app.services.storage_limits import ensure_free_space
from app.services.transcription_pipeline import TranscriptionPipeline


@pytest.mark.unit
def test_youtube_url_is_canonicalized_and_deceptive_paths_rejected() -> None:
    request = ExtractionRequest(youtube_url="https://m.youtube.com/shorts/dQw4w9WgXcQ?feature=share", start_seconds=0, end_seconds=30)

    assert request.youtube_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"

    with pytest.raises(Exception):
        ExtractionRequest(youtube_url="https://www.youtube.com/channel/abc123", start_seconds=0, end_seconds=30)


@pytest.mark.unit
def test_yt_dlp_failure_classification_is_safe() -> None:
    extractor = AudioExtractor(Settings())

    assert isinstance(extractor._classify_failure("ERROR: Private video at C:/secret"), VideoPrivateError)


@pytest.mark.unit
def test_extracted_audio_size_limit(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    extractor = AudioExtractor(Settings(max_extracted_audio_bytes=2, temporary_processing_root=str(tmp_path), min_temporary_free_bytes=1))
    monkeypatch.setattr(extractor, "_check_runtime_dependencies", lambda: None)

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = Path(command[command.index("--output") + 1]).parent
        output_file = output_directory / "clip.webm"
        output_file.write_bytes(b"too large")
        return subprocess.CompletedProcess(command, 0, stdout=f"{output_file}\n", stderr="")

    monkeypatch.setattr("app.services.audio_extractor.subprocess.run", fake_run)

    with pytest.raises(ExtractedAudioTooLargeError):
        with extractor.extract(youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", start_seconds=0, end_seconds=30):
            pass


@pytest.mark.unit
def test_low_disk_space_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    usage = type("Usage", (), {"total": 100, "used": 99, "free": 1})()
    monkeypatch.setattr("app.services.storage_limits.shutil.disk_usage", lambda path: usage)

    with pytest.raises(InsufficientTemporaryStorageError):
        ensure_free_space(tmp_path, Settings(min_temporary_free_bytes=2))


@pytest.mark.unit
def test_invalid_wav_header_rejected(tmp_path: Path) -> None:
    output = tmp_path / "normalized.wav"
    output.write_bytes(b"not wav")

    with pytest.raises(InvalidMediaError):
        AudioNormalizer(Settings())._build_result(output, tmp_path)


@pytest.mark.unit
def test_concurrency_limiter_returns_busy() -> None:
    pipeline = TranscriptionPipeline(object(), object(), object())
    assert pipeline._transcription_slot.acquire(blocking=False)
    try:
        with pytest.raises(ServiceBusyError):
            pipeline.transcribe(youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", start_seconds=0, end_seconds=30)
    finally:
        pipeline._transcription_slot.release()
