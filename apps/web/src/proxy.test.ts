// @vitest-environment node
import path from "node:path";

import { loadConfigFromFile } from "vite";
import { expect, test } from "vitest";

test("the dev proxy keeps the browser's Host, which the API checks", async () => {
  const file = path.join(import.meta.dirname, "../vite.config.ts");
  const loaded = await loadConfigFromFile({ command: "serve", mode: "test" }, file);
  expect(loaded?.config.server?.proxy?.["/api"]).toMatchObject({ changeOrigin: false });
});
