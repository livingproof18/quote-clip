import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.exceptions import (
    ExtractionFailedError,
    ExtractionOutputMissingError,
    ExtractionOutputPathError,
    ExtractionTimeoutError,
)
from app.schemas.extraction import ExtractionRequest
from app.services import audio_extractor as audio_extractor_module
from app.services.audio_extractor import AudioExtractor


def make_extractor() -> AudioExtractor:
    return AudioExtractor(
        Settings(
            extraction_timeout_seconds=12,
            max_clip_duration_seconds=600,
        )
    )


def disable_dependency_checks(monkeypatch: pytest.MonkeyPatch, extractor: AudioExtractor) -> None:
    monkeypatch.setattr(extractor, "_check_runtime_dependencies", lambda: None)


def completed_process(args: list[str], stdout: str, returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=args,
        returncode=returncode,
        stdout=stdout,
        stderr="",
    )


def extract_output_directory(command: list[str]) -> Path:
    output_template = command[command.index("--output") + 1]
    return Path(output_template).parent


@pytest.mark.parametrize(
    "youtube_url",
    [
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtu.be/dQw4w9WgXcQ",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    ],
)
def test_valid_youtube_urls_are_accepted(youtube_url: str) -> None:
    request = ExtractionRequest(
        youtube_url=youtube_url,
        start_seconds=60,
        end_seconds=90,
    )

    assert request.youtube_url == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
    assert request.duration_seconds == 30


@pytest.mark.parametrize(
    "youtube_url",
    [
        "",
        "https://example.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
        "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "file:///tmp/video.mp4",
        "C:\\media\\video.mp4",
        "https://user:pass@www.youtube.com/watch?v=dQw4w9WgXcQ",
    ],
)
def test_invalid_youtube_urls_are_rejected(youtube_url: str) -> None:
    with pytest.raises(ValidationError):
        ExtractionRequest(
            youtube_url=youtube_url,
            start_seconds=0,
            end_seconds=5,
        )


@pytest.mark.parametrize(
    ("start_seconds", "end_seconds"),
    [
        (-1, 5),
        (5, 5),
        (10, 5),
        (float("nan"), 5),
        (0, float("inf")),
        (0, float("-inf")),
    ],
)
def test_invalid_timestamps_are_rejected(start_seconds: float, end_seconds: float) -> None:
    with pytest.raises(ValidationError):
        ExtractionRequest(
            youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            start_seconds=start_seconds,
            end_seconds=end_seconds,
        )


def test_clip_exceeding_max_duration_is_rejected() -> None:
    request = ExtractionRequest(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        start_seconds=0,
        end_seconds=601,
    )

    with pytest.raises(ValueError):
        request.validate_max_duration(600)


def test_command_construction_and_successful_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    extractor = make_extractor()
    disable_dependency_checks(monkeypatch, extractor)
    captured: dict[str, object] = {}

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = extract_output_directory(command)
        output_file = output_directory / "clip.webm"
        output_file.write_bytes(b"audio")
        captured["command"] = command
        captured["kwargs"] = kwargs
        captured["output_directory"] = output_directory
        return completed_process(command, f"{output_file}\n")

    monkeypatch.setattr(audio_extractor_module.subprocess, "run", fake_run)

    with extractor.extract(
        youtube_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        start_seconds=60,
        end_seconds=90,
    ) as extracted_audio:
        command = captured["command"]
        kwargs = captured["kwargs"]
        output_directory = captured["output_directory"]

        assert isinstance(command, list)
        assert command[0] == sys.executable
        assert command[1:3] == ["-m", "yt_dlp"]
        assert "--ignore-config" in command
        assert "--no-playlist" in command
        assert "--download-sections" in command
        assert command[command.index("--download-sections") + 1] == "*60.000-90.000"
        assert command[-1] == "https://www.youtube.com/watch?v=dQw4w9WgXcQ"
        assert kwargs["shell"] is False
        assert kwargs["capture_output"] is True
        assert kwargs["text"] is True
        assert kwargs["timeout"] == 12
        assert kwargs["stdin"] == subprocess.DEVNULL
        assert extracted_audio.path.exists()
        assert extracted_audio.path.is_relative_to(output_directory)
        assert extracted_audio.filename == "clip.webm"
        assert extracted_audio.extension == ".webm"
        assert extracted_audio.size_bytes == 5
        assert extracted_audio.duration_seconds == 30

    assert not output_directory.exists()


def test_nonzero_yt_dlp_exit_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    extractor = make_extractor()
    disable_dependency_checks(monkeypatch, extractor)
    captured: dict[str, Path] = {}

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = extract_output_directory(command)
        (output_directory / "debug.tmp").write_text("temporary", encoding="utf-8")
        captured["output_directory"] = output_directory
        return completed_process(command, "", returncode=1)

    monkeypatch.setattr(audio_extractor_module.subprocess, "run", fake_run)

    with pytest.raises(ExtractionFailedError):
        with extractor.extract(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        ):
            pass

    assert not captured["output_directory"].exists()


def test_subprocess_timeout_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    extractor = make_extractor()
    disable_dependency_checks(monkeypatch, extractor)
    captured: dict[str, Path] = {}

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = extract_output_directory(command)
        (output_directory / "debug.tmp").write_text("temporary", encoding="utf-8")
        captured["output_directory"] = output_directory
        raise subprocess.TimeoutExpired(command, timeout=12)

    monkeypatch.setattr(audio_extractor_module.subprocess, "run", fake_run)

    with pytest.raises(ExtractionTimeoutError):
        with extractor.extract(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        ):
            pass

    assert not captured["output_directory"].exists()


def test_missing_output_file_cleans_up(monkeypatch: pytest.MonkeyPatch) -> None:
    extractor = make_extractor()
    disable_dependency_checks(monkeypatch, extractor)
    captured: dict[str, Path] = {}

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = extract_output_directory(command)
        output_file = output_directory / "clip.webm"
        captured["output_directory"] = output_directory
        return completed_process(command, f"{output_file}\n")

    monkeypatch.setattr(audio_extractor_module.subprocess, "run", fake_run)

    with pytest.raises(ExtractionOutputMissingError):
        with extractor.extract(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        ):
            pass

    assert not captured["output_directory"].exists()


def test_unexpected_output_path_cleans_up(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    extractor = make_extractor()
    disable_dependency_checks(monkeypatch, extractor)
    captured: dict[str, Path] = {}
    outside_file = tmp_path / "clip.webm"
    outside_file.write_bytes(b"audio")

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = extract_output_directory(command)
        (output_directory / "debug.tmp").write_text("temporary", encoding="utf-8")
        captured["output_directory"] = output_directory
        return completed_process(command, f"{outside_file}\n")

    monkeypatch.setattr(audio_extractor_module.subprocess, "run", fake_run)

    with pytest.raises(ExtractionOutputPathError):
        with extractor.extract(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        ):
            pass

    assert not captured["output_directory"].exists()


def test_context_manager_cleans_up_when_consumer_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    extractor = make_extractor()
    disable_dependency_checks(monkeypatch, extractor)
    captured: dict[str, Path] = {}

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_directory = extract_output_directory(command)
        output_file = output_directory / "clip.webm"
        output_file.write_bytes(b"audio")
        captured["output_directory"] = output_directory
        return completed_process(command, f"{output_file}\n")

    monkeypatch.setattr(audio_extractor_module.subprocess, "run", fake_run)

    with pytest.raises(RuntimeError):
        with extractor.extract(
            youtube_url="https://youtu.be/dQw4w9WgXcQ",
            start_seconds=0,
            end_seconds=5,
        ) as extracted_audio:
            assert extracted_audio.path.exists()
            raise RuntimeError("future transcription failed")

    assert not captured["output_directory"].exists()
