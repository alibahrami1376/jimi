import { createContext, use } from "react";

import type { Modules } from "./useModules";

export const ModulesContext = createContext<Modules | null>(null);

export function useModulesContext(): Modules {
  const modules = use(ModulesContext);
  if (!modules) throw new Error("useModulesContext needs a ModulesContext");
  return modules;
}
