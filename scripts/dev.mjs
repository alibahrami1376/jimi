// Starts the API and the web page together. Ctrl+C stops both.
import concurrently from "concurrently";

const apiPort = process.env.JIMI_API_PORT ?? "8000";

const { result } = concurrently(
  [
    {
      name: "api",
      command:
        `uv run uvicorn jimi_core.app:create_app --factory --host 127.0.0.1 --port ${apiPort}` +
        " --reload --reload-dir packages --reload-dir modules" +
        // A reply that is still streaming must not hold up a restart or Ctrl+C.
        " --timeout-graceful-shutdown 3",
    },
    { name: "web", command: "vite apps/web" },
  ],
  { prefix: "name", killOthersOn: ["success", "failure"] },
);

result.catch(() => {
  process.exitCode = 1;
});
