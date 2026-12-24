export type Health = "healthy" | "databaseDown" | "apiDown";

const TIMEOUT_MS = 5000;

function readDatabase(body: unknown): unknown {
  return typeof body === "object" && body !== null && "database" in body
    ? body.database
    : undefined;
}

/** Never rejects: anything other than a valid answer from the API counts as "apiDown". */
export async function fetchHealth(): Promise<Health> {
  try {
    const response = await fetch("/api/health", {
      cache: "no-store",
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
    const database = readDatabase(await response.json());
    if (response.ok && database === "ok") return "healthy";
    if (response.status === 503 && database === "unreachable") return "databaseDown";
  } catch {
    // Network error, timeout, or an answer that is not JSON.
  }
  return "apiDown";
}
