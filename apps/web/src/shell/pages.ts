import type { ComponentType } from "react";

/** Something that can be opened in a tab: a page of the shell or of a module. */
export interface ShellPage {
  id: string;
  path: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  Content: ComponentType;
}
