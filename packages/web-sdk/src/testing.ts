import i18n from "i18next";
import { initReactI18next } from "react-i18next";

import type { WebModule } from ".";

/** Loads a module's messages, so its tests see the same text as people do. */
export async function loadText(module: WebModule): Promise<void> {
  await i18n.use(initReactI18next).init({
    lng: "en",
    resources: { en: { [module.id]: module.messages.en } },
    interpolation: { escapeValue: false },
  });
}
