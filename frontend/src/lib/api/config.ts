const DEFAULT_API_BASE_URL = "http://localhost:8000";
const DEFAULT_TRANSCRIPTION_TIMEOUT_SECONDS = 900;

export function getApiBaseUrl(): string {
  const configuredValue = process.env.NEXT_PUBLIC_API_BASE_URL;
  const value = (configuredValue && configuredValue.trim() ? configuredValue : DEFAULT_API_BASE_URL)
    .trim()
    .replace(/\/+$/, "");

  let parsedUrl: URL;
  try {
    parsedUrl = new URL(value);
  } catch {
    throw new Error("NEXT_PUBLIC_API_BASE_URL must be a valid HTTP or HTTPS URL.");
  }

  if (parsedUrl.protocol !== "http:" && parsedUrl.protocol !== "https:") {
    throw new Error("NEXT_PUBLIC_API_BASE_URL must use HTTP or HTTPS.");
  }

  return value;
}

export function getTranscriptionTimeoutMilliseconds(): number {
  const configuredValue = Number(process.env.NEXT_PUBLIC_TRANSCRIPTION_TIMEOUT_SECONDS);
  const seconds = Number.isFinite(configuredValue) && configuredValue > 0
    ? configuredValue
    : DEFAULT_TRANSCRIPTION_TIMEOUT_SECONDS;

  return seconds * 1000;
}
