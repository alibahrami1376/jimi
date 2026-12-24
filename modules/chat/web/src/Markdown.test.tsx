import { loadText } from "@jimi/web-sdk/testing";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeAll, expect, test } from "vitest";

import module from ".";
import { Markdown } from "./Markdown";

beforeAll(() => loadText(module));
afterEach(cleanup);

const show = (text: string) => render(<Markdown text={text} />).container;

test("HTML in a reply is shown as text and never becomes part of the page", () => {
  const page = show(
    '<script>window.hacked = 1</script>\n\nHi <img src=x onerror="window.hacked = 1"> <b>bold</b>',
  );
  expect(page.querySelector("script, img, b")).toBeNull();
  expect(page.textContent).toContain("<script>window.hacked = 1</script>");
  expect(page.textContent).toContain('onerror="window.hacked = 1"');
  expect("hacked" in window).toBe(false);
});

test("only complete web and mail addresses become links, and they open apart", () => {
  const page = show(
    "[web](https://example.com/a) [mail](mailto:a@example.com) [js](javascript:alert(1)) " +
      "[data](data:text/html,x) [local](/settings) [other](//example.com) [file](file:///c:/x)",
  );
  const links = [...page.querySelectorAll("a")];
  expect(links.map((link) => link.textContent)).toEqual(["web", "mail"]);
  for (const link of links) {
    expect(link.target).toBe("_blank");
    expect(link.rel).toBe("noopener noreferrer");
  }
  expect(page.textContent).toContain("js data local other file");
});

test("a remote image is a link and is not loaded", () => {
  const page = show("![a cat](https://example.com/cat.png)");
  expect(page.querySelector("img")).toBeNull();
  expect(screen.getByRole("link", { name: "Image: a cat" }).getAttribute("href")).toBe(
    "https://example.com/cat.png",
  );
});

test("each block has its own direction, and code is always left to right", () => {
  const page = show(
    "سلام `x = 1` دنیا\n\nHello\n\n- یک\n\n- two\n\n```python\nprint('سلام')\n```\n\n| الف | b |\n| - | - |\n| ۱ | 2 |",
  );
  const directions = (selector: string) =>
    [...page.querySelectorAll(selector)].map((block) => block.getAttribute("dir"));
  expect(directions("p")).toEqual(["auto", "auto", null, null]);
  expect(directions("ul, table")).toEqual(["auto", "auto"]);
  expect(directions("code")).toEqual(["ltr", "ltr"]);
  expect(directions("pre")).toEqual(["ltr"]);
});
