import importlib.util
import platform
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from app.config import Settings, get_settings
from app.services.storage_limits import ensure_free_space, get_temporary_root


@dataclass(frozen=True)
class RuntimeCheckResult:
    name: str
    status: str
    version: str | None = None
    required: bool = True


def _module_available(module_name: str) -> bool:
    return importlib.util.find_spec(module_name) is not None


def _executable_version(name: str, args: list[str]) -> str | None:
    if shutil.which(name) is None:
        return None
    try:
        completed = subprocess.run(
            [name, *args],
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
            stdin=subprocess.DEVNULL,
        )
    except Exception:
        return "available"
    first_line = (completed.stdout or completed.stderr).splitlines()[0:1]
    return first_line[0].strip() if first_line else "available"


def _temporary_storage_available(settings: Settings) -> bool:
    root = get_temporary_root(settings)
    try:
        with tempfile.TemporaryDirectory(prefix=settings.temporary_directory_prefix, dir=root) as directory:
            path = Path(directory)
            probe = path / "probe.tmp"
            probe.write_text("ok", encoding="utf-8")
            ensure_free_space(path, settings)
            probe.unlink()
        return True
    except Exception:
        return False


def run_runtime_checks(settings: Settings | None = None) -> list[RuntimeCheckResult]:
    active_settings = settings or get_settings()
    checks = [
        RuntimeCheckResult("python", "available", platform.python_version()),
        RuntimeCheckResult("yt_dlp", "available" if _module_available("yt_dlp") else "unavailable"),
        RuntimeCheckResult("faster_whisper", "available" if _module_available("faster_whisper") else "unavailable"),
        RuntimeCheckResult("ffmpeg", "available" if shutil.which("ffmpeg") else "unavailable", _executable_version("ffmpeg", ["-version"])),
        RuntimeCheckResult("ffprobe", "available" if shutil.which("ffprobe") else "unavailable", _executable_version("ffprobe", ["-version"])),
        RuntimeCheckResult("deno", "available" if shutil.which("deno") else "unavailable", _executable_version("deno", ["--version"])),
        RuntimeCheckResult("configuration", "available"),
        RuntimeCheckResult("temporary_storage", "available" if _temporary_storage_available(active_settings) else "unavailable"),
    ]
    return checks


def is_ready(results: list[RuntimeCheckResult]) -> bool:
    return all(result.status == "available" for result in results if result.required)


def readiness_payload(results: list[RuntimeCheckResult], request_id: str | None = None) -> dict[str, object]:
    payload: dict[str, object] = {
        "status": "ready" if is_ready(results) else "not_ready",
        "service": "backend",
        "dependencies": {
            result.name: result.status
            for result in results
            if result.name not in {"python", "configuration"}
        },
    }
    if request_id:
        payload["request_id"] = request_id
    return payload


def assert_application_temp_clean(settings: Settings | None = None) -> bool:
    active_settings = settings or get_settings()
    root = Path(get_temporary_root(active_settings) or tempfile.gettempdir())
    return not any(root.glob(f"{active_settings.temporary_directory_prefix}*"))


def runtime_report_lines(results: list[RuntimeCheckResult]) -> list[str]:
    lines = [f"runtime status: {'ready' if is_ready(results) else 'not ready'}"]
    for result in results:
        version = f" ({result.version})" if result.version else ""
        lines.append(f"{result.name}: {result.status}{version}")
    return lines
