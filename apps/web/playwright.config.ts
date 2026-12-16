import { defineConfig, devices } from "@playwright/test";

// Chromium runs everywhere. Firefox and WebKit run when installed (npx playwright install) and PW_ALL_BROWSERS=1.
const exe = process.env.CHROME_PATH ? { launchOptions: { executablePath: process.env.CHROME_PATH } } : {};
const projects = [
  { name: "chromium-desktop", use: { ...devices["Desktop Chrome"], viewport: { width: 1440, height: 900 }, ...exe } },
  { name: "chromium-tablet", use: { ...devices["Desktop Chrome"], viewport: { width: 768, height: 1024 }, hasTouch: true, ...exe } },
  { name: "chromium-mobile", use: { ...devices["Pixel 7"], ...exe } },
];
if (process.env.PW_ALL_BROWSERS === "1") {
  projects.push({ name: "firefox-desktop", use: { ...devices["Desktop Firefox"] } } as any);
  projects.push({ name: "webkit-desktop", use: { ...devices["Desktop Safari"] } } as any);
  projects.push({ name: "webkit-mobile", use: { ...devices["iPhone 14"] } } as any);
}
export default defineConfig({
  expect: { timeout: 20000 },
  testDir: "../../tests/e2e",
  outputDir: "./test-results",
  timeout: 90_000,
  fullyParallel: false,
  workers: 1,
  reporter: [["list"], ["json", { outputFile: "./test-results/results.json" }]],
  use: { baseURL: process.env.BASE_URL || "http://localhost:3000", screenshot: "only-on-failure", trace: "retain-on-failure" },
  projects,
});
