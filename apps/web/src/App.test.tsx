import { useOpenPage, useOpenRequest } from "@jimi/web-sdk";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { Puzzle } from "lucide-react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { ModuleInfo, RecentRun } from "./api";
import { App } from "./App";
import { i18n } from "./i18n";

// Stands in for the modules folder. The shell itself never names a module.
vi.mock("./modules/loadWebModules", async (original) => {
  const real = await original<typeof import("./modules/loadWebModules")>();
  const web =
    (id: string, page: () => React.ReactNode, route = `/${id}`, homeCard?: () => React.ReactNode) =>
    () =>
      Promise.resolve({ id, icon: Puzzle, route, page, homeCard, messages: { en: {} } });
  const boom = () => {
    throw new Error("boom");
  };
  function CardPage() {
    return <p>asked for {useOpenRequest()?.target ?? "nothing"}</p>;
  }
  function OpenCard() {
    const open = useOpenPage();
    return (
      <button
        onClick={() => {
          open("item 7");
        }}
      >
        item 7
      </button>
    );
  }
  const loaders = {
    "/modules/notes/web/": web("notes", () => <input aria-label="note" />),
    "/modules/crash/web/": web("crash", boom, "/crash", boom),
    "/modules/cards/web/": web("cards", CardPage, "/cards", OpenCard),
    "/modules/broken/web/": () => Promise.reject(new Error("no code")),
    "/modules/greedy/web/": web("greedy", () => <p>greedy page</p>, "/settings"),
  };
  return { ...real, loadWebModules: (list: ModuleInfo[]) => real.loadWebModules(list, loaders) };
});

let modules: ModuleInfo[];
let theme: string;
let runs: RecentRun[];
let apiIsDown: boolean;
let systemIsDark: boolean;

function answer(url: string, init?: RequestInit): Response {
  if (apiIsDown) return new Response("", { status: 500 });
  const body = JSON.parse((init?.body as string | undefined) ?? "null") as never;
  if (url === "/api/health") return Response.json({ status: "ok", database: "ok" });
  if (url === "/api/settings") {
    if (init?.method === "PUT") theme = (body as { theme: string }).theme;
    return Response.json({ theme });
  }
  if (url === "/api/runs") return Response.json(runs);
  if (url === "/api/model") return Response.json({ connection: {}, environment: {}, options: [] });
  if (init?.method === "PATCH") {
    const id = url.split("/").at(-1);
    const state = (body as { enabled: boolean }).enabled ? "enabled" : "disabled";
    modules = modules.map((module) => (module.id === id ? { ...module, state } : module));
  }
  return Response.json(modules);
}

const module = (id: string, extra: Partial<ModuleInfo> = {}): ModuleInfo => ({
  id,
  name: `The ${id}`,
  version: "1.0",
  state: "enabled",
  error: null,
  ...extra,
});

beforeEach(() => {
  localStorage.clear();
  window.history.replaceState(null, "", "/");
  document.documentElement.className = "";
  modules = [module("crash"), module("notes")];
  theme = "system";
  runs = [];
  apiIsDown = false;
  systemIsDark = false;
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  vi.stubGlobal("fetch", (url: string, init?: RequestInit) => Promise.resolve(answer(url, init)));
  vi.stubGlobal("matchMedia", () => ({
    matches: systemIsDark,
    addEventListener: () => undefined,
    removeEventListener: () => undefined,
  }));
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private readonly onChange: (entries: { isIntersecting: boolean }[]) => void) {}
      observe() {
        this.onChange([{ isIntersecting: true }]);
      }
      disconnect() {
        // nothing to release
      }
    },
  );
  Element.prototype.scrollIntoView = () => undefined;
});

afterEach(async () => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  await i18n.changeLanguage("en");
});

const tabNames = () => screen.getAllByRole("tab").map((tab) => tab.textContent);
const activeTab = () => screen.getByRole("tab", { selected: true });
const openFromSidebar = async (name: string) => {
  fireEvent.click(await screen.findByRole("link", { name }));
};
const press = (key: string, extra = {}) => {
  activeTab().focus();
  fireEvent.keyDown(activeTab(), { key, ...extra });
};

