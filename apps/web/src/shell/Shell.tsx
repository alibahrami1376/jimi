import { Alert, Button, Page } from "@jimi/ui";
import { OpenRequestContext, type OpenRequest } from "@jimi/web-sdk";
import { Blocks, House, Puzzle, Settings } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useTranslation } from "react-i18next";

import type { ModulePage } from "../modules/loadWebModules";
import type { Modules } from "../modules/useModules";
import { HomePage } from "../pages/HomePage";
import { ModulesPage } from "../pages/ModulesPage";
import { SettingsPage } from "../pages/SettingsPage";
import { ErrorBoundary } from "./ErrorBoundary";
import { modulePageId, OpenAnyPageContext } from "./openPage";
import type { ShellPage } from "./pages";
import { Sidebar } from "./Sidebar";
import { panelId, TabBar, tabId } from "./TabBar";
import { closeTab, HOME, keepTabs, moveTab, openTab, readTabs, writeTabs, type Tabs } from "./tabs";

const NO_PAGES: ModulePage[] = [];

function BrokenPage() {
  const { t } = useTranslation();
  return <Alert className="m-page">{t("crash.page")}</Alert>;
}

function usePages(modulePages: ModulePage[]): ShellPage[] {
  const { t } = useTranslation();
  return useMemo(
    () => [
      { id: HOME, path: "/", label: t("home.title"), icon: House, Content: HomePage },
      ...modulePages.map(({ info, route, web }) => ({
        id: modulePageId(info.id),
        path: route,
        label: info.name,
        icon: web?.icon ?? Puzzle,
        Content: web?.page ?? BrokenPage,
      })),
      {
        id: "modules",
        path: "/modules",
        label: t("modules.title"),
        icon: Blocks,
        Content: ModulesPage,
      },
      {
        id: "settings",
        path: "/settings",
        label: t("settings.title"),
        icon: Settings,
        Content: SettingsPage,
      },
    ],
    [modulePages, t],
  );
}

/** An address other than "/" says which page to show. "/" continues where the user left. */
function startingTabs(pages: ShellPage[]): Tabs {
  const { pathname } = window.location;
  const page = pathname === "/" ? undefined : pages.find(({ path }) => path === pathname);
  return page ? openTab(readTabs(), page.id) : readTabs();
}

export function Shell({ modules }: { modules: Modules }) {
  const { t } = useTranslation();
  const { state } = modules;
  const ready = state.status === "ready";
  const pages = usePages(ready ? state.pages : NO_PAGES);
  const [stored, setTabs] = useState(() => startingTabs(pages));

  // Without the module list, unknown tabs are only hidden: they may be back after a retry.
  const tabs = useMemo(
    () => keepTabs(stored, (id) => pages.some((page) => page.id === id)),
    [stored, pages],
  );
  if (ready && tabs !== stored) setTabs(tabs);

  const openPages = tabs.open.flatMap((id) => pages.find((page) => page.id === id) ?? []);
  const activePage = openPages.find((page) => page.id === tabs.active);

  useEffect(() => {
    if (ready) writeTabs(stored);
  }, [ready, stored]);

  const activePath = activePage?.path;
  const activeLabel = activePage?.label;
  useEffect(() => {
    if (activeLabel) document.title = t("app.pageTitle", { page: activeLabel });
    if (ready && activePath && window.location.pathname !== activePath) {
      window.history.pushState(null, "", activePath);
    }
  }, [ready, activePath, activeLabel, t]);

  useEffect(() => {
    function onPopState() {
      const page = pages.find(({ path }) => path === window.location.pathname);
      if (page) setTabs((current) => openTab(current, page.id));
    }
    window.addEventListener("popstate", onPopState);
    return () => {
      window.removeEventListener("popstate", onPopState);
    };
  }, [pages]);

  /** What each page was last asked to show. */
  const [requests, setRequests] = useState<Record<string, OpenRequest | null>>({});
  const open = useCallback((id: string, target?: string) => {
    setRequests((all) => ({ ...all, [id]: target === undefined ? null : { target } }));
    setTabs((current) => openTab(current, id));
  }, []);

  // A link inside a page disappears with its tab, so the focus moves on to the page it opened.
  const moveFocus = useRef(false);
  const openFromPage = useCallback(
    (id: string, target?: string) => {
      moveFocus.current = true;
      open(id, target);
    },
    [open],
  );
  useEffect(() => {
    if (moveFocus.current) document.getElementById(panelId(tabs.active))?.focus();
    moveFocus.current = false;
  }, [tabs.active]);

  return (
    <div className="flex h-dvh">
      <Sidebar pages={pages} active={tabs.active} onOpen={open} />
      <div className="flex min-w-0 flex-1 flex-col">
        <TabBar
          pages={openPages}
          active={tabs.active}
          onOpen={open}
          onClose={(id) => {
            setTabs((current) => closeTab(current, id));
          }}
          onMove={(id, to) => {
            setTabs((current) => moveTab(current, id, to));
          }}
        />
        <main className="min-h-0 flex-1 overflow-y-auto">
          {state.status === "failed" && (
            <Alert
              className="m-4"
              action={
                <Button variant="outline" size="sm" onClick={modules.retry}>
                  {t("modules.retry")}
                </Button>
              }
            >
              {t("modules.loadFailed")}
            </Alert>
          )}
          {/* Hidden tabs stay mounted, so switching back finds them as they were. */}
          {openPages.map(({ id, label, Content }) => (
            <div
              key={id}
              role="tabpanel"
              id={panelId(id)}
              aria-labelledby={tabId(id)}
              tabIndex={0}
              hidden={id !== tabs.active}
              className="h-full -outline-offset-2"
            >
              <ErrorBoundary
                message={t("crash.page")}
                wrap={(alert) => <Page title={label}>{alert}</Page>}
              >
                <OpenAnyPageContext value={openFromPage}>
                  <OpenRequestContext value={requests[id] ?? null}>
                    <Content />
                  </OpenRequestContext>
                </OpenAnyPageContext>
              </ErrorBoundary>
            </div>
          ))}
        </main>
      </div>
    </div>
  );
}
