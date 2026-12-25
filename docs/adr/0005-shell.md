# 5. Shell, tabs and theme

Date: 2026-12-25

- **Components are ours**, written in the style of shadcn/ui on Radix, with its token names. Tests check the contrast of the colors in both themes.
- **Vazirmatn is bundled.** One font covers Persian and Latin, with no request to another server.
- **Tabs live in the browser's storage.** They describe one window, not the installation. Every open tab stays mounted, so it keeps its state. The address follows the active tab, without a router library.
- **The theme lives in the database**, with a copy in the browser. A small script in `index.html` applies the copy before the first paint, so the wrong theme never flashes.
- **The close button is for the mouse only.** An ARIA tablist may contain only tabs, so the keyboard uses Delete.
- **No Playwright yet.** Component tests cover the behavior, and a browser download did not seem worth it at this size. *Replaced by [10](0010-running-and-testing.md).*
