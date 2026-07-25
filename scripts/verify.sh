#!/usr/bin/env bash
set -euo pipefail

SKIP_DOCKER=0
INSTALL_PLAYWRIGHT=0
for arg in "$@"; do
  case "$arg" in
    --skip-docker) SKIP_DOCKER=1 ;;
    --install-playwright) INSTALL_PLAYWRIGHT=1 ;;
  esac
done

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

echo "==> Frontend npm ci"
cd "$ROOT/frontend"
npm ci
npm run lint
npm run test:unit
npm run build
if [[ "$INSTALL_PLAYWRIGHT" == "1" ]]; then npx playwright install chromium; fi
npm run test:e2e

echo "==> Backend dependencies and tests"
cd "$ROOT/backend"
PYTHON="python"
if [[ -x .venv/bin/python ]]; then PYTHON=".venv/bin/python"; fi
"$PYTHON" -m pip install -r requirements-dev.txt
"$PYTHON" -m pip check
"$PYTHON" -m app.cli.check_runtime
"$PYTHON" -m pytest --cov=app --cov-report=term-missing

if [[ "$SKIP_DOCKER" != "1" ]] && command -v docker >/dev/null 2>&1; then
  echo "==> Docker Compose config"
  cd "$ROOT"
  docker compose config
else
  echo "==> Docker checks skipped"
fi
