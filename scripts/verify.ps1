param(
    [switch]$SkipDocker,
    [switch]$InstallPlaywright
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

function Step($Message) { "==> $Message" }

Step "Frontend npm ci"
Push-Location "$Root\frontend"
npm ci
npm run lint
npm run test:unit
npm run build
if ($InstallPlaywright) { npx playwright install chromium }
npm run test:e2e
Pop-Location

Step "Backend dependencies and tests"
Push-Location "$Root\backend"
$Python = if (Test-Path ".\.venv\Scripts\python.exe") { ".\.venv\Scripts\python.exe" } else { "python" }
& $Python -m pip install -r requirements-dev.txt
& $Python -m pip check
& $Python -m app.cli.check_runtime
& $Python -m pytest --cov=app --cov-report=term-missing
Pop-Location

if (-not $SkipDocker -and (Get-Command docker -ErrorAction SilentlyContinue)) {
    Step "Docker Compose config"
    Push-Location $Root
    docker compose config
    Pop-Location
} else {
    Step "Docker checks skipped"
}
