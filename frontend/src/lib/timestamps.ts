const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;

function parseSecondsPart(value: string): number | null {
  if (!/^\d+(?:\.\d+)?$/.test(value)) {
    return null;
  }

  const seconds = Number(value);
  if (!Number.isFinite(seconds) || seconds < 0 || seconds >= SECONDS_PER_MINUTE) {
    return null;
  }

  return seconds;
}

function parseIntegerPart(value: string, maximum?: number): number | null {
  if (!/^\d+$/.test(value)) {
    return null;
  }

  const parsed = Number(value);
  if (!Number.isSafeInteger(parsed) || parsed < 0) {
    return null;
  }

  if (maximum !== undefined && parsed > maximum) {
    return null;
  }

  return parsed;
}

export function parseTimestamp(value: string): number | null {
  const trimmed = value.trim();
  if (!trimmed) {
    return null;
  }

  if (!trimmed.includes(":")) {
    if (!/^\d+(?:\.\d+)?$/.test(trimmed)) {
      return null;
    }

    const seconds = Number(trimmed);
    return Number.isFinite(seconds) && seconds >= 0 ? seconds : null;
  }

  const parts = trimmed.split(":");
  if (parts.length !== 2 && parts.length !== 3) {
    return null;
  }

  const seconds = parseSecondsPart(parts[parts.length - 1] ?? "");
  if (seconds === null) {
    return null;
  }

  if (parts.length === 2) {
    const minutes = parseIntegerPart(parts[0] ?? "");
    if (minutes === null) {
      return null;
    }

    return minutes * SECONDS_PER_MINUTE + seconds;
  }

  const hours = parseIntegerPart(parts[0] ?? "");
  const minutes = parseIntegerPart(parts[1] ?? "", 59);
  if (hours === null || minutes === null) {
    return null;
  }

  return hours * SECONDS_PER_HOUR + minutes * SECONDS_PER_MINUTE + seconds;
}

export function formatTimestamp(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) {
    return "00:00.0";
  }

  const roundedSeconds = Math.round(seconds * 10) / 10;
  const hours = Math.floor(roundedSeconds / SECONDS_PER_HOUR);
  const minutes = Math.floor((roundedSeconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  const remainingSeconds = roundedSeconds - hours * SECONDS_PER_HOUR - minutes * SECONDS_PER_MINUTE;
  const secondsText = remainingSeconds.toFixed(1).padStart(4, "0");

  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, "0")}:${secondsText}`;
  }

  return `${String(minutes).padStart(2, "0")}:${secondsText}`;
}

export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) {
    return "0.0 seconds";
  }

  if (seconds < SECONDS_PER_MINUTE) {
    return `${seconds.toFixed(1)} seconds`;
  }

  return `${seconds.toFixed(1)} seconds (${formatTimestamp(seconds).replace(/^00:/, "")})`;
}

export function getConfiguredMaxClipDurationSeconds(): number {
  const configuredValue = Number(process.env.NEXT_PUBLIC_MAX_CLIP_DURATION_SECONDS);
  return Number.isFinite(configuredValue) && configuredValue > 0 ? configuredValue : 600;
}
