import { afterEach, expect, test } from "vitest";

import { i18n } from ".";

afterEach(() => i18n.changeLanguage("en"));

test("the document follows the language", async () => {
  expect(document.documentElement.lang).toBe("en");
  expect(document.documentElement.dir).toBe("ltr");

  await i18n.changeLanguage("fa");

  expect(document.documentElement.lang).toBe("fa");
  expect(document.documentElement.dir).toBe("rtl");
});
