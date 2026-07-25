import { describe, expect, it } from "vitest";
import { formatDuration, formatTimestamp, parseTimestamp } from "./timestamps";

describe("timestamps", () => {
  it.each([
    ["30", 30],
    ["00:30", 30],
    ["01:15", 75],
    ["1:02:03.5", 3723.5],
  ])("parses %s", (input, seconds) => {
    expect(parseTimestamp(input)).toBe(seconds);
  });

  it.each(["", "-1", "abc", "1:60", "1:2:60", "1::2", "Infinity"])("rejects %s", (input) => {
    expect(parseTimestamp(input)).toBeNull();
  });

  it("formats timestamps and durations", () => {
    expect(formatTimestamp(75)).toBe("01:15.0");
    expect(formatTimestamp(3723.54)).toBe("1:02:03.5");
    expect(formatTimestamp(-1)).toBe("00:00.0");
    expect(formatDuration(75)).toContain("01:15.0");
  });
});
