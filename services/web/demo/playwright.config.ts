import { defineConfig, devices } from "@playwright/test";

const address = "http://127.0.0.1:4173/";

/** Opens the built website like its visitors do: npm run demo && npm run demo:e2e
 * Two of the three browsers must be downloaded: npx playwright install firefox webkit */
export default defineConfig({
  testMatch: "website.spec.ts",
  timeout: 90_000,
  expect: { timeout: 30_000 },
  use: { baseURL: address, screenshot: "only-on-failure" },
  webServer: { command: "npx vite preview --config demo/vite.config.ts --host 127.0.0.1", cwd: "..", url: address },
  projects: [
    {
      name: "Chrome",
      use: process.env.CHROME
        ? { launchOptions: { executablePath: process.env.CHROME } }
        : { channel: "chrome" },
    },
    { name: "Firefox", use: devices["Desktop Firefox"] },
    // The engine of Safari, on the small screen where most people open a link.
    { name: "iPhone", use: devices["iPhone 15"] },
  ],
});
