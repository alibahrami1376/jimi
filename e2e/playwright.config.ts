import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
import { resolve } from "node:path";

// Runs the whole of Jimi on ports of its own, with the test model and the test database.
const root = resolve(import.meta.dirname, "..");
if (existsSync(`${root}/.env`)) process.loadEnvFile(`${root}/.env`);

const database = process.env.TEST_DATABASE_URL ?? "";
if (!database.endsWith("_test")) {
  throw new Error("Set TEST_DATABASE_URL to a database whose name ends in _test.");
}

const webPort = "5184";
export const baseURL = `http://127.0.0.1:${webPort}`;

export default defineConfig({
  testDir: import.meta.dirname,
  outputDir: `${root}/node_modules/.cache/playwright`,
  forbidOnly: Boolean(process.env.CI),
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: "list",
  // A browser that is already there: Edge comes with Windows, and Chrome with GitHub's runners.
  use: { baseURL, channel: process.platform === "win32" ? "msedge" : "chrome", locale: "en-US" },
  webServer: {
    command: "uv run jimi migrate && node scripts/dev.mjs",
    cwd: root,
    url: `${baseURL}/api/health`,
    timeout: 90_000,
    env: {
      DATABASE_URL: database,
      JIMI_API_PORT: "8011",
      JIMI_WEB_PORT: webPort,
      JIMI_TEST_MODEL: "true",
      // A space, because an empty value would let the one in .env through.
      JIMI_MODEL_PROVIDER: " ",
      JIMI_MODEL_NAME: " ",
      JIMI_MODEL_BASE_URL: " ",
    },
  },
});
