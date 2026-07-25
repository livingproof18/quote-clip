const ALLOWED_YOUTUBE_HOSTS = new Set([
  "youtube.com",
  "www.youtube.com",
  "m.youtube.com",
  "music.youtube.com",
  "youtu.be",
  "www.youtu.be",
]);

const VIDEO_ID_PATTERN = /^[A-Za-z0-9_-]{6,128}$/;

function isValidVideoId(videoId: string | null): videoId is string {
  return videoId !== null && VIDEO_ID_PATTERN.test(videoId);
}

function firstPathSegment(pathname: string): string | null {
  const segment = pathname.split("/").filter(Boolean)[0] ?? null;
  return isValidVideoId(segment) ? segment : null;
}

export function parseYouTubeVideoId(rawUrl: string): string | null {
  const value = rawUrl.trim();
  if (!value) {
    return null;
  }

  let parsedUrl: URL;
  try {
    parsedUrl = new URL(value);
  } catch {
    return null;
  }

  if (parsedUrl.protocol !== "http:" && parsedUrl.protocol !== "https:") {
    return null;
  }

  if (parsedUrl.username || parsedUrl.password) {
    return null;
  }

  const hostname = parsedUrl.hostname.toLowerCase().replace(/\.$/, "");
  if (!ALLOWED_YOUTUBE_HOSTS.has(hostname)) {
    return null;
  }

  if (hostname === "youtu.be" || hostname === "www.youtu.be") {
    return firstPathSegment(parsedUrl.pathname);
  }

  const watchVideoId = parsedUrl.searchParams.get("v");
  if (isValidVideoId(watchVideoId)) {
    return watchVideoId;
  }

  const pathParts = parsedUrl.pathname.split("/").filter(Boolean);
  const route = pathParts[0];
  const routeVideoId = pathParts[1] ?? null;
  if ((route === "shorts" || route === "embed") && isValidVideoId(routeVideoId)) {
    return routeVideoId;
  }

  return null;
}
