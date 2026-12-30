import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: "line",
  outputDir: "./node_modules/.cache/playwright-results",
  use: {
    baseURL: process.env.REVIEWBOUND_WEB_URL ?? "http://127.0.0.1:4173",
    browserName: "chromium",
    channel: process.env.REVIEWBOUND_BROWSER_CHANNEL ?? "msedge",
    headless: true,
    screenshot: "off",
    trace: "off",
    video: "off",
  },
});
