import { afterEach, describe, expect, it } from "vitest";
import { getApiBaseUrl, getTranscriptionTimeoutMilliseconds } from "./config";

const originalEnv = { ...process.env };

afterEach(() => {
  process.env = { ...originalEnv };
});

describe("api config", () => {
  it("normalizes API base URLs", () => {
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://localhost:8000///";
    expect(getApiBaseUrl()).toBe("http://localhost:8000");
  });

  it("rejects invalid API base URLs", () => {
    process.env.NEXT_PUBLIC_API_BASE_URL = "file:///tmp/api";
    expect(() => getApiBaseUrl()).toThrow(/HTTP or HTTPS/);
  });

  it("falls back for invalid timeout values", () => {
    process.env.NEXT_PUBLIC_TRANSCRIPTION_TIMEOUT_SECONDS = "not-a-number";
    expect(getTranscriptionTimeoutMilliseconds()).toBe(900000);
  });
});
