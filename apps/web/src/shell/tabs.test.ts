import { beforeEach, expect, test } from "vitest";

import { closeTab, keepTabs, moveTab, openTab, readTabs, writeTabs } from "./tabs";

const tabs = { open: ["home", "a", "b"], active: "a" };

beforeEach(() => {
  localStorage.clear();
});

test("opening adds a tab once", () => {
  expect(openTab(tabs, "c")).toEqual({ open: ["home", "a", "b", "c"], active: "c" });
  expect(openTab(tabs, "b")).toEqual({ open: ["home", "a", "b"], active: "b" });
});

test("closing picks a neighbour, and home when nothing is left", () => {
  expect(closeTab(tabs, "a")).toEqual({ open: ["home", "b"], active: "b" });
  expect(closeTab({ ...tabs, active: "b" }, "b")).toEqual({ open: ["home", "a"], active: "a" });
  expect(closeTab(tabs, "b")).toEqual({ open: ["home", "a"], active: "a" });
  expect(closeTab({ open: ["a"], active: "a" }, "a")).toEqual({ open: ["home"], active: "home" });
});

test("moving stays within bounds", () => {
  expect(moveTab(tabs, "a", 0).open).toEqual(["a", "home", "b"]);
  expect(moveTab(tabs, "home", 2).open).toEqual(["a", "b", "home"]);
  expect(moveTab(tabs, "a", 3)).toBe(tabs);
  expect(moveTab(tabs, "home", -1)).toBe(tabs);
});

test("tabs without a page are closed", () => {
  expect(keepTabs(tabs, (id) => id !== "a")).toEqual({ open: ["home", "b"], active: "b" });
  expect(keepTabs(tabs, () => true)).toBe(tabs);
});

test("stored tabs come back, and damaged ones are ignored", () => {
  writeTabs(tabs);
  expect(readTabs()).toEqual(tabs);

  const start = { open: ["home"], active: "home" };
  for (const bad of ["", "nonsense", "null", "[]", '{"open":[],"active":"a"}', '{"open":5}']) {
    localStorage.setItem("jimi.tabs", bad);
    expect(readTabs()).toEqual(start);
  }
  localStorage.setItem("jimi.tabs", '{"open":["a","a",7],"active":"gone"}');
  expect(readTabs()).toEqual({ open: ["a"], active: "a" });
});
