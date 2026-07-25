import { getApiBaseUrl } from "./config";
import {
  configurationError,
  errorFromHttpResponse,
  invalidResponseError,
  networkError,
  TranscriptionApiError,
} from "./api-error";
import type {
  BackendErrorResponse,
  TranscriptionClip,
  TranscriptionRequest,
  TranscriptionResponse,
  TranscriptionSegment,
} from "@/types/transcription-api";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNumber(value: unknown): value is number {
  return typeof value === "number" && Number.isFinite(value);
}

function isStringOrNull(value: unknown): value is string | null {
  return typeof value === "string" || value === null;
}

function isNumberOrNull(value: unknown): value is number | null {
  return isNumber(value) || value === null;
}

function parseClip(value: unknown): TranscriptionClip | null {
  if (!isRecord(value)) {
    return null;
  }

  if (!isNumber(value.start_seconds) || !isNumber(value.end_seconds) || !isNumber(value.duration_seconds)) {
    return null;
  }

  return {
    start_seconds: value.start_seconds,
    end_seconds: value.end_seconds,
    duration_seconds: value.duration_seconds,
  };
}

function parseSegment(value: unknown): TranscriptionSegment | null {
  if (!isRecord(value)) {
    return null;
  }

  if (
    !isNumber(value.id) ||
    !Number.isInteger(value.id) ||
    typeof value.text !== "string" ||
    !isNumber(value.start_seconds) ||
    !isNumber(value.end_seconds) ||
    !isNumber(value.source_start_seconds) ||
    !isNumber(value.source_end_seconds)
  ) {
    return null;
  }

  return {
    id: value.id,
    text: value.text,
    start_seconds: value.start_seconds,
    end_seconds: value.end_seconds,
    source_start_seconds: value.source_start_seconds,
    source_end_seconds: value.source_end_seconds,
  };
}

export function parseTranscriptionResponse(value: unknown): TranscriptionResponse | null {
  if (!isRecord(value)) {
    return null;
  }

  const clip = parseClip(value.clip);
  if (
    value.status !== "ok" ||
    typeof value.text !== "string" ||
    !isStringOrNull(value.language) ||
    !isNumberOrNull(value.language_probability) ||
    typeof value.model !== "string" ||
    clip === null
  ) {
    return null;
  }

  let segments: TranscriptionSegment[] | null;
  if (value.segments === null) {
    segments = null;
  } else if (Array.isArray(value.segments)) {
    segments = [];
    for (const segmentValue of value.segments) {
      const segment = parseSegment(segmentValue);
      if (segment === null) {
        return null;
      }
      segments.push(segment);
    }
  } else {
    return null;
  }

  return {
    status: "ok",
    text: value.text,
    language: value.language,
    language_probability: value.language_probability,
    model: value.model,
    clip,
    segments,
  };
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text.trim()) {
    return null;
  }

  try {
    return JSON.parse(text) as unknown;
  } catch {
    throw invalidResponseError("The transcription service returned an unreadable response.");
  }
}

export async function transcribeSelection(
  request: TranscriptionRequest,
  options: { signal: AbortSignal },
): Promise<TranscriptionResponse> {
  let endpoint: string;
  try {
    endpoint = `${getApiBaseUrl()}/api/transcribe`;
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : "The frontend API URL is invalid.";
    throw configurationError(message);
  }

  let response: Response;
  try {
    response = await fetch(endpoint, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(request),
      signal: options.signal,
      cache: "no-store",
    });
  } catch (error: unknown) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw error;
    }

    throw networkError();
  }

  const body = await readJson(response);
  if (!response.ok) {
    throw errorFromHttpResponse(response.status, isRecord(body) ? (body as BackendErrorResponse) : null);
  }

  const parsed = parseTranscriptionResponse(body);
  if (parsed === null) {
    throw invalidResponseError();
  }

  return parsed;
}

export function isTranscriptionApiError(error: unknown): error is TranscriptionApiError {
  return error instanceof TranscriptionApiError;
}
