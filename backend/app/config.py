from functools import lru_cache
from urllib.parse import urlparse

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "YouTube Clip Transcriber API"
    app_env: str = "development"
    frontend_origin: str = "http://localhost:3000"
    frontend_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    max_clip_duration_seconds: float = Field(default=600.0, gt=0)
    extraction_timeout_seconds: float = Field(default=180.0, gt=0)
    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_beam_size: int = Field(default=5, gt=0)
    whisper_vad_filter: bool = True
    whisper_model_download_root: str = ""
    ffmpeg_timeout_seconds: float = Field(default=60.0, gt=0)
    yt_dlp_retries: int = Field(default=2, ge=0, le=10)
    max_extracted_audio_bytes: int = Field(default=250 * 1024 * 1024, gt=0)
    max_normalized_audio_bytes: int = Field(default=250 * 1024 * 1024, gt=0)
    max_temporary_directory_bytes: int = Field(default=300 * 1024 * 1024, gt=0)
    min_temporary_free_bytes: int = Field(default=512 * 1024 * 1024, gt=0)
    temporary_directory_prefix: str = "youtube-clip-transcriber-"
    temporary_processing_root: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    @field_validator("frontend_origin", "frontend_origins")
    @classmethod
    def validate_frontend_origins(cls, value: str) -> str:
        origins = cls._parse_origin_values(value)
        if not origins:
            raise ValueError("At least one frontend origin must be configured.")
        return value

    @field_validator("temporary_directory_prefix")
    @classmethod
    def validate_temporary_directory_prefix(cls, value: str) -> str:
        if not value or any(character in value for character in "\\/:"):
            raise ValueError("Temporary directory prefix must be a simple file-name prefix.")
        return value

    @property
    def allowed_frontend_origins(self) -> list[str]:
        origins = [
            *self._parse_origin_values(self.frontend_origins),
            *self._parse_origin_values(self.frontend_origin),
        ]
        return list(dict.fromkeys(origins))

    @staticmethod
    def _parse_origin_values(value: str) -> list[str]:
        origins: list[str] = []
        for raw_origin in value.split(","):
            origin = raw_origin.strip().rstrip("/")
            if not origin:
                continue

            parsed = urlparse(origin)
            if parsed.scheme not in {"http", "https"}:
                raise ValueError("Frontend origins must use HTTP or HTTPS.")
            if not parsed.hostname:
                raise ValueError("Frontend origins must include a host.")
            if parsed.username or parsed.password:
                raise ValueError("Frontend origins must not include credentials.")
            if parsed.path or parsed.params or parsed.query or parsed.fragment:
                raise ValueError("Frontend origins must not include paths, queries, or fragments.")

            netloc = parsed.netloc.lower()
            origins.append(f"{parsed.scheme}://{netloc}")

        return list(dict.fromkeys(origins))


@lru_cache
def get_settings() -> Settings:
    return Settings()
