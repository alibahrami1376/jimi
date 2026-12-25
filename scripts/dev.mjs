// Starts the API and the web page together. Ctrl+C stops both.
import concurrently from "concurrently";

const { result } = concurrently(
  [
    { name: "api", command: "node scripts/dev-api.mjs" },
    { name: "web", command: "vite apps/web" },
  ],
  { prefix: "name", killOthersOn: ["success", "failure"] },
);

result.catch(() => {
  process.exitCode = 1;
});
