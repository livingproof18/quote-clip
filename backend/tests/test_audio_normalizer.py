import subprocess
import tempfile
import wave
from pathlib import Path

import pytest

from app.config import Settings
from app.exceptions import (
    AudioNormalizationFailedError,
    AudioNormalizationOutputMissingError,
    AudioNormalizationOutputPathError,
    AudioNormalizationTimeoutError,
    MissingRuntimeDependencyError,
)
from app.services import audio_normalizer as audio_normalizer_module
from app.services.audio_normalizer import AudioNormalizer


def write_valid_wav(path: Path) -> None:
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(16000)
        wav_file.writeframes(b"\x00\x00" * 16)


def make_normalizer() -> AudioNormalizer:
    return AudioNormalizer(Settings(ffmpeg_timeout_seconds=9))


def completed_process(args: list[str], returncode: int = 0) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=args,
        returncode=returncode,
        stdout="",
        stderr="",
    )


def test_ffmpeg_command_construction_and_success(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    normalizer = make_normalizer()
    input_path = tmp_path / "clip.webm"
    input_path.write_bytes(b"audio")
    captured: dict[str, object] = {}

    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: "ffmpeg")

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        output_path = Path(command[-1])
        write_valid_wav(output_path)
        captured["command"] = command
        captured["kwargs"] = kwargs
        return completed_process(command)

    monkeypatch.setattr(audio_normalizer_module.subprocess, "run", fake_run)

    normalized = normalizer.normalize(input_path)

    command = captured["command"]
    kwargs = captured["kwargs"]
    assert isinstance(command, list)
    assert command[:6] == ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
    assert "-vn" in command
    assert command[command.index("-ac") + 1] == "1"
    assert command[command.index("-ar") + 1] == "16000"
    assert command[command.index("-c:a") + 1] == "pcm_s16le"
    assert command[-1] == str((tmp_path / "normalized.wav").resolve())
    assert kwargs["shell"] is False
    assert kwargs["capture_output"] is True
    assert kwargs["text"] is True
    assert kwargs["stdin"] == subprocess.DEVNULL
    assert kwargs["timeout"] == 9
    assert normalized.path == (tmp_path / "normalized.wav").resolve()
    assert normalized.sample_rate == 16000
    assert normalized.channels == 1
    assert normalized.format == "wav"
    assert normalized.size_bytes > 0


def test_ffmpeg_missing_raises_dependency_error(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    input_path = tmp_path / "clip.webm"
    input_path.write_bytes(b"audio")
    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: None)

    with pytest.raises(MissingRuntimeDependencyError):
        make_normalizer().normalize(input_path)


def test_nonzero_ffmpeg_exit_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    input_path = tmp_path / "clip.webm"
    input_path.write_bytes(b"audio")
    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: "ffmpeg")
    monkeypatch.setattr(
        audio_normalizer_module.subprocess,
        "run",
        lambda command, **kwargs: completed_process(command, returncode=1),
    )

    with pytest.raises(AudioNormalizationFailedError):
        make_normalizer().normalize(input_path)


def test_ffmpeg_timeout_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    input_path = tmp_path / "clip.webm"
    input_path.write_bytes(b"audio")
    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: "ffmpeg")

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired(command, timeout=9)

    monkeypatch.setattr(audio_normalizer_module.subprocess, "run", fake_run)

    with pytest.raises(AudioNormalizationTimeoutError):
        make_normalizer().normalize(input_path)


def test_missing_output_file_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    input_path = tmp_path / "clip.webm"
    input_path.write_bytes(b"audio")
    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: "ffmpeg")
    monkeypatch.setattr(
        audio_normalizer_module.subprocess,
        "run",
        lambda command, **kwargs: completed_process(command),
    )

    with pytest.raises(AudioNormalizationOutputMissingError):
        make_normalizer().normalize(input_path)


def test_empty_output_file_raises(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    input_path = tmp_path / "clip.webm"
    input_path.write_bytes(b"audio")
    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: "ffmpeg")

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        Path(command[-1]).write_bytes(b"")
        return completed_process(command)

    monkeypatch.setattr(audio_normalizer_module.subprocess, "run", fake_run)

    with pytest.raises(AudioNormalizationOutputMissingError):
        make_normalizer().normalize(input_path)


def test_output_path_outside_temp_directory_is_rejected(tmp_path: Path) -> None:
    output_path = tmp_path / "outside.wav"
    output_path.write_bytes(b"wav")
    temporary_path = tmp_path / "temp"
    temporary_path.mkdir()

    with pytest.raises(AudioNormalizationOutputPathError):
        make_normalizer()._build_result(output_path, temporary_path)


def test_files_are_removed_after_surrounding_temporary_context(monkeypatch: pytest.MonkeyPatch) -> None:
    normalizer = make_normalizer()
    captured: dict[str, Path] = {}
    monkeypatch.setattr(audio_normalizer_module.shutil, "which", lambda name: "ffmpeg")

    def fake_run(command: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        write_valid_wav(Path(command[-1]))
        return completed_process(command)

    monkeypatch.setattr(audio_normalizer_module.subprocess, "run", fake_run)

    with tempfile.TemporaryDirectory(prefix="normalizer-test-") as temporary_directory:
        temporary_path = Path(temporary_directory)
        input_path = temporary_path / "clip.webm"
        input_path.write_bytes(b"audio")
        normalized = normalizer.normalize(input_path)
        captured["temporary_path"] = temporary_path
        captured["input_path"] = input_path
        captured["normalized_path"] = normalized.path
        assert input_path.exists()
        assert normalized.path.exists()

    assert not captured["temporary_path"].exists()
    assert not captured["input_path"].exists()
    assert not captured["normalized_path"].exists()
