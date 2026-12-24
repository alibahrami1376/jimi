import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { i18n } from "../i18n";
import { SystemStatus } from "./SystemStatus";

const fetchMock = vi.fn<typeof fetch>();

beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  cleanup();
  fetchMock.mockReset();
  vi.unstubAllGlobals();
});

const healthy = () => Response.json({ status: "ok", database: "ok" });
const databaseDown = () =>
  Response.json({ status: "degraded", database: "unreachable" }, { status: 503 });

test("shows loading until the API answers", () => {
  fetchMock.mockReturnValue(new Promise(() => undefined));
  render(<SystemStatus />);
  expect(screen.getByRole("status").textContent).toBe(i18n.t("status.summary.loading"));
});

test.each([
  ["healthy", () => Promise.resolve(healthy())],
  ["databaseDown", () => Promise.resolve(databaseDown())],
  ["apiDown", () => Promise.reject(new TypeError("network"))],
  // What the Vite proxy answers when nothing listens on port 8000.
  ["apiDown", () => Promise.resolve(new Response("", { status: 500 }))],
  ["apiDown", () => Promise.resolve(Response.json({ surprise: true }))],
] as const)("shows %s", async (state, answer) => {
  fetchMock.mockImplementation(answer);
  render(<SystemStatus />);
  await screen.findByText(i18n.t(`status.summary.${state}`));
});

test("checks again on request", async () => {
  fetchMock.mockResolvedValueOnce(databaseDown()).mockResolvedValueOnce(healthy());
  render(<SystemStatus />);
  await screen.findByText(i18n.t("status.summary.databaseDown"));
  fireEvent.click(screen.getByRole("button"));
  await screen.findByText(i18n.t("status.summary.healthy"));
});
