#!/usr/bin/env bash
set -euo pipefail

LIVE=0
for arg in "$@"; do
  case "$arg" in
    --live) LIVE=1 ;;
  esac
done
if [[ "$LIVE" == "1" && -z "${LIVE_YOUTUBE_URL:-}" ]]; then
  echo "LIVE_YOUTUBE_URL is required for live acceptance mode." >&2
  exit 1
fi

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

cd "$ROOT/frontend"
npm run test:e2e -- --grep "primary deterministic acceptance flow"

cd "$ROOT/backend"
PYTHON="python"
if [[ -x .venv/bin/python ]]; then PYTHON=".venv/bin/python"; fi
"$PYTHON" -m pytest tests/test_transcription_pipeline.py tests/test_audio_extractor.py -m "not live" --no-cov
"$PYTHON" -m app.cli.check_runtime --assert-temp-clean
if [[ "$LIVE" == "1" ]]; then "$PYTHON" -m pytest -m live; fi
