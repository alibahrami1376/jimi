// Runs the API and restarts it when a Python file changes.
//
// uvicorn's own --reload is not used, because on Windows it sends Ctrl+C to the whole console,
// which also stops the web page and `pnpm dev` itself.
import { spawn, spawnSync } from "node:child_process";
import { statSync, watch } from "node:fs";
import { join } from "node:path";

const WINDOWS = process.platform === "win32";
const command = ["run", "uvicorn", "jimi_core.app:create_app", "--factory"];
const options = ["--host", "127.0.0.1", "--port", process.env.JIMI_API_PORT ?? "8000"];
// A reply that is still streaming must not hold up a restart or Ctrl+C.
options.push("--timeout-graceful-shutdown", "3");

let api = null;
let startedAt = 0;
let restarting = false;
let stopping = false;
let timer;

function start() {
  startedAt = Date.now();
  api = spawn("uv", [...command, ...options], { stdio: "inherit" });
  api.on("error", (error) => {
    console.error(`uv could not be started: ${error.message}`);
    process.exit(1);
  });
  api.on("exit", (code) => {
    api = null;
    if (stopping) process.exit(0);
    if (restarting) {
      restarting = false;
      start();
    } else {
      console.log(`The API stopped (${code}). It starts again when a Python file changes.`);
    }
  });
}

function stopApi() {
  // Windows has no gentle way to stop one process tree without reaching the whole console.
  if (WINDOWS) spawnSync("taskkill", ["/PID", String(api.pid), "/T", "/F"]);
  else api.kill("SIGTERM");
}

function restart() {
  console.log("A Python file changed. Restarting the API…");
  if (api === null) return start();
  restarting = true;
  stopApi();
}

/** Windows also reports files that were only read, so the time of the last change decides. */
function hasChanged(path) {
  try {
    return statSync(path).mtimeMs > startedAt;
  } catch {
    return true; // deleted
  }
}

for (const folder of ["packages", "modules"]) {
  watch(folder, { recursive: true }, (_, name) => {
    if (!name?.endsWith(".py") || stopping || restarting) return;
    if (!hasChanged(join(folder, name))) return;
    clearTimeout(timer);
    timer = setTimeout(restart, 300); // several files are often saved together
  });
}

for (const signal of ["SIGINT", "SIGTERM"]) {
  process.on(signal, () => {
    if (stopping) return;
    stopping = true;
    clearTimeout(timer);
    if (api === null) process.exit(0);
    // On Windows, Ctrl+C has already reached the API as well.
    if (!WINDOWS) stopApi();
  });
}

start();
