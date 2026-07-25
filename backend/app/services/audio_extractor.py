import importlib.util
import logging
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings, get_settings
from app.exceptions import (
    ExtractionFailedError,
    ExtractionOutputMissingError,
    ExtractionOutputPathError,
    ExtractionTimeoutError,
    ExtractedAudioTooLargeError,
    LiveVideoUnsupportedError,
    MissingRuntimeDependencyError,
    AudioUnavailableError,
    UnsupportedVideoError,
    VideoDownloadFailedError,
    VideoPrivateError,
    VideoRegionRestrictedError,
    VideoRestrictedError,
    VideoUnavailableError,
)
from app.services.storage_limits import ensure_directory_limit, ensure_free_space, get_temporary_root

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ExtractedAudio:
    path: Path
    start_seconds: float
    end_seconds: float
    duration_seconds: float
    filename: str
    extension: str
    size_bytes: int


class AudioExtractor:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    @contextmanager
    def extract(
        self,
        *,
        youtube_url: str,
        start_seconds: float,
        end_seconds: float,
    ) -> Iterator[ExtractedAudio]:
        self._check_runtime_dependencies()

        temporary_root = get_temporary_root(self.settings)
        with tempfile.TemporaryDirectory(
            prefix=self.settings.temporary_directory_prefix,
            dir=temporary_root,
        ) as temporary_directory:
            temporary_path = Path(temporary_directory).resolve()
            ensure_free_space(temporary_path, self.settings)
            command = self._build_command(
                youtube_url=youtube_url,
                start_seconds=start_seconds,
                end_seconds=end_seconds,
                temporary_path=temporary_path,
            )

            completed_process = self._run_command(command)
            ensure_directory_limit(temporary_path, self.settings)
            extracted_path = self._resolve_output_path(
                stdout=completed_process.stdout,
                temporary_path=temporary_path,
            )
            extracted_audio = self._build_result(
                path=extracted_path,
                start_seconds=start_seconds,
                end_seconds=end_seconds,
            )
            ensure_directory_limit(temporary_path, self.settings)

            yield extracted_audio

    def _check_runtime_dependencies(self) -> None:
        if importlib.util.find_spec("yt_dlp") is None:
            raise MissingRuntimeDependencyError("yt-dlp")

        for executable in ("ffmpeg", "ffprobe", "deno"):
            if shutil.which(executable) is None:
                raise MissingRuntimeDependencyError(executable)

    def _build_command(
        self,
        *,
        youtube_url: str,
        start_seconds: float,
        end_seconds: float,
        temporary_path: Path,
    ) -> list[str]:
        section = f"*{start_seconds:.3f}-{end_seconds:.3f}"
        output_template = str(temporary_path / "clip.%(ext)s")

        return [
            sys.executable,
            "-m",
            "yt_dlp",
            "--ignore-config",
            "--retries",
            str(self.settings.yt_dlp_retries),
            "--fragment-retries",
            str(self.settings.yt_dlp_retries),
            "--file-access-retries",
            str(self.settings.yt_dlp_retries),
            "--socket-timeout",
            str(max(1, int(self.settings.extraction_timeout_seconds))),
            "--no-playlist",
            "--format",
            "bestaudio/best",
            "--extract-audio",
            "--audio-format",
            "best",
            "--download-sections",
            section,
            "--output",
            output_template,
            "--print",
            "after_move:filepath",
            "--no-progress",
            youtube_url,
        ]

    def _run_command(self, command: list[str]) -> subprocess.CompletedProcess[str]:
        try:
            completed_process = subprocess.run(
                command,
                shell=False,
                capture_output=True,
                text=True,
                timeout=self.settings.extraction_timeout_seconds,
                check=False,
                stdin=subprocess.DEVNULL,
            )
        except subprocess.TimeoutExpired as exc:
            logger.warning("yt-dlp extraction timed out after %s seconds", exc.timeout)
            raise ExtractionTimeoutError() from exc

        if completed_process.returncode != 0:
            logger.warning(
                "yt-dlp extraction failed with return code %s, stdout length %s, "
                "stderr length %s",
                completed_process.returncode,
                len(completed_process.stdout or ""),
                len(completed_process.stderr or ""),
            )
            raise self._classify_failure(completed_process.stderr or "")

        return completed_process

    def _resolve_output_path(self, *, stdout: str, temporary_path: Path) -> Path:
        output_lines = [line.strip() for line in stdout.splitlines() if line.strip()]
        if len(output_lines) != 1:
            logger.warning("yt-dlp returned %s output path lines", len(output_lines))
            raise ExtractionOutputPathError()

        extracted_path = Path(output_lines[0]).resolve()
        if not extracted_path.is_relative_to(temporary_path):
            logger.warning(
                "yt-dlp returned an output path outside the temporary directory"
            )
            raise ExtractionOutputPathError()
        if extracted_path.name.count(".") < 1 or extracted_path.stem != "clip":
            logger.warning("yt-dlp returned an unexpected output filename")
            raise ExtractionOutputPathError()
        if not extracted_path.is_file():
            logger.warning("yt-dlp did not produce the reported output file")
            raise ExtractionOutputMissingError()
        if extracted_path.is_symlink():
            logger.warning("yt-dlp produced a symlink output")
            raise ExtractionOutputPathError()
        if extracted_path.stat().st_size <= 0:
            logger.warning("yt-dlp produced an empty output file")
            raise ExtractionOutputMissingError()
        if extracted_path.stat().st_size > self.settings.max_extracted_audio_bytes:
            logger.warning("yt-dlp output exceeded configured size limit")
            raise ExtractedAudioTooLargeError()

        return extracted_path

    def _classify_failure(self, stderr: str) -> ExtractionFailedError:
        normalized = stderr.lower()
        if "private video" in normalized or "this video is private" in normalized:
            return VideoPrivateError()
        if "not available in your country" in normalized or "geo" in normalized and "restricted" in normalized:
            return VideoRegionRestrictedError()
        if "sign in" in normalized or "age-restricted" in normalized or "confirm your age" in normalized:
            return VideoRestrictedError()
        if "live event" in normalized or "is live" in normalized or "live stream" in normalized:
            return LiveVideoUnsupportedError()
        if "no video formats" in normalized or "requested format is not available" in normalized or "audio" in normalized and "unavailable" in normalized:
            return AudioUnavailableError()
        if "unsupported url" in normalized or "not a valid url" in normalized:
            return UnsupportedVideoError()
        if "video unavailable" in normalized or "this video is unavailable" in normalized or "removed" in normalized:
            return VideoUnavailableError()
        if "download" in normalized:
            return VideoDownloadFailedError()
        return ExtractionFailedError()

    def _build_result(
        self,
        *,
        path: Path,
        start_seconds: float,
        end_seconds: float,
    ) -> ExtractedAudio:
        return ExtractedAudio(
            path=path,
            start_seconds=start_seconds,
            end_seconds=end_seconds,
            duration_seconds=end_seconds - start_seconds,
            filename=path.name,
            extension=path.suffix,
            size_bytes=path.stat().st_size,
        )


audio_extractor = AudioExtractor()
