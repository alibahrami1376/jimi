import { loadText } from "@jimi/web-sdk/testing";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, expect, test, vi } from "vitest";

import module from ".";

beforeAll(() => loadText(module));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("the page counts a click", async () => {
  const fetchMock = vi
    .fn<typeof fetch>()
    .mockResolvedValueOnce(Response.json({ count: 1 }))
    .mockResolvedValueOnce(Response.json({ count: 2 }));
  vi.stubGlobal("fetch", fetchMock);

  const Page = module.page;
  render(<Page />);
  await screen.findByText("Clicks so far: 1");
  fireEvent.click(screen.getByRole("button", { name: "Add a click" }));
  await screen.findByText("Clicks so far: 2");
  expect(fetchMock).toHaveBeenLastCalledWith("/api/modules/MODULE_ID/clicks", { method: "POST" });
});

test("the page says so when the server does not answer", async () => {
  vi.stubGlobal("fetch", () => Promise.resolve(new Response("", { status: 500 })));
  const Page = module.page;
  render(<Page />);
  await screen.findByRole("alert");
});