test("the sidebar lists enabled modules, and only those", async () => {
  modules.push(module("off", { state: "disabled" }), module("bad", { state: "failed" }));
  render(<App />);
  await screen.findByRole("link", { name: "The notes" });
  const links = within(screen.getByRole("navigation")).getAllByRole("link");
  expect(links.map((link) => link.textContent)).toEqual([
    "Home",
    "The crash",
    "The notes",
    "Modules",
    "Settings",
  ]);
});

test("tabs open once, are controlled by keyboard, and keep their content", async () => {
  render(<App />);
  await openFromSidebar("The notes");
  fireEvent.change(screen.getByLabelText("note"), { target: { value: "draft" } });
  await openFromSidebar("Settings");
  await openFromSidebar("The notes");
  expect(tabNames()).toEqual(["Home", "The notes", "Settings"]);
  expect(window.location.pathname).toBe("/notes");
  expect(document.title).toBe("The notes – Jimi");
  expect(screen.getByLabelText<HTMLInputElement>("note").value).toBe("draft");

  press("ArrowRight");
  expect(activeTab().textContent).toBe("Settings");
  expect(document.activeElement).toBe(activeTab());
  press("ArrowRight");
  expect(activeTab().textContent).toBe("Home");
  press("End");
  press("ArrowLeft", { ctrlKey: true, shiftKey: true });
  expect(tabNames()).toEqual(["Home", "Settings", "The notes"]);
  expect(document.activeElement).toBe(activeTab());

  press("Delete");
  expect(tabNames()).toEqual(["Home", "The notes"]);
  expect(document.activeElement).toBe(activeTab());
  press("Delete");
  press("Delete");
  expect(tabNames()).toEqual(["Home"]);
});

test("arrow keys follow the reading direction", async () => {
  await i18n.changeLanguage("fa");
  render(<App />);
  await openFromSidebar("Settings");
  press("Home");
  press("ArrowLeft");
  expect(activeTab().textContent).toBe("Settings");
});

test("each tab controls the panel it names", async () => {
  render(<App />);
  await openFromSidebar("The notes");
  const panel = screen.getByRole("tabpanel");
  expect(activeTab().getAttribute("aria-controls")).toBe(panel.id);
  expect(panel.getAttribute("aria-labelledby")).toBe(activeTab().id);
  expect(screen.getAllByRole("tab").map((tab) => tab.tabIndex)).toEqual([-1, 0]);
});

test("tabs come back after a restart", async () => {
  render(<App />);
  await openFromSidebar("Settings");
  await openFromSidebar("The notes");
  cleanup();
  window.history.replaceState(null, "", "/");

  render(<App />);
  await screen.findByRole("tablist");
  expect(tabNames()).toEqual(["Home", "Settings", "The notes"]);
  expect(activeTab().textContent).toBe("The notes");
});

test("the address decides which tab is shown", async () => {
  window.history.replaceState(null, "", "/notes");
  render(<App />);
  await screen.findByLabelText("note");
  expect(tabNames()).toEqual(["Home", "The notes"]);
});

test("switching a module off closes its tab and removes its link", async () => {
  render(<App />);
  await openFromSidebar("The notes");
  await openFromSidebar("Modules");
  fireEvent.click(screen.getByRole("switch", { name: "Use The notes" }));
  await waitFor(() => {
    expect(screen.queryByRole("link", { name: "The notes" })).toBeNull();
  });
  expect(tabNames()).toEqual(["Home", "Modules"]);

  fireEvent.click(screen.getByRole("switch", { name: "Use The notes" }));
  await screen.findByRole("link", { name: "The notes" });
});

test("a tab of a removed module disappears after a restart", async () => {
  localStorage.setItem(
    "jimi.tabs",
    JSON.stringify({ open: ["home", "module:gone", "settings"], active: "module:gone" }),
  );
  render(<App />);
  await screen.findByRole("tablist");
  expect(tabNames()).toEqual(["Home", "Settings"]);
});

test("a crash or missing code in one module leaves the shell working", async () => {
  modules.push(module("broken"), module("greedy"));
  render(<App />);
  for (const name of ["The crash", "The broken", "The greedy"]) {
    await openFromSidebar(name);
    expect(within(screen.getByRole("tabpanel")).getByRole("alert")).toBeTruthy();
  }
  await openFromSidebar("The notes");
  expect(screen.getByLabelText("note")).toBeTruthy();
});

