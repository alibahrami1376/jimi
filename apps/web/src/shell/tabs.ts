import { readStored, writeStored } from "../storage";

export const HOME = "home";
const KEY = "jimi.tabs";

/** Which pages are open, in order. There is always at least one, and one is active. */
export interface Tabs {
  open: string[];
  active: string;
}

const START: Tabs = { open: [HOME], active: HOME };

export function openTab(tabs: Tabs, id: string): Tabs {
  return { open: tabs.open.includes(id) ? tabs.open : [...tabs.open, id], active: id };
}

export function closeTab(tabs: Tabs, id: string): Tabs {
  const index = tabs.open.indexOf(id);
  if (index < 0) return tabs;
  const open = tabs.open.filter((other) => other !== id);
  if (tabs.active !== id) return { ...tabs, open };
  // The next tab takes the place of the closed one, or the previous one at the end.
  const active = open[Math.min(index, open.length - 1)];
  return active === undefined ? START : { open, active };
}

export function moveTab(tabs: Tabs, id: string, to: number): Tabs {
  if (!tabs.open.includes(id) || to < 0 || to >= tabs.open.length) return tabs;
  const open = tabs.open.filter((other) => other !== id);
  open.splice(to, 0, id);
  return { ...tabs, open };
}

/** Closes the tabs whose page is gone, for example because its module was switched off. */
export function keepTabs(tabs: Tabs, exists: (id: string) => boolean): Tabs {
  return tabs.open.filter((id) => !exists(id)).reduce(closeTab, tabs);
}

export function readTabs(): Tabs {
  try {
    const value: unknown = JSON.parse(readStored(KEY) ?? "");
    if (typeof value !== "object" || value === null) return START;
    if (!("open" in value) || !Array.isArray(value.open) || !("active" in value)) return START;
    const open = [...new Set(value.open.filter((id): id is string => typeof id === "string"))];
    const active = open.find((id) => id === value.active) ?? open[0];
    return active === undefined ? START : { open, active };
  } catch {
    return START;
  }
}

export function writeTabs(tabs: Tabs) {
  writeStored(KEY, JSON.stringify(tabs));
}
