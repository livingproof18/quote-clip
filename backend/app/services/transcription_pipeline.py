from dataclasses import dataclass
import threading

from app.exceptions import ServiceBusyError
from app.services.audio_extractor import AudioExtractor, audio_extractor
from app.services.audio_normalizer import AudioNormalizer, audio_normalizer
from app.services.transcriber import Transcriber, TranscriptionResult, transcriber


@dataclass(frozen=True)
class PipelineClip:
    start_seconds: float
    end_seconds: float
    duration_seconds: float


@dataclass(frozen=True)
class PipelineSegment:
    id: int
    text: str
    start_seconds: float
    end_seconds: float
    source_start_seconds: float
    source_end_seconds: float


@dataclass(frozen=True)
class PipelineTranscriptionResult:
    status: str
    text: str
    language: str | None
    language_probability: float | None
    model: str
    clip: PipelineClip
    segments: tuple[PipelineSegment, ...]


class TranscriptionPipeline:
    def __init__(
        self,
        extractor: AudioExtractor | None = None,
        normalizer: AudioNormalizer | None = None,
        speech_transcriber: Transcriber | None = None,
    ) -> None:
        self.extractor = extractor or audio_extractor
        self.normalizer = normalizer or audio_normalizer
        self.transcriber = speech_transcriber or transcriber
        self._transcription_slot = threading.BoundedSemaphore(value=1)

    def transcribe(
        self,
        *,
        youtube_url: str,
        start_seconds: float,
        end_seconds: float,
    ) -> PipelineTranscriptionResult:
        if not self._transcription_slot.acquire(blocking=False):
            raise ServiceBusyError()
        try:
            with self.extractor.extract(
                youtube_url=youtube_url,
                start_seconds=start_seconds,
                end_seconds=end_seconds,
            ) as extracted:
                normalized = self.normalizer.normalize(extracted.path)
                transcription = self.transcriber.transcribe(normalized.path)
                return self._build_result(
                    transcription=transcription,
                    clip_start_seconds=extracted.start_seconds,
                    clip_end_seconds=extracted.end_seconds,
                    clip_duration_seconds=extracted.duration_seconds,
                )
        finally:
            self._transcription_slot.release()

    def _build_result(
        self,
        *,
        transcription: TranscriptionResult,
        clip_start_seconds: float,
        clip_end_seconds: float,
        clip_duration_seconds: float,
    ) -> PipelineTranscriptionResult:
        clip = PipelineClip(
            start_seconds=round(clip_start_seconds, 3),
            end_seconds=round(clip_end_seconds, 3),
            duration_seconds=round(clip_duration_seconds, 3),
        )
        segments = tuple(
            self._build_segment(
                segment=segment,
                clip_start_seconds=clip_start_seconds,
                clip_duration_seconds=clip_duration_seconds,
            )
            for segment in transcription.segments
        )

        return PipelineTranscriptionResult(
            status="ok",
            text=transcription.text,
            language=transcription.language,
            language_probability=transcription.language_probability,
            model=transcription.model,
            clip=clip,
            segments=segments,
        )

    def _build_segment(
        self,
        *,
        segment: object,
        clip_start_seconds: float,
        clip_duration_seconds: float,
    ) -> PipelineSegment:
        tolerance = 0.001
        start_seconds = max(0.0, float(segment.start_seconds))
        end_seconds = max(start_seconds, float(segment.end_seconds))
        if end_seconds > clip_duration_seconds + tolerance:
            end_seconds = clip_duration_seconds
        if start_seconds > clip_duration_seconds + tolerance:
            start_seconds = clip_duration_seconds
        if start_seconds > end_seconds:
            start_seconds = end_seconds

        start_seconds = round(start_seconds, 3)
        end_seconds = round(end_seconds, 3)

        return PipelineSegment(
            id=int(segment.id),
            text=str(segment.text),
            start_seconds=start_seconds,
            end_seconds=end_seconds,
            source_start_seconds=round(clip_start_seconds + start_seconds, 3),
            source_end_seconds=round(clip_start_seconds + end_seconds, 3),
        )


transcription_pipeline = TranscriptionPipeline()
