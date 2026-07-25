param([switch]$Live)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

if ($Live -and -not $env:LIVE_YOUTUBE_URL) {
    throw "LIVE_YOUTUBE_URL is required for live acceptance mode."
}

Push-Location "$Root\frontend"
npm run test:e2e -- --grep "primary deterministic acceptance flow"
Pop-Location

Push-Location "$Root\backend"
$Python = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
& $Python -m pytest tests/test_transcription_pipeline.py tests/test_audio_extractor.py -m "not live" --no-cov
& $Python -m app.cli.check_runtime --assert-temp-clean
if ($Live) { & $Python -m pytest -m live }
Pop-Location
