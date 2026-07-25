import { describe, expect, it } from "vitest";
import { parseTranscriptionResponse } from "./transcription-client";

describe("parseTranscriptionResponse", () => {
  const valid = {
    status: "ok",
    text: "hello",
    language: null,
    language_probability: null,
    model: "small",
    clip: { start_seconds: 30, end_seconds: 75, duration_seconds: 45 },
    segments: null,
  };

  it("parses nullable language and segment fields", () => {
    expect(parseTranscriptionResponse(valid)).toEqual(valid);
  });

  it("parses segment lists", () => {
    const parsed = parseTranscriptionResponse({
      ...valid,
      segments: [{ id: 0, text: "hello", start_seconds: 0, end_seconds: 1, source_start_seconds: 30, source_end_seconds: 31 }],
    });

    expect(parsed?.segments?.[0].source_start_seconds).toBe(30);
  });

  it.each([
    null,
    { ...valid, status: "error" },
    { ...valid, text: null },
    { ...valid, clip: { start_seconds: "30" } },
    { ...valid, segments: [{ id: 0 }] },
  ])("rejects invalid successful responses", (value) => {
    expect(parseTranscriptionResponse(value)).toBeNull();
  });
});
