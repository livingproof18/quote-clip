import { expect, test, type Page } from "@playwright/test";

const youtubeUrl = "https://www.youtube.com/watch?v=dQw4w9WgXcQ";

async function stubYouTube(page: Page) {
  await page.route("https://www.youtube.com/iframe_api", async (route) => {
    await route.fulfill({
      contentType: "application/javascript",
      body: `
        (() => {
          let currentTime = 0;
          const players = [];
          window.__PLAYWRIGHT_YOUTUBE_STUB__ = {
            setCurrentTime(value) { currentTime = value; },
            players,
          };
          window.YT = {
            Player: function Player(element, options) {
              const player = {
                getCurrentTime: () => currentTime,
                getDuration: () => 600,
                destroy: () => {},
              };
              players.push(player);
              setTimeout(() => options.events.onReady({ target: player }), 0);
              return player;
            },
          };
          window.onYouTubeIframeAPIReady && window.onYouTubeIframeAPIReady();
        })();
      `,
    });
  });
}

async function loadVideo(page: Page) {
  await stubYouTube(page);
  await page.goto("/");
  await page.getByLabel("YouTube URL").fill(youtubeUrl);
  await page.getByRole("button", { name: "Load video" }).click();
  await expect(page.getByRole("button", { name: "Set start to current time" })).toBeEnabled();
}

test("primary deterministic acceptance flow", async ({ page }) => {
  let requestBody: unknown;
  await page.route("http://localhost:8000/api/transcribe", async (route) => {
    requestBody = route.request().postDataJSON();
    await route.fulfill({
      contentType: "application/json",
      headers: { "X-Request-ID": "req-e2e" },
      body: JSON.stringify({
        status: "ok",
        text: "deterministic transcript",
        language: "en",
        language_probability: 0.99,
        model: "small",
        clip: { start_seconds: 30, end_seconds: 75, duration_seconds: 45 },
        segments: [{ id: 0, text: "deterministic transcript", start_seconds: 0, end_seconds: 2, source_start_seconds: 30, source_end_seconds: 32 }],
      }),
    });
  });

  await loadVideo(page);
  await page.getByLabel("Start timestamp").fill("00:30");
  await page.getByLabel("End timestamp").fill("01:15");
  await page.getByRole("button", { name: "Transcribe selection" }).click();

  await expect(page.getByLabel("Editable transcript")).toHaveValue("deterministic transcript");
  expect(requestBody).toEqual({ youtube_url: youtubeUrl, start_seconds: 30, end_seconds: 75, include_segments: true });
  await expect(page.getByText(/Language: en/)).toBeVisible();

  await page.getByLabel("Editable transcript").fill("edited transcript");
  await page.getByRole("button", { name: "Copy transcript" }).click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe("edited transcript");
  await expect(page.getByLabel("Editable transcript")).toBeEditable();
});

test("timestamp capture uses fake player current time", async ({ page }) => {
  await loadVideo(page);
  await page.evaluate(() => window.__PLAYWRIGHT_YOUTUBE_STUB__.setCurrentTime(30));
  await page.getByRole("button", { name: "Set start to current time" }).click();
  await page.evaluate(() => window.__PLAYWRIGHT_YOUTUBE_STUB__.setCurrentTime(75));
  await page.getByRole("button", { name: "Set end to current time" }).click();

  await expect(page.getByLabel("Start timestamp")).toHaveValue("00:30.0");
  await expect(page.getByLabel("End timestamp")).toHaveValue("01:15.0");
  await expect(page.getByText("Selected duration: 45.0 seconds")).toBeVisible();
});

test("loading state disables controls and can be cancelled", async ({ page }) => {
  await page.route("http://localhost:8000/api/transcribe", () => undefined);
  await loadVideo(page);
  await page.getByLabel("Start timestamp").fill("00:30");
  await page.getByLabel("End timestamp").fill("01:15");
  await page.getByRole("button", { name: "Transcribe selection" }).click();

  await expect(page.getByLabel("YouTube URL")).toBeDisabled();
  await expect(page.getByLabel("Start timestamp")).toBeDisabled();
  await expect(page.getByLabel("Editable transcript")).toHaveAttribute("readonly", "");
  await expect(page.getByRole("button", { name: "Cancel transcription" })).toBeVisible();

  await page.getByRole("button", { name: "Cancel transcription" }).click();
  await expect(page.getByText("Transcription request cancelled.")).toBeVisible();
  await expect(page.getByLabel("YouTube URL")).toBeEnabled();
});

test("backend error mapping is safe", async ({ page }) => {
  await page.route("http://localhost:8000/api/transcribe", async (route) => {
    await route.fulfill({
      status: 429,
      contentType: "application/json",
      body: JSON.stringify({ detail: { code: "SERVICE_BUSY", message: "busy", request_id: "req-busy" } }),
    });
  });
  await loadVideo(page);
  await page.getByLabel("Start timestamp").fill("00:30");
  await page.getByLabel("End timestamp").fill("01:15");
  await page.getByRole("button", { name: "Transcribe selection" }).click();

  await expect(page.getByText(/currently busy/)).toBeVisible();
  await expect(page.getByText(/req-busy/)).toBeVisible();
  await expect(page.getByText(/traceback|stack/i)).toHaveCount(0);
});

test("empty speech success state", async ({ page }) => {
  await page.route("http://localhost:8000/api/transcribe", async (route) => {
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({ status: "ok", text: "", language: null, language_probability: null, model: "small", clip: { start_seconds: 30, end_seconds: 75, duration_seconds: 45 }, segments: [] }) });
  });
  await loadVideo(page);
  await page.getByLabel("Start timestamp").fill("00:30");
  await page.getByLabel("End timestamp").fill("01:15");
  await page.getByRole("button", { name: "Transcribe selection" }).click();
  await expect(page.getByText("No speech was detected in the selected section.")).toBeVisible();
});

test("URL mismatch prevents backend request", async ({ page }) => {
  let called = false;
  await page.route("http://localhost:8000/api/transcribe", async (route) => {
    called = true;
    await route.abort();
  });
  await loadVideo(page);
  await page.getByLabel("YouTube URL").fill("https://www.youtube.com/watch?v=aaaaaaaaaaa");
  await page.getByLabel("Start timestamp").fill("00:30");
  await page.getByLabel("End timestamp").fill("01:15");
  await page.getByRole("button", { name: "Transcribe selection" }).click();
  await expect(page.getByText("The URL has changed. Load the new video before transcribing.")).toBeVisible();
  expect(called).toBe(false);
});

test("mobile layout smoke", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await loadVideo(page);
  await expect(page.getByRole("button", { name: "Load video" })).toBeVisible();
  await expect(page.getByLabel("Editable transcript")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth > document.documentElement.clientWidth);
  expect(overflow).toBe(false);
});