test("without the API the tabs are kept for later", async () => {
  localStorage.setItem(
    "jimi.tabs",
    JSON.stringify({ open: ["home", "module:notes"], active: "module:notes" }),
  );
  apiIsDown = true;
  render(<App />);
  await screen.findByText(i18n.t("runs.failed")); // Home offers its own "Try again"
  const alert = screen
    .getAllByRole("alert")
    .find((one) => one.textContent.includes(i18n.t("modules.loadFailed")));
  if (!alert) throw new Error("the missing modules are not reported");
  expect(tabNames()).toEqual(["Home"]);

  apiIsDown = false;
  fireEvent.click(within(alert).getByRole("button", { name: "Try again" }));
  await screen.findByLabelText("note");
  expect(tabNames()).toEqual(["Home", "The notes"]);
});

test("the modules page explains a failed module and offers no switch for it", async () => {
  modules = [module("bad", { state: "failed", error: "incompatible_sdk" })];
  render(<App />);
  await openFromSidebar("Modules");
  expect(screen.getByText(i18n.t("modules.error.incompatible_sdk"))).toBeTruthy();
  expect(screen.queryByRole("switch")).toBeNull();
});

test("the theme changes at once and is kept", async () => {
  render(<App />);
  await openFromSidebar("Settings");
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  expect(document.documentElement.classList.contains("dark")).toBe(true);
  expect(localStorage.getItem("jimi.theme")).toBe("dark");
  await waitFor(() => {
    expect(theme).toBe("dark");
  });
  cleanup();

  // Another browser has no copy of its own, so it takes the server's.
  localStorage.clear();
  document.documentElement.className = "";
  render(<App />);
  await waitFor(() => {
    expect(document.documentElement.classList.contains("dark")).toBe(true);
  });
});

test("the system theme is followed", async () => {
  systemIsDark = true;
  render(<App />);
  await screen.findByRole("tablist");
  expect(document.documentElement.classList.contains("dark")).toBe(true);
});

test("a theme that could not be saved is reported", async () => {
  render(<App />);
  await openFromSidebar("Settings");
  apiIsDown = true;
  fireEvent.click(screen.getByRole("radio", { name: "Dark" }));
  await screen.findByText(i18n.t("settings.saveFailed"));
});

test("a Home card opens its page, and a crash in another card stays there", async () => {
  modules.push(module("cards"));
  render(<App />);
  await screen.findByText(i18n.t("crash.card", { name: "The crash" }));
  fireEvent.click(screen.getByRole("button", { name: "item 7" }));
  expect(activeTab().textContent).toBe("The cards");
  expect(screen.getByText("asked for item 7")).toBeTruthy();
  expect(document.activeElement).toBe(screen.getByRole("tabpanel"));

  await openFromSidebar("Modules");
  fireEvent.click(screen.getByRole("switch", { name: "Use The cards" }));
  await waitFor(() => {
    expect(screen.queryByRole("link", { name: "The cards" })).toBeNull();
  });
  await openFromSidebar("Home");
  expect(screen.queryByRole("button", { name: "item 7" })).toBeNull();
});

test("Home lists recent runs, or says why there are none", async () => {
  render(<App />);
  await screen.findByText(i18n.t("runs.empty"));
  cleanup();

  const run: RecentRun = {
    id: "1",
    module_id: "notes",
    model: "some-model",
    status: "completed",
    started_at: "2026-12-25T05:00:00Z",
    duration_ms: 1234,
    input_tokens: 1500,
    output_tokens: null,
  };
  runs = [run, { ...run, id: "2", module_id: "core", status: "failed" }];
  render(<App />);
  const table = await screen.findByRole("table", { name: "Recent runs" });
  const [, first, second] = within(table).getAllByRole("row");
  if (!first || !second) throw new Error("rows are missing");
  const cells = within(first).getAllByRole("cell");
  expect(cells.slice(0, 6).map((cell) => cell.textContent)).toEqual([
    "The notes",
    "some-model",
    "Completed",
    "1.2 s",
    "1,500",
    "Unknown",
  ]);
  expect(second.textContent).toContain("Connection test");
});

test("runs that cannot be loaded are reported", async () => {
  apiIsDown = true;
  render(<App />);
  await screen.findByText(i18n.t("runs.failed"));
});
