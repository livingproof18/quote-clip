import shutil
from pathlib import Path

from app.config import Settings, get_settings
from app.exceptions import InsufficientTemporaryStorageError, TemporaryStorageLimitExceededError


def get_temporary_root(settings: Settings | None = None) -> str | None:
    configured = (settings or get_settings()).temporary_processing_root.strip()
    return configured or None


def ensure_free_space(path: Path, settings: Settings | None = None) -> None:
    active_settings = settings or get_settings()
    usage = shutil.disk_usage(path)
    if usage.free < active_settings.min_temporary_free_bytes:
        raise InsufficientTemporaryStorageError()


def directory_size_bytes(path: Path) -> int:
    total = 0
    for item in path.rglob("*"):
        if item.is_symlink():
            continue
        if item.is_file():
            total += item.stat().st_size
    return total


def ensure_directory_limit(path: Path, settings: Settings | None = None) -> None:
    active_settings = settings or get_settings()
    if directory_size_bytes(path) > active_settings.max_temporary_directory_bytes:
        raise TemporaryStorageLimitExceededError()
