import { readFileSync } from "node:fs";
import path from "node:path";

import { expect, test } from "vitest";

const css = readFileSync(path.join(import.meta.dirname, "styles.css"), "utf8");

function tokens(selector: string): Record<string, string> {
  const start = css.indexOf(`${selector} {`);
  const block = css.slice(start, css.indexOf("}", start));
  return Object.fromEntries(
    [...block.matchAll(/--([\w-]+): (#[0-9a-f]{6});/g)].map((m) => [m[1] ?? "", m[2] ?? ""]),
  );
}

function luminance(hex: string): number {
  const [r = 0, g = 0, b = 0] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [dark = 0, light = 0] = [luminance(a), luminance(b)].sort((x, y) => x - y);
  return (light + 0.05) / (dark + 0.05);
}

const TEXT = 4.5;
const CONTROL = 3;
const PAIRS: [string, string, number][] = [
  ["foreground", "background", TEXT],
  ["foreground", "card", TEXT],
  ["foreground", "muted", TEXT],
  ["muted-foreground", "background", TEXT],
  ["muted-foreground", "card", TEXT],
  ["muted-foreground", "muted", TEXT],
  ["primary-foreground", "primary", TEXT],
  ["accent-foreground", "accent", TEXT],
  ["destructive", "card", TEXT],
  ["background", "destructive", TEXT],
  ["success", "card", TEXT],
  ["warning", "card", TEXT],
  ["input", "background", CONTROL],
  ["input", "card", CONTROL],
  ["input", "muted", CONTROL],
  ["ring", "background", CONTROL],
  ["ring", "card", CONTROL],
];

test.each([":root,\n.light", ".dark"])("%s colors are readable", (selector) => {
  const colors = tokens(selector);
  const tooWeak = PAIRS.filter(
    ([a, b, least]) => contrast(colors[a] ?? "", colors[b] ?? "") < least || !colors[a],
  );
  expect(tooWeak).toEqual([]);
});
