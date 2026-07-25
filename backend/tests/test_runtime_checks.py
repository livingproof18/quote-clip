from pathlib import Path

import pytest

from app.config import Settings
from app.runtime_checks import assert_application_temp_clean, is_ready, readiness_payload, run_runtime_checks


@pytest.mark.unit
def test_readiness_payload_is_safe(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr("app.runtime_checks.shutil.which", lambda name: "C:/secret/path/bin.exe")
    settings = Settings(temporary_processing_root=str(tmp_path), min_temporary_free_bytes=1)

    results = run_runtime_checks(settings)
    payload = readiness_payload(results, "request-1")

    assert payload["service"] == "backend"
    assert payload["request_id"] == "request-1"
    assert "C:/secret" not in str(payload)
    assert "temporary_storage" in payload["dependencies"]
    assert isinstance(is_ready(results), bool)


@pytest.mark.unit
def test_assert_application_temp_clean_detects_owned_leftovers(tmp_path: Path) -> None:
    settings = Settings(temporary_processing_root=str(tmp_path), temporary_directory_prefix="youtube-clip-transcriber-")
    assert assert_application_temp_clean(settings)

    (tmp_path / "youtube-clip-transcriber-leftover").mkdir()

    assert not assert_application_temp_clean(settings)
