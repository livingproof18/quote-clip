import type { BackendErrorResponse } from "@/types/transcription-api";

export type ApiErrorKind =
  | "validation"
  | "network"
  | "timeout"
  | "cancelled"
  | "server"
  | "invalid-response"
  | "configuration";

export class TranscriptionApiError extends Error {
  readonly code: string;
  readonly kind: ApiErrorKind;
  readonly status?: number;
  readonly requestId?: string;

  constructor(input: { code: string; message: string; kind: ApiErrorKind; status?: number; requestId?: string }) {
    super(input.message);
    this.name = "TranscriptionApiError";
    this.code = input.code;
    this.kind = input.kind;
    this.status = input.status;
    this.requestId = input.requestId;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function getBackendCode(body: BackendErrorResponse): string | null {
  if (!isRecord(body.detail)) {
    return null;
  }

  return typeof body.detail.code === "string" ? body.detail.code : null;
}

function getBackendMessage(body: BackendErrorResponse): string | null {
  if (!isRecord(body.detail)) {
    return null;
  }

  return typeof body.detail.message === "string" ? body.detail.message : null;
}

function getRequestId(body: BackendErrorResponse): string | undefined {
  if (typeof body.request_id === "string") {
    return body.request_id;
  }
  if (isRecord(body.detail) && typeof body.detail.request_id === "string") {
    return body.detail.request_id;
  }
  return undefined;
}

function withReference(message: string, requestId?: string): string {
  return requestId ? `${message} Request reference: ${requestId}.` : message;
}

function getValidationField(body: BackendErrorResponse): string | null {
  if (!Array.isArray(body.detail)) {
    return null;
  }

  for (const item of body.detail) {
    if (!isRecord(item) || !Array.isArray(item.loc)) {
      continue;
    }

    const field = item.loc.findLast((part) => typeof part === "string");
    if (typeof field === "string") {
      return field;
    }
  }

  return null;
}

function validationMessage(body: BackendErrorResponse): string {
  const backendCode = getBackendCode(body);
  if (backendCode === "INVALID_TIME_RANGE") {
    return "The selected timestamp range is invalid.";
  }

  const field = getValidationField(body);
  if (field === "youtube_url") {
    return "The backend rejected the YouTube URL.";
  }
  if (field === "start_seconds") {
    return "The backend rejected the selected start time.";
  }
  if (field === "end_seconds") {
    return "The backend rejected the selected end time.";
  }
  if (field === "include_segments") {
    return "The transcription request was invalid. Check the URL and timestamps.";
  }

  return "The transcription request was invalid. Check the URL and timestamps.";
}

function dependencyMessage(body: BackendErrorResponse): string {
  const code = getBackendCode(body);
  const message = getBackendMessage(body);

  if (code === "TRANSCRIPTION_MODEL_UNAVAILABLE") {
    return "The speech-recognition model could not be loaded. Check the backend logs and model configuration.";
  }

  if (code === "MISSING_RUNTIME_DEPENDENCY" && message) {
    return message;
  }

  return "The transcription service is missing a required runtime dependency.";
}

function backendCodeMessage(code: string, body: BackendErrorResponse): string | null {
  const dependency = dependencyMessage(body);
  const messages: Record<string, string> = {
    VIDEO_PRIVATE: "This video is private and cannot be processed without login, which this app does not support.",
    VIDEO_RESTRICTED: "This video is restricted and cannot be processed by this app.",
    VIDEO_REGION_RESTRICTED: "This video is not available in the backend's region.",
    VIDEO_UNAVAILABLE: "This video is unavailable.",
    LIVE_VIDEO_UNSUPPORTED: "Live videos are not supported. Use a regular uploaded video.",
    AUDIO_UNAVAILABLE: "No downloadable audio was available for this video.",
    UNSUPPORTED_VIDEO: "This YouTube URL is unsupported.",
    VIDEO_DOWNLOAD_FAILED: "The selected audio could not be downloaded. Try again or choose a different clip.",
    EXTRACTED_AUDIO_TOO_LARGE: "The extracted audio is larger than the configured limit. Select a shorter clip.",
    NORMALIZED_AUDIO_TOO_LARGE: "The normalized audio is larger than the configured limit. Select a shorter clip.",
    TEMP_STORAGE_LIMIT_EXCEEDED: "Temporary processing storage exceeded the configured limit. Select a shorter clip.",
    INSUFFICIENT_TEMP_STORAGE: "The backend does not have enough temporary disk space to process this clip.",
    SERVICE_BUSY: "The transcription service is currently busy. Try again shortly.",
    INVALID_NORMALIZED_AUDIO: "The extracted audio could not be validated for transcription.",
    INTERNAL_ERROR: "The transcription service hit an internal error.",
    TRANSCRIPTION_MODEL_UNAVAILABLE: dependency,
  };
  return messages[code] ?? null;
}

export function errorFromHttpResponse(status: number, body: BackendErrorResponse | null): TranscriptionApiError {
  const safeBody = body ?? {};
  const code = getBackendCode(safeBody) ?? `HTTP_${status}`;
  const requestId = getRequestId(safeBody);
  const specificMessage = backendCodeMessage(code, safeBody);

  if (specificMessage !== null) {
    return new TranscriptionApiError({
      code,
      kind: status === 422 ? "validation" : "server",
      status,
      requestId,
      message: withReference(specificMessage, requestId),
    });
  }

  if (status === 422) {
    return new TranscriptionApiError({
      code,
      kind: "validation",
      status,
      requestId,
      message: validationMessage(safeBody),
    });
  }

  if (status === 502) {
    return new TranscriptionApiError({
      code,
      kind: "server",
      status,
      requestId,
      message:
        withReference("The selected audio could not be extracted from YouTube. The video may be unavailable, private, restricted, or unsupported.", requestId),
    });
  }

  if (status === 503) {
    return new TranscriptionApiError({
      code,
      kind: "server",
      status,
      requestId,
      message: withReference(dependencyMessage(safeBody), requestId),
    });
  }

  if (status === 504) {
    return new TranscriptionApiError({
      code,
      kind: "server",
      status,
      requestId,
      message: withReference("The backend took too long while preparing or extracting the selected audio.", requestId),
    });
  }

  return new TranscriptionApiError({
    code,
    kind: "server",
    status,
    requestId,
    message: withReference("The transcription service could not complete the request.", requestId),
  });
}

export function configurationError(message: string): TranscriptionApiError {
  return new TranscriptionApiError({
    code: "CONFIGURATION_ERROR",
    kind: "configuration",
    message,
  });
}

export function invalidResponseError(message = "The transcription service returned an unexpected response."): TranscriptionApiError {
  return new TranscriptionApiError({
    code: "INVALID_RESPONSE",
    kind: "invalid-response",
    message,
  });
}

export function networkError(): TranscriptionApiError {
  return new TranscriptionApiError({
    code: "NETWORK_ERROR",
    kind: "network",
    message: "Could not reach the transcription backend. Confirm that FastAPI is running and the frontend API URL is correct.",
  });
}

export function cancelledError(): TranscriptionApiError {
  return new TranscriptionApiError({
    code: "REQUEST_CANCELLED",
    kind: "cancelled",
    message: "Transcription request cancelled.",
  });
}

export function timeoutError(): TranscriptionApiError {
  return new TranscriptionApiError({
    code: "REQUEST_TIMEOUT",
    kind: "timeout",
    message: "Transcription took too long. Try a shorter clip, a smaller model, or try again after the model has finished downloading.",
  });
}
