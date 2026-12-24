import { useCallback, useEffect, useState } from "react";

import { listModules, switchModule, type ModuleInfo } from "../api";
import { loadWebModules, type ModulePage } from "./loadWebModules";

export type ModulesState =
  | { status: "loading" }
  | { status: "failed" }
  | { status: "ready"; modules: ModuleInfo[]; pages: ModulePage[] };

async function load(): Promise<ModulesState> {
  try {
    const modules = await listModules();
    return { status: "ready", modules, pages: await loadWebModules(modules) };
  } catch {
    return { status: "failed" };
  }
}

export interface Modules {
  state: ModulesState;
  retry: () => void;
  /** Rejects when the server refuses or cannot be reached. */
  switchTo: (id: string, enabled: boolean) => Promise<void>;
}

export function useModules(): Modules {
  const [state, setState] = useState<ModulesState>({ status: "loading" });

  useEffect(() => {
    let current = true;
    void load().then((next) => {
      if (current) setState(next);
    });
    return () => {
      current = false;
    };
  }, []);

  const retry = useCallback(() => {
    setState({ status: "loading" });
    void load().then(setState);
  }, []);

  const switchTo = useCallback(async (id: string, enabled: boolean) => {
    await switchModule(id, enabled);
    setState(await load());
  }, []);

  return { state, retry, switchTo };
}
