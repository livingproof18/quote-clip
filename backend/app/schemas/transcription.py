from pydantic import BaseModel

from app.schemas.extraction import ExtractionRequest


class TranscriptionRequest(ExtractionRequest):
    include_segments: bool = True


class TranscriptionClipMetadata(BaseModel):
    start_seconds: float
    end_seconds: float
    duration_seconds: float


class TranscriptionSegmentResponse(BaseModel):
    id: int
    text: str
    start_seconds: float
    end_seconds: float
    source_start_seconds: float
    source_end_seconds: float


class TranscriptionResponse(BaseModel):
    status: str
    text: str
    language: str | None
    language_probability: float | None
    model: str
    clip: TranscriptionClipMetadata
    segments: list[TranscriptionSegmentResponse] | None
