import { expect, test } from "@playwright/test";

test("optional browser live acceptance", async ({ page }) => {
  const liveUrl = process.env.LIVE_YOUTUBE_URL;
  test.skip(!liveUrl, "LIVE_YOUTUBE_URL is not set.");

  await page.goto("/");
  await page.getByLabel("YouTube URL").fill(liveUrl);
  await page.getByRole("button", { name: "Load video" }).click();
  await page.getByLabel("Start timestamp").fill(String(process.env.LIVE_START_SECONDS ?? "30"));
  await page.getByLabel("End timestamp").fill(String(process.env.LIVE_END_SECONDS ?? "60"));
  await page.getByRole("button", { name: "Transcribe selection" }).click();
  await expect(page.getByText(/Transcript ready|No speech was detected/)).toBeVisible({ timeout: 900_000 });
  await page.getByLabel("Editable transcript").fill("live edited transcript");
  await page.getByRole("button", { name: "Copy transcript" }).click();
  await expect.poll(() => page.evaluate(() => navigator.clipboard.readText())).toBe("live edited transcript");
});
