export type Theme = "light" | "dark" | "system";

export interface ModuleInfo {
  id: string;
  name: string;
  version: string | null;
  state: "enabled" | "disabled" | "failed";
  error:
    | "import_failed"
    | "invalid"
    | "incompatible_sdk"
    | "duplicate_id"
    | "register_failed"
    | null;
}

/** The record of one model call. `null` is unknown. */
export interface RecentRun {
  id: string;
  module_id: string;
  model: string;
  status: "running" | "completed" | "failed" | "cancelled" | "interrupted";
  started_at: string;
  duration_ms: number | null;
  input_tokens: number | null;
  output_tokens: number | null;
}

export interface AppSettings {
  theme: Theme;
}

export type ConnectionType = "openai" | "openai_compatible" | "anthropic" | "google" | "test";

export interface Connection {
  type: ConnectionType;
  model: string;
  address: string | null;
}

export interface ConnectionOption {
  type: ConnectionType;
  key_variable: string | null;
  key_required: boolean;
  key_set: boolean;
}

export interface ModelSettings {
  /** What is used now. A field is null while nothing sets it. */
  connection: { [Field in keyof Connection]: Connection[Field] | null };
  /** Fields that .env sets, each with its variable. */
  environment: Partial<Record<keyof Connection, string>>;
  environment_error:
    | "unknown_provider"
    | "test_model_off"
    | "address_not_used"
    | "bad_address"
    | "bad_name"
    | null;
  options: ConnectionOption[];
}

export type ModelErrorCode =
  | "not_configured"
  | "missing_key"
  | "wrong_key"
  | "openai_key_not_used"
  | "unknown_model"
  | "rate_limited"
  | "no_credit"
  | "too_long"
  | "rejected"
  | "option_not_accepted"
  | "network"
  | "timeout"
  | "provider_error"
  | "internal";

async function call<T>(
  path: string,
  method = "GET",
  body?: unknown,
  timeout = 8000,
): Promise<T> {
  const init: RequestInit = { method, cache: "no-store", signal: AbortSignal.timeout(timeout) };
  if (body !== undefined) {
    init.headers = { "Content-Type": "application/json" };
    init.body = JSON.stringify(body);
  }
  const response = await fetch(path, init);
  if (!response.ok) throw new Error(`${method} ${path} answered ${String(response.status)}`);
  return (await response.json()) as T;
}

export const listModules = () => call<ModuleInfo[]>("/api/modules");

export const switchModule = (id: string, enabled: boolean) =>
  call<ModuleInfo>(`/api/modules/${id}`, "PATCH", { enabled });

export const listRuns = () => call<RecentRun[]>("/api/runs");

export const getSettings = () => call<AppSettings>("/api/settings");

export const putSettings = (settings: AppSettings) =>
  call<AppSettings>("/api/settings", "PUT", settings);

export const getModel = () => call<ModelSettings>("/api/model");

export const putModel = (connection: Connection) =>
  call<ModelSettings>("/api/model", "PUT", connection);

// The server gives up on a silent provider after three minutes and says so. Wait for that.
export const testModel = (connection: Connection) =>
  call<{ error: ModelErrorCode | null }>("/api/model/test", "POST", connection, 200_000);
