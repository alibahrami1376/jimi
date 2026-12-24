import type { ComponentType } from "react";
import { useTranslation } from "react-i18next";

/** Text by key. Values may hold `{{name}}` placeholders. */
export type Messages = Record<string, string>;

/** The web part of a module: the default export of `modules/<id>/web/src/index.tsx`. */
export interface WebModule {
  /** The same id as in the module's Python manifest. */
  id: string;
  /** Decorative: the module's name is always shown or read out with it. */
  icon: ComponentType<{ className?: string }>;
  /** Address of the page, for example `/notes`. */
  route: `/${string}`;
  page: ComponentType;
  /** Optional content for a card on the Home page. */
  homeCard?: ComponentType;
  messages: { en: Messages };
}

export function defineModule(module: WebModule): WebModule {
  return module;
}

/** Reads the module's own messages in the current language. */
export function useModuleText(moduleId: string) {
  const { i18n } = useTranslation();
  // The shell's keys are typed. A module's keys are its own, so they are plain strings here.
  const translate = i18n.t as (key: string, options: Record<string, unknown>) => string;
  return (key: string, values: Record<string, string | number> = {}): string =>
    translate(key, { ...values, ns: moduleId });
}

/** Calls the module's own API, for example `callModule("notes", "/items")`. */
export async function callModule<T>(
  moduleId: string,
  path: `/${string}`,
  init?: RequestInit,
): Promise<T> {
  const response = await fetch(`/api/modules/${moduleId}${path}`, init);
  if (!response.ok) throw new Error(`${path} answered ${String(response.status)}`);
  return (await response.json()) as T;
}
