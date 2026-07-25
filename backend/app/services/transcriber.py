import importlib.util
import logging
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.config import Settings, get_settings
from app.exceptions import (
    MissingRuntimeDependencyError,
    TranscriptionFailedError,
    TranscriptionModelUnavailableError,
)

logger = logging.getLogger(__name__)

ModelProvider = Callable[..., Any]


@dataclass(frozen=True)
class TranscribedSegment:
    id: int
    text: str
    start_seconds: float
    end_seconds: float


@dataclass(frozen=True)
class TranscriptionResult:
    text: str
    language: str | None
    language_probability: float | None
    segments: tuple[TranscribedSegment, ...]
    model: str


class Transcriber:
    def __init__(
        self,
        settings: Settings | None = None,
        model_provider: ModelProvider | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._model_provider = model_provider
        self._model: Any | None = None
        self._model_lock = threading.Lock()

    def transcribe(self, normalized_audio_path: Path) -> TranscriptionResult:
        model = self._get_model()
        try:
            segments_generator, info = model.transcribe(
                str(normalized_audio_path),
                beam_size=self.settings.whisper_beam_size,
                vad_filter=self.settings.whisper_vad_filter,
                word_timestamps=False,
            )
            raw_segments = list(segments_generator)
        except Exception as exc:
            logger.warning("Transcription inference failed: %s", type(exc).__name__)
            raise TranscriptionFailedError() from exc

        segments = self._build_segments(raw_segments)
        text = " ".join(segment.text for segment in segments)
        language = getattr(info, "language", None) if segments else None
        language_probability = (
            getattr(info, "language_probability", None) if segments else None
        )

        return TranscriptionResult(
            text=text,
            language=language,
            language_probability=language_probability,
            segments=tuple(segments),
            model=self.settings.whisper_model,
        )

    def _get_model(self) -> Any:
        if self._model is not None:
            return self._model

        with self._model_lock:
            if self._model is not None:
                return self._model

            provider = self._get_model_provider()
            kwargs: dict[str, Any] = {
                "device": self.settings.whisper_device,
                "compute_type": self.settings.whisper_compute_type,
            }
            download_root = self.settings.whisper_model_download_root.strip()
            if download_root:
                kwargs["download_root"] = download_root

            try:
                model = provider(self.settings.whisper_model, **kwargs)
            except Exception as exc:
                logger.warning("Whisper model initialization failed: %s", type(exc).__name__)
                raise TranscriptionModelUnavailableError() from exc

            self._model = model
            return model

    def _get_model_provider(self) -> ModelProvider:
        if self._model_provider is not None:
            return self._model_provider
        if importlib.util.find_spec("faster_whisper") is None:
            raise MissingRuntimeDependencyError("faster-whisper")

        try:
            from faster_whisper import WhisperModel
        except Exception as exc:
            logger.warning("faster-whisper import failed: %s", type(exc).__name__)
            raise MissingRuntimeDependencyError("faster-whisper") from exc

        return WhisperModel

    def _build_segments(self, raw_segments: Iterable[Any]) -> list[TranscribedSegment]:
        segments: list[TranscribedSegment] = []
        for index, raw_segment in enumerate(raw_segments):
            text = " ".join(str(getattr(raw_segment, "text", "")).split())
            if not text:
                continue

            start_seconds = max(0.0, float(getattr(raw_segment, "start", 0.0)))
            end_seconds = max(start_seconds, float(getattr(raw_segment, "end", start_seconds)))
            segment_id = int(getattr(raw_segment, "id", index))
            segments.append(
                TranscribedSegment(
                    id=segment_id,
                    text=text,
                    start_seconds=start_seconds,
                    end_seconds=end_seconds,
                )
            )

        return segments


transcriber = Transcriber()
