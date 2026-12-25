import { createContext, use, useEffect, useEffectEvent, type ComponentType, type RefObject } from "react";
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
  /** Optional content for a card on the Home page. The shell adds the frame and the name. */
  homeCard?: ComponentType;
  messages: { en: Messages };
}

/** Set by the shell around each Home card. */
export const OpenPageContext = createContext<(target?: string) => void>(() => undefined);

/**
 * For a Home card: opens the module's own page in its tab. The page gets `target`, for example
 * the id of an item, from `useOpenRequest`.
 */
export const useOpenPage = () => use(OpenPageContext);

export interface OpenRequest {
  target: string;
}

/** Set by the shell around each page. */
export const OpenRequestContext = createContext<OpenRequest | null>(null);

/** For a page: what its Home card last asked for. Every click makes a new object. */
export const useOpenRequest = () => use(OpenRequestContext);

/**
 * Calls `onShown` each time the element comes into view, and when the window gets the focus.
 * Hidden tabs stay mounted, so this is the moment to read again what may have changed.
 */
export function useWhenShown(element: RefObject<HTMLElement | null>, onShown: () => void) {
  const shown = useEffectEvent(onShown);
  useEffect(() => {
    if (!element.current) return;
    let visible = false;
    const observer = new IntersectionObserver((entries) => {
      visible = entries.at(-1)?.isIntersecting ?? false;
      if (visible) shown();
    });
    const onFocus = () => {
      if (visible) shown();
    };
    observer.observe(element.current);
    window.addEventListener("focus", onFocus);
    return () => {
      observer.disconnect();
      window.removeEventListener("focus", onFocus);
    };
  }, [element]);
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

/** The module's API answered with an error status. */
export class ModuleRequestError extends Error {
  readonly status: number;

  constructor(path: string, status: number) {
    super(`${path} answered ${String(status)}`);
    this.status = status;
  }
}

export interface ModuleRequest extends Omit<RequestInit, "body"> {
  /** Sent as the JSON body. */
  json?: unknown;
}

async function request(
  moduleId: string,
  path: string,
  { json, ...init }: ModuleRequest,
): Promise<Response> {
  const response = await fetch(
    `/api/modules/${moduleId}${path}`,
    json === undefined
      ? init
      : { ...init, headers: { "Content-Type": "application/json" }, body: JSON.stringify(json) },
  );
  if (!response.ok) throw new ModuleRequestError(path, response.status);
  return response;
}

/** Calls the module's own API, for example `callModule("notes", "/items")`. */
export async function callModule<T>(
  moduleId: string,
  path: `/${string}`,
  init: ModuleRequest = {},
): Promise<T> {
  const response = await request(moduleId, path, init);
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/**
 * Calls an API route that answers with server-sent events, and yields the JSON in each one.
 * Leaving the loop early, or aborting `init.signal`, closes the connection.
 */
export async function* streamModule<T>(
  moduleId: string,
  path: `/${string}`,
  init: ModuleRequest = {},
): AsyncGenerator<T, void> {
  const response = await request(moduleId, path, init);
  if (!response.body) return;
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let waiting = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) return;
      const events = (waiting + value).split("\n\n");
      waiting = events.pop() ?? "";
      for (const event of events) {
        if (event.startsWith("data: ")) yield JSON.parse(event.slice("data: ".length)) as T;
      }
    }
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}
