import { cn } from "@jimi/ui";
import type { MouseEvent } from "react";
import { useTranslation } from "react-i18next";

import type { ShellPage } from "./pages";

interface SidebarProps {
  pages: ShellPage[];
  active: string;
  onOpen: (id: string) => void;
}

export function Sidebar({ pages, active, onOpen }: SidebarProps) {
  const { t } = useTranslation();

  function open(event: MouseEvent, id: string) {
    // Leave "open in a new window" and the like to the browser.
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    onOpen(id);
  }

  return (
    <nav
      aria-label={t("nav.label")}
      className="flex w-14 shrink-0 flex-col gap-1 overflow-y-auto border-e bg-card p-2 md:w-56 md:p-3"
    >
      <p aria-hidden className="mb-3 hidden px-3 pt-1 text-heading font-bold text-primary md:block">
        {t("app.title")}
      </p>
      {pages.map(({ id, path, label, icon: Icon }) => (
        <a
          key={id}
          href={path}
          title={label}
          aria-current={id === active ? "page" : undefined}
          onClick={(event) => {
            open(event, id);
          }}
          className={cn(
            "flex h-10 shrink-0 items-center gap-3 rounded-md px-2.5 hover:bg-muted md:px-3",
            id === active && "bg-accent font-medium text-accent-foreground hover:bg-accent",
          )}
        >
          <Icon aria-hidden className="size-5 shrink-0" />
          <span className="truncate max-md:sr-only">{label}</span>
        </a>
      ))}
    </nav>
  );
}
