# YouTube Clip Transcriber

Local-first web app for transcribing a selected section of a YouTube video. Paste a supported YouTube URL, load the embedded player, choose a clip range, transcribe it through the FastAPI backend, edit the returned text, and copy the edited transcript.

Use this only for content you own or have permission to process. The app does not provide login, cookies, proxying, restriction bypass, persistent history, persistent media storage, speaker diarization, translation, or a public multi-user service layer.

## Architecture

```text
Next.js browser interface
        ↓
FastAPI /api/transcribe
        ↓
yt-dlp
        ↓
FFmpeg
        ↓
faster-whisper
        ↓
JSON response
        ↓
Editable transcript
```

## Requirements

- Node.js 22 LTS and npm
- Python 3.12 recommended for Docker parity
- FFmpeg and FFprobe on `PATH`
- Deno on `PATH`
- Optional Docker Desktop with Compose v2

## Native Setup

Windows PowerShell:

```powershell
cd frontend
npm ci
npm run dev
```

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m app.cli.check_runtime
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

macOS/Linux:

```bash
cd frontend
npm ci
npm run dev
```

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m app.cli.check_runtime
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open `http://localhost:3000`. Backend API docs are at `http://localhost:8000/docs`.

## Docker Setup

```powershell
docker compose build
docker compose up -d
docker compose ps
docker compose logs -f
docker compose down
```

URLs:

- Frontend: `http://localhost:3000`
- Frontend health: `http://localhost:3000/api/health`
- Backend: `http://localhost:8000`
- Backend liveness: `http://localhost:8000/health`
- Backend readiness: `http://localhost:8000/ready`
- Backend docs: `http://localhost:8000/docs`

The Compose stack mounts a named `whisper-model-cache` volume for reusable faster-whisper model files. It can become large depending on the selected model and persists between restarts. Remove it with:

```powershell
docker compose down -v
```

Using `-v` removes the model cache, so the model downloads again on the next real transcription. Temporary extracted and normalized media are kept on ephemeral container storage and are deleted after each request.

The frontend browser API URL is built into the Next.js image through `NEXT_PUBLIC_API_BASE_URL`. The default is `http://localhost:8000`; do not set it to `http://backend:8000` because that hostname is not available to the user’s browser. Changing any `NEXT_PUBLIC_` value requires rebuilding the frontend image.

## Environment Variables

Frontend build-time public variables:

- `NEXT_PUBLIC_API_BASE_URL`, default `http://localhost:8000`
- `NEXT_PUBLIC_MAX_CLIP_DURATION_SECONDS`, default `600`
- `NEXT_PUBLIC_TRANSCRIPTION_TIMEOUT_SECONDS`, default `900`

Backend runtime variables:

- `APP_NAME`, default `YouTube Clip Transcriber API`
- `APP_ENV`, default `development`
- `FRONTEND_ORIGIN`, legacy single-origin setting
- `FRONTEND_ORIGINS`, comma-separated allowed CORS origins
- `MAX_CLIP_DURATION_SECONDS`, default `600`
- `EXTRACTION_TIMEOUT_SECONDS`, default `180`
- `FFMPEG_TIMEOUT_SECONDS`, default `60`
- `YT_DLP_RETRIES`, default `2`
- `MAX_EXTRACTED_AUDIO_BYTES`, default `262144000`
- `MAX_NORMALIZED_AUDIO_BYTES`, default `262144000`
- `MAX_TEMPORARY_DIRECTORY_BYTES`, default `314572800`
- `MIN_TEMPORARY_FREE_BYTES`, default `536870912`
- `TEMPORARY_DIRECTORY_PREFIX`, default `youtube-clip-transcriber-`
- `TEMPORARY_PROCESSING_ROOT`, optional application-owned temp root
- `WHISPER_MODEL`, default `small`
- `WHISPER_DEVICE`, default `cpu`
- `WHISPER_COMPUTE_TYPE`, default `int8`
- `WHISPER_BEAM_SIZE`, default `5`
- `WHISPER_VAD_FILTER`, default `true`
- `WHISPER_MODEL_DOWNLOAD_ROOT`, optional model cache path

Optional live-test variables:

- `LIVE_YOUTUBE_URL`, required for live tests
- `LIVE_START_SECONDS`, default `30`
- `LIVE_END_SECONDS`, default `60`

