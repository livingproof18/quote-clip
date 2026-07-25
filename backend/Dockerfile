FROM denoland/deno:bin-2.1.4 AS deno

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app
ENV WHISPER_MODEL_DOWNLOAD_ROOT=/var/cache/youtube-clip-transcriber/models
ENV TEMPORARY_PROCESSING_ROOT=/tmp/youtube-clip-transcriber
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg ca-certificates libgomp1 curl \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system app \
    && useradd --system --gid app --shell /usr/sbin/nologin app \
    && mkdir -p /var/cache/youtube-clip-transcriber/models /tmp/youtube-clip-transcriber \
    && chown -R app:app /var/cache/youtube-clip-transcriber /tmp/youtube-clip-transcriber /app
COPY --from=deno /deno /usr/local/bin/deno
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt \
    && python -m pip check \
    && python --version \
    && python -m yt_dlp --version \
    && ffmpeg -version \
    && ffprobe -version \
    && deno --version \
    && python -c "import faster_whisper"
COPY --chown=app:app app ./app
USER app
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=5).read()"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
