import { createContext } from "react";

/** Opens a page of the shell by its id, and hands `target` to it. */
export const OpenAnyPageContext = createContext<(id: string, target?: string) => void>(
  () => undefined,
);

export const modulePageId = (moduleId: string) => `module:${moduleId}`;
