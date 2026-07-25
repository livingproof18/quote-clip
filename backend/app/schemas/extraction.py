import math
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse

from pydantic import BaseModel, ConfigDict, field_validator, model_validator


ALLOWED_YOUTUBE_HOSTS = {
    "youtube.com",
    "www.youtube.com",
    "m.youtube.com",
    "music.youtube.com",
    "youtu.be",
    "www.youtu.be",
}

VIDEO_ID_PATTERN = r"^[A-Za-z0-9_-]{6,128}$"


def _valid_video_id(value: str | None) -> bool:
    import re

    return value is not None and re.fullmatch(VIDEO_ID_PATTERN, value) is not None


def canonical_youtube_url(value: str) -> str:
    url = value.strip()
    if not url:
        raise ValueError("YouTube URL is required.")

    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        raise ValueError("YouTube URL must use HTTP or HTTPS.")
    if parsed.username or parsed.password:
        raise ValueError("YouTube URL must not include credentials.")

    hostname = parsed.hostname.lower().rstrip(".") if parsed.hostname else ""
    if hostname not in ALLOWED_YOUTUBE_HOSTS:
        raise ValueError("YouTube URL host is not supported.")

    path_parts = [part for part in parsed.path.split("/") if part]
    video_id: str | None = None
    if hostname in {"youtu.be", "www.youtu.be"}:
        video_id = path_parts[0] if path_parts else None
    else:
        query = parse_qs(parsed.query, keep_blank_values=False)
        candidate = query.get("v", [None])[0]
        if _valid_video_id(candidate):
            video_id = candidate
        elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed"}:
            video_id = path_parts[1]

    if not _valid_video_id(video_id):
        raise ValueError("YouTube URL must identify a video.")

    return f"https://www.youtube.com/watch?{urlencode({'v': video_id})}"


class ExtractionRequest(BaseModel):
    youtube_url: str
    start_seconds: float
    end_seconds: float

    model_config = ConfigDict(allow_inf_nan=False)

    @field_validator("youtube_url")
    @classmethod
    def validate_youtube_url(cls, value: str) -> str:
        return canonical_youtube_url(value)

    @field_validator("start_seconds", "end_seconds")
    @classmethod
    def validate_finite_timestamp(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("Timestamp values must be finite numbers.")
        return value

    @model_validator(mode="after")
    def validate_time_range(self) -> "ExtractionRequest":
        if self.start_seconds < 0:
            raise ValueError("start_seconds must be greater than or equal to 0.")
        if self.end_seconds <= self.start_seconds:
            raise ValueError("end_seconds must be greater than start_seconds.")
        return self

    @property
    def duration_seconds(self) -> float:
        return self.end_seconds - self.start_seconds

    def validate_max_duration(self, max_duration_seconds: float) -> None:
        if self.duration_seconds > max_duration_seconds:
            raise ValueError(
                f"Clip duration must not exceed {max_duration_seconds:g} seconds."
            )


class ClipMetadata(BaseModel):
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    filename: str
    extension: str
    size_bytes: int


class ExtractionResponse(BaseModel):
    status: str
    message: str
    clip: ClipMetadata


def error_detail(code: str, message: str) -> dict[str, Any]:
    return {
        "code": code,
        "message": message,
    }
