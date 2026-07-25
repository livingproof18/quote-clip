import { describe, expect, it } from "vitest";
import { parseYouTubeVideoId } from "./youtube-url";

describe("parseYouTubeVideoId", () => {
  it.each([
    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtube.com/watch?v=dQw4w9WgXcQ&list=abc",
    "https://m.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://music.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://youtu.be/dQw4w9WgXcQ?t=30",
    "https://www.youtube.com/shorts/dQw4w9WgXcQ",
    "https://www.youtube.com/embed/dQw4w9WgXcQ",
  ])("accepts %s", (url) => {
    expect(parseYouTubeVideoId(url)).toBe("dQw4w9WgXcQ");
  });

  it.each([
    "",
    "https://youtube.com.example.com/watch?v=dQw4w9WgXcQ",
    "https://user:pass@www.youtube.com/watch?v=dQw4w9WgXcQ",
    "ftp://www.youtube.com/watch?v=dQw4w9WgXcQ",
    "https://www.youtube.com/channel/UC123456",
    "https://www.youtube.com/playlist?list=PL123456",
    "https://www.example.com/watch?v=dQw4w9WgXcQ",
  ])("rejects %s", (url) => {
    expect(parseYouTubeVideoId(url)).toBeNull();
  });
});