## Tests

Frontend:

```powershell
cd frontend
npm run lint
npm run test:unit
npm run build
npx playwright install chromium
npm run test:e2e
```

Backend:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m app.cli.check_runtime
.\.venv\Scripts\python.exe -m pytest --cov=app --cov-report=term-missing
```

Verification scripts:

```powershell
.\scripts\verify.ps1
.\scripts\verify.ps1 -SkipDocker
.\scripts\acceptance.ps1
.\scripts\acceptance.ps1 -Live
```

```bash
./scripts/verify.sh
./scripts/verify.sh --skip-docker
./scripts/acceptance.sh
./scripts/acceptance.sh --live
```

Default tests do not contact YouTube, Hugging Face, or a real FastAPI server from browser tests. Live tests are opt-in and skip unless `LIVE_YOUTUBE_URL` is set.

## Runtime Readiness

Backend readiness checks are available through:

```powershell
python -m app.cli.check_runtime
python -m app.cli.check_runtime --assert-temp-clean
```

`GET /health` is a lightweight liveness endpoint. `GET /ready` checks Python, `yt_dlp`, `faster_whisper`, `ffmpeg`, `ffprobe`, Deno, backend configuration, writable temp storage, and free-space thresholds. Readiness checks do not load or download the Whisper model and do not contact YouTube or Hugging Face.

## Troubleshooting

- Deno works in one terminal but not another: restart the shell and confirm `deno --version` works in the backend shell or container.
- FFmpeg or FFprobe missing: install FFmpeg and ensure both `ffmpeg` and `ffprobe` are on `PATH`.
- Backend not running: start Uvicorn and check `http://localhost:8000/health`.
- CORS rejection: set `FRONTEND_ORIGINS` to include the exact browser origin, such as `http://localhost:3000`.
- Wrong frontend API base URL: set `NEXT_PUBLIC_API_BASE_URL=http://localhost:8000` and rebuild if using Docker.
- Docker frontend still uses an old API URL: rebuild the frontend image because `NEXT_PUBLIC_` values are build-time values.
- First model load is slow: the model downloads and initializes on the first real transcription, not during health checks.
- Model download failure: check network access and the model cache directory permissions.
- Model cache volume removal: `docker compose down -v` removes the named cache and forces a future re-download.
- Private, restricted, region-restricted, or unavailable video: choose accessible content; the app does not use cookies, login, proxying, or bypasses.
- Embedding disabled: the browser player cannot load that video; use a video that permits embedding.
- Live stream unsupported: use a regular uploaded video.
- No audio detected: choose a section with speech and audio.
- Service busy: the backend uses a per-process transcription limiter; retry after the current request finishes.
- Clip too large: select a shorter range or raise configured size limits on trusted local machines.
- Low temporary disk space: free disk space or adjust `TEMPORARY_PROCESSING_ROOT` to a writable location with enough capacity.
- Browser clipboard permission denied: grant clipboard permission or manually select and copy the transcript.
- Playwright browser missing: run `npx playwright install chromium` from `frontend`.
- Docker container unhealthy: inspect `docker compose logs backend` and run `docker compose exec backend python -m app.cli.check_runtime`.
- Python package incompatibility: run `python -m pip check` in the backend environment.

## Security And Limitations

- Shell command strings are not used; subprocesses use argument arrays with `shell=False` and timeouts.
- Cookies, login credentials, browser-cookie extraction, proxying, and restriction bypass are not supported.
- YouTube URLs are parsed and canonicalized by the application before subprocess use.
- Timestamps must be finite and are bounded by configured clip-duration limits.
- Extracted and normalized media size limits, temporary-directory accounting, free-space checks, symlink rejection, and WAV validation are enforced.
- Temporary media is deleted after success and failure paths through request-owned temporary directories.
- Model files may persist in the Docker model-cache volume or configured model cache directory.
- Browser cancellation may not immediately stop synchronous server work already running in the backend.
- The concurrency limiter is per backend process; the Docker image intentionally runs one Uvicorn worker by default.
- This is not a hardened public multi-user SaaS service.

A public deployment would still require authentication or abuse controls, deployment-level rate limiting, resource quotas, process isolation, monitoring, background jobs, and legal/platform-compliance review.
