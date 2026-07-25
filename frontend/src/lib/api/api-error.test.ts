import { describe, expect, it } from "vitest";
import { errorFromHttpResponse } from "./api-error";

describe("errorFromHttpResponse", () => {
  it("maps hardened backend errors safely", () => {
    const error = errorFromHttpResponse(429, {
      detail: { code: "SERVICE_BUSY", message: "busy", request_id: "req-1" },
    });

    expect(error.code).toBe("SERVICE_BUSY");
    expect(error.message).toContain("busy");
    expect(error.message).toContain("req-1");
    expect(error.message).not.toContain("{");
  });

  it("maps validation arrays", () => {
    const error = errorFromHttpResponse(422, { detail: [{ loc: ["body", "youtube_url"] }] });

    expect(error.kind).toBe("validation");
    expect(error.message).toContain("YouTube URL");
  });

  it("handles non-json errors", () => {
    const error = errorFromHttpResponse(500, null);

    expect(error.code).toBe("HTTP_500");
    expect(error.message).toContain("could not complete");
  });
});
