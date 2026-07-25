from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import tempfile

import pytest

from app.exceptions import (
    AudioNormalizationFailedError,
    AudioNormalizationTimeoutError,
    TranscriptionFailedError,
    TranscriptionModelUnavailableError,
)
from app.services.audio_extractor import ExtractedAudio
from app.services.audio_normalizer import NormalizedAudio
from app.services.transcriber import TranscribedSegment, TranscriptionResult
from app.services.transcription_pipeline import TranscriptionPipeline


class FakeExtractor:
    def __init__(self) -> None:
        self.temporary_path: Path | None = None
        self.extracted_path: Path | None = None

    @contextmanager
    def extract(
        self,
        *,
        youtube_url: str,
        start_seconds: float,
        end_seconds: float,
    ) -> Iterator[ExtractedAudio]:
        with tempfile.TemporaryDirectory(prefix="pipeline-test-") as temporary_directory:
            self.temporary_path = Path(temporary_directory)
            self.extracted_path = self.temporary_path / "clip.webm"
            self.extracted_path.write_bytes(b"audio")
            yield ExtractedAudio(
                path=self.extracted_path,
                start_seconds=start_seconds,
                end_seconds=end_seconds,
                duration_seconds=end_seconds - start_seconds,
                filename="clip.webm",
                extension=".webm",
                size_bytes=self.extracted_path.stat().st_size,
            )


class FakeNormalizer:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.normalized_path: Path | None = None

    def normalize(self, path: Path) -> NormalizedAudio:
        self.normalized_path = path.parent / "normalized.wav"
        self.normalized_path.write_bytes(b"wav")
        if self.error is not None:
            raise self.error
        return NormalizedAudio(
            path=self.normalized_path,
            sample_rate=16000,
            channels=1,
            format="wav",
            size_bytes=self.normalized_path.stat().st_size,
        )


class FakeTranscriber:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error

    def transcribe(self, path: Path) -> TranscriptionResult:
        if self.error is not None:
            raise self.error
        return TranscriptionResult(
            text="hello world",
            language="en",
            language_probability=0.99,
            model="small",
            segments=(
                TranscribedSegment(id=0, text="hello", start_seconds=-0.001, end_seconds=1.23456),
                TranscribedSegment(id=1, text="world", start_seconds=29.9, end_seconds=31.0),
            ),
        )


def assert_cleaned_up(extractor: FakeExtractor, normalizer: FakeNormalizer) -> None:
    assert extractor.temporary_path is not None
    assert extractor.extracted_path is not None
    assert normalizer.normalized_path is not None
    assert not extractor.temporary_path.exists()
    assert not extractor.extracted_path.exists()
    assert not normalizer.normalized_path.exists()


def test_pipeline_success_builds_safe_response_and_cleans_up() -> None:
    extractor = FakeExtractor()
    normalizer = FakeNormalizer()
    pipeline = TranscriptionPipeline(extractor, normalizer, FakeTranscriber())

    result = pipeline.transcribe(
        youtube_url="https://youtu.be/dQw4w9WgXcQ",
        start_seconds=60,
        end_seconds=90,
    )

    assert result.status == "ok"
    assert result.text == "hello world"
    assert result.clip.start_seconds == 60.0
    assert result.clip.duration_seconds == 30.0
    assert result.segments[0].start_seconds == 0.0
    assert result.segments[0].source_start_seconds == 60.0
    assert result.segments[0].source_end_seconds == 61.235
    assert result.segments[1].end_seconds == 30.0
    assert result.segments[1].source_end_seconds == 90.0
    assert_cleaned_up(extractor, normalizer)


@pytest.mark.parametrize(
    "error",
    [AudioNormalizationFailedError(), AudioNormalizationTimeoutError()],
)
def test_pipeline_cleans_up_when_ffmpeg_fails(error: Exception) -> None:
    extractor = FakeExtractor()
    normalizer = FakeNormalizer(error)
    pipeline = TranscriptionPipeline(extractor, normalizer, FakeTranscriber())

    with pytest.raises(type(error)):
        pipeline.transcribe(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        )

    assert_cleaned_up(extractor, normalizer)


@pytest.mark.parametrize(
    "error",
    [TranscriptionModelUnavailableError(), TranscriptionFailedError()],
)
def test_pipeline_cleans_up_when_transcription_fails(error: Exception) -> None:
    extractor = FakeExtractor()
    normalizer = FakeNormalizer()
    pipeline = TranscriptionPipeline(extractor, normalizer, FakeTranscriber(error))

    with pytest.raises(type(error)):
        pipeline.transcribe(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        )

    assert_cleaned_up(extractor, normalizer)


def test_pipeline_cleans_up_when_response_construction_fails(monkeypatch: pytest.MonkeyPatch) -> None:
    extractor = FakeExtractor()
    normalizer = FakeNormalizer()
    pipeline = TranscriptionPipeline(extractor, normalizer, FakeTranscriber())
    monkeypatch.setattr(
        pipeline,
        "_build_result",
        lambda **kwargs: (_ for _ in ()).throw(RuntimeError("response failed")),
    )

    with pytest.raises(RuntimeError):
        pipeline.transcribe(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        )

    assert_cleaned_up(extractor, normalizer)
