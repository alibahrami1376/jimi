import type { WebModule } from "@jimi/web-sdk";

import type { ModuleInfo } from "../api";
import { i18n } from "../i18n";

type Loader = () => Promise<unknown>;

// Vite finds the modules' web parts when it builds or starts, so none is named here.
const installed = import.meta.glob("../../../../modules/*/web/src/index.tsx", {
  import: "default",
});

export const RESERVED_ROUTES = ["/", "/modules", "/settings"];

export interface ModulePage {
  info: ModuleInfo;
  route: string;
  /** Missing when the module's web code could not be loaded. */
  web?: WebModule;
}

function isWebModule(value: unknown): value is WebModule {
  return typeof value === "object" && value !== null && "id" in value && "page" in value;
}

/** Loads the pages of the enabled modules. Modules without a web part are left out. */
export async function loadWebModules(
  modules: ModuleInfo[],
  loaders: Record<string, Loader> = installed,
): Promise<ModulePage[]> {
  const found = modules
    .filter((info) => info.state === "enabled")
    .flatMap((info) => {
      const key = Object.keys(loaders).find((path) => path.includes(`/modules/${info.id}/web/`));
      const loader = key === undefined ? undefined : loaders[key];
      return loader ? [{ info, loader }] : [];
    });

  const usedRoutes = new Set(RESERVED_ROUTES);
  const results = await Promise.allSettled(found.map(async ({ loader }) => loader()));
  return found.map(({ info }, index) => {
    const result = results[index];
    const web = result?.status === "fulfilled" ? result.value : undefined;
    if (!isWebModule(web) || web.id !== info.id || usedRoutes.has(web.route)) {
      console.error(
        `The web part of module "${info.id}" cannot be used. Check its id and route.`,
        result?.status === "rejected" ? result.reason : web,
      );
      return { info, route: `/${info.id}` };
    }
    usedRoutes.add(web.route);
    i18n.addResourceBundle("en", info.id, web.messages.en, true, true);
    return { info, route: web.route, web };
  });
}
