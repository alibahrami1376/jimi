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

export interface AppSettings {
  theme: Theme;
}

async function call<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const init: RequestInit = { method, cache: "no-store", signal: AbortSignal.timeout(8000) };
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

export const getSettings = () => call<AppSettings>("/api/settings");

export const putSettings = (settings: AppSettings) =>
  call<AppSettings>("/api/settings", "PUT", settings);
