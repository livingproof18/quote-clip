import logging
import shutil
import subprocess
import wave
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings, get_settings
from app.exceptions import (
    AudioNormalizationFailedError,
    AudioNormalizationOutputMissingError,
    AudioNormalizationOutputPathError,
    AudioNormalizationTimeoutError,
    InvalidMediaError,
    MissingRuntimeDependencyError,
    NormalizedAudioTooLargeError,
)
from app.services.storage_limits import ensure_directory_limit, ensure_free_space

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class NormalizedAudio:
    path: Path
    sample_rate: int
    channels: int
    format: str
    size_bytes: int


class AudioNormalizer:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    def normalize(self, input_path: Path) -> NormalizedAudio:
        if shutil.which("ffmpeg") is None:
            raise MissingRuntimeDependencyError("ffmpeg")

        resolved_input = input_path.resolve()
        if input_path.is_symlink():
            raise AudioNormalizationOutputPathError()
        if not resolved_input.is_file() or resolved_input.stat().st_size <= 0:
            raise AudioNormalizationFailedError()

        temporary_path = resolved_input.parent.resolve()
        ensure_free_space(temporary_path, self.settings)
        output_path = (temporary_path / "normalized.wav").resolve()
        if output_path == resolved_input or not output_path.is_relative_to(temporary_path):
            raise AudioNormalizationOutputPathError()

        command = self._build_command(resolved_input, output_path)
        self._run_command(command)
        ensure_directory_limit(temporary_path, self.settings)
        return self._build_result(output_path, temporary_path)

    def _build_command(self, input_path: Path, output_path: Path) -> list[str]:
        return [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-y",
            "-i",
            str(input_path),
            "-vn",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-c:a",
            "pcm_s16le",
            str(output_path),
        ]

    def _run_command(self, command: list[str]) -> None:
        try:
            completed_process = subprocess.run(
                command,
                shell=False,
                capture_output=True,
                text=True,
                timeout=self.settings.ffmpeg_timeout_seconds,
                check=False,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            logger.warning("FFmpeg normalization timed out after %s seconds", exc.timeout)
            raise AudioNormalizationTimeoutError() from exc

        if completed_process.returncode != 0:
            logger.warning(
                "FFmpeg normalization failed with return code %s and stderr length %s",
                completed_process.returncode,
                len(completed_process.stderr or ""),
            )
            raise AudioNormalizationFailedError()

    def _build_result(self, output_path: Path, temporary_path: Path) -> NormalizedAudio:
        resolved_output = output_path.resolve()
        if not resolved_output.is_relative_to(temporary_path):
            raise AudioNormalizationOutputPathError()
        if not resolved_output.is_file():
            raise AudioNormalizationOutputMissingError()
        size_bytes = resolved_output.stat().st_size
        if size_bytes <= 0:
            raise AudioNormalizationOutputMissingError()
        if resolved_output.is_symlink():
            raise AudioNormalizationOutputPathError()
        if size_bytes > self.settings.max_normalized_audio_bytes:
            raise NormalizedAudioTooLargeError()
        self._validate_wav(resolved_output)

        return NormalizedAudio(
            path=resolved_output,
            sample_rate=16000,
            channels=1,
            format="wav",
            size_bytes=size_bytes,
        )

    def _validate_wav(self, path: Path) -> None:
        try:
            with wave.open(str(path), "rb") as wav_file:
                if wav_file.getnchannels() != 1:
                    raise InvalidMediaError()
                if wav_file.getframerate() != 16000:
                    raise InvalidMediaError()
                if wav_file.getsampwidth() != 2:
                    raise InvalidMediaError()
                if wav_file.getnframes() <= 0:
                    raise InvalidMediaError()
        except InvalidMediaError:
            raise
        except Exception as exc:
            raise InvalidMediaError() from exc


audio_normalizer = AudioNormalizer()
