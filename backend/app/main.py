import logging
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.exceptions import (
    ApplicationError,
    AudioNormalizationFailedError,
    AudioNormalizationOutputMissingError,
    AudioNormalizationOutputPathError,
    AudioNormalizationTimeoutError,
    ExtractedAudioTooLargeError,
    ExtractionFailedError,
    ExtractionOutputMissingError,
    ExtractionOutputPathError,
    ExtractionTimeoutError,
    InsufficientTemporaryStorageError,
    InvalidMediaError,
    MissingRuntimeDependencyError,
    NormalizedAudioTooLargeError,
    ServiceBusyError,
    TemporaryStorageLimitExceededError,
    TranscriptionFailedError,
    TranscriptionModelUnavailableError,
)
from app.runtime_checks import is_ready, readiness_payload, run_runtime_checks
from app.schemas.extraction import (
    ClipMetadata,
    ExtractionRequest,
    ExtractionResponse,
    error_detail,
)
from app.schemas.transcription import (
    TranscriptionClipMetadata,
    TranscriptionRequest,
    TranscriptionResponse,
    TranscriptionSegmentResponse,
)
from app.services.audio_extractor import audio_extractor
from app.services.transcription_pipeline import transcription_pipeline

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

settings = get_settings()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_frontend_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "Accept"],
)


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")


def safe_error_detail(code: str, message: str, request_id: str | None = None) -> dict[str, str]:
    detail = error_detail(code, message)
    if request_id:
        detail["request_id"] = request_id
    return detail


ERROR_STATUS_BY_CODE = {
    "INVALID_TIME_RANGE": 422,
    "MISSING_RUNTIME_DEPENDENCY": 503,
    "SERVICE_BUSY": 429,
    "EXTRACTION_TIMEOUT": 504,
    "EXTRACTION_FAILED": 502,
    "AUDIO_NORMALIZATION_TIMEOUT": 504,
    "VIDEO_PRIVATE": 502,
    "VIDEO_RESTRICTED": 502,
    "VIDEO_REGION_RESTRICTED": 502,
    "VIDEO_UNAVAILABLE": 502,
    "LIVE_VIDEO_UNSUPPORTED": 502,
    "AUDIO_UNAVAILABLE": 502,
    "UNSUPPORTED_VIDEO": 502,
    "VIDEO_DOWNLOAD_FAILED": 502,
    "EXTRACTED_AUDIO_TOO_LARGE": 413,
    "NORMALIZED_AUDIO_TOO_LARGE": 413,
    "TEMP_STORAGE_LIMIT_EXCEEDED": 507,
    "INSUFFICIENT_TEMP_STORAGE": 507,
    "INVALID_NORMALIZED_AUDIO": 500,
    "TRANSCRIPTION_MODEL_UNAVAILABLE": 503,
}


SAFE_MESSAGES = {
    "EXTRACTION_OUTPUT_MISSING": "The requested audio section could not be extracted.",
    "EXTRACTION_OUTPUT_PATH_INVALID": "The requested audio section could not be extracted.",
    "AUDIO_NORMALIZATION_FAILED": "The extracted audio could not be prepared for transcription.",
    "AUDIO_NORMALIZATION_OUTPUT_MISSING": "The extracted audio could not be prepared for transcription.",
    "AUDIO_NORMALIZATION_OUTPUT_PATH_INVALID": "The extracted audio could not be prepared for transcription.",
    "TRANSCRIPTION_FAILED": "The audio could not be transcribed.",
}


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


@app.exception_handler(ApplicationError)
async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
    request_id = _request_id(request)
    code = exc.code
    status_code = ERROR_STATUS_BY_CODE.get(code, 500)
    message = SAFE_MESSAGES.get(code, exc.message)
    logger.warning(
        "application_error request_id=%s code=%s status=%s",
        request_id,
        code,
        status_code,
    )
    return JSONResponse(
        status_code=status_code,
        content={"detail": safe_error_detail(code, message), "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> JSONResponse:
    request_id = _request_id(request)
    detail = exc.detail
    if isinstance(detail, dict):
        code = str(detail.get("code", "HTTP_ERROR"))
        message = str(detail.get("message", "The request could not be completed."))
    else:
        code = "HTTP_ERROR"
        message = "The request could not be completed."
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": safe_error_detail(code, message), "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    request_id = _request_id(request)
    sanitized_errors = [
        {"loc": error.get("loc", ()), "msg": error.get("msg", "Invalid value."), "type": error.get("type", "value_error")}
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=422,
        content={"detail": sanitized_errors, "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    request_id = _request_id(request)
    logger.exception("unexpected_error request_id=%s type=%s", request_id, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": safe_error_detail("INTERNAL_ERROR", "An internal error occurred."), "request_id": request_id},
        headers={"X-Request-ID": request_id},
    )


@app.get("/")
def read_root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "status": "running",
    }


@app.get("/health")
def read_health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "backend",
    }


@app.get("/ready")
def read_ready(request: Request) -> JSONResponse:
    results = run_runtime_checks(settings)
    status_code = 200 if is_ready(results) else 503
    return JSONResponse(
        status_code=status_code,
        content=readiness_payload(results, _request_id(request)),
        headers={"X-Request-ID": _request_id(request)},
    )


@app.post("/api/extract", response_model=ExtractionResponse)
def extract_audio_section(request: ExtractionRequest) -> ExtractionResponse:
    try:
        request.validate_max_duration(settings.max_clip_duration_seconds)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=error_detail("INVALID_TIME_RANGE", str(exc)),
        ) from exc

    with audio_extractor.extract(
        youtube_url=request.youtube_url,
        start_seconds=request.start_seconds,
        end_seconds=request.end_seconds,
    ) as extracted_audio:
        if not extracted_audio.path.is_file():
            raise ExtractionOutputMissingError()

        clip = ClipMetadata(
            start_seconds=extracted_audio.start_seconds,
            end_seconds=extracted_audio.end_seconds,
            duration_seconds=extracted_audio.duration_seconds,
            filename=extracted_audio.filename,
            extension=extracted_audio.extension,
            size_bytes=extracted_audio.size_bytes,
        )

    return ExtractionResponse(
        status="ok",
        message="Audio section extracted successfully",
        clip=clip,
    )


@app.post("/api/transcribe", response_model=TranscriptionResponse)
def transcribe_audio_section(request: TranscriptionRequest) -> TranscriptionResponse:
    try:
        request.validate_max_duration(settings.max_clip_duration_seconds)
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=error_detail("INVALID_TIME_RANGE", str(exc)),
        ) from exc

    result = transcription_pipeline.transcribe(
        youtube_url=request.youtube_url,
        start_seconds=request.start_seconds,
        end_seconds=request.end_seconds,
    )

    segments = None
    if request.include_segments:
        segments = [
            TranscriptionSegmentResponse(
                id=segment.id,
                text=segment.text,
                start_seconds=segment.start_seconds,
                end_seconds=segment.end_seconds,
                source_start_seconds=segment.source_start_seconds,
                source_end_seconds=segment.source_end_seconds,
            )
            for segment in result.segments
        ]

    return TranscriptionResponse(
        status=result.status,
        text=result.text,
        language=result.language,
        language_probability=result.language_probability,
        model=result.model,
        clip=TranscriptionClipMetadata(
            start_seconds=result.clip.start_seconds,
            end_seconds=result.clip.end_seconds,
            duration_seconds=result.clip.duration_seconds,
        ),
        segments=segments,
    )
