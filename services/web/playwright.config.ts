import { defineConfig } from "@playwright/test";

/** Needs the whole system: docker compose up --build --wait */
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  expect: { timeout: 30_000 },
  use: {
    baseURL: "http://127.0.0.1:3000",
    // The Chrome that is already on the machine, so nothing has to be downloaded.
    ...(process.env.CHROME
      ? { launchOptions: { executablePath: process.env.CHROME } }
      : { channel: "chrome" }),
    screenshot: "only-on-failure",
  },
});
