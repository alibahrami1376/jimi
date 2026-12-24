import { cn } from "@jimi/ui";
import { X } from "lucide-react";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";
import { useTranslation } from "react-i18next";

import type { ShellPage } from "./pages";

export const tabId = (id: string) => `tab-${id}`;
export const panelId = (id: string) => `panel-${id}`;

interface TabBarProps {
  pages: ShellPage[];
  active: string;
  onOpen: (id: string) => void;
  onClose: (id: string) => void;
  onMove: (id: string, to: number) => void;
}

/** Follows the ARIA tabs pattern: one Tab stop, and arrow keys move between tabs. */
export function TabBar({ pages, active, onOpen, onClose, onMove }: TabBarProps) {
  const { t, i18n } = useTranslation();
  const list = useRef<HTMLDivElement>(null);
  const refocus = useRef(false);
  const [dragged, setDragged] = useState<string | null>(null);

  // Focus inside the tab bar follows the active tab. It is lost when that tab moves or closes.
  useEffect(() => {
    const tab = list.current?.querySelector<HTMLElement>('[aria-selected="true"]');
    tab?.scrollIntoView({ block: "nearest", inline: "nearest" });
    if (refocus.current || list.current?.contains(document.activeElement)) tab?.focus();
    refocus.current = false;
  }, [active, pages]);

  function onKeyDown(event: KeyboardEvent) {
    const index = pages.findIndex((page) => page.id === active);
    const forward = i18n.dir() === "rtl" ? "ArrowLeft" : "ArrowRight";
    const isArrow = event.key === "ArrowLeft" || event.key === "ArrowRight";
    const step = event.key === forward ? 1 : -1;

    if (isArrow && event.ctrlKey && event.shiftKey) {
      const to = index + step;
      if (to >= 0 && to < pages.length) {
        refocus.current = true;
        onMove(active, to);
      }
    } else if (event.ctrlKey || event.altKey || event.metaKey || event.shiftKey) {
      return;
    } else if (isArrow || event.key === "Home" || event.key === "End") {
      const target = isArrow
        ? (index + step + pages.length) % pages.length
        : event.key === "Home"
          ? 0
          : pages.length - 1;
      const page = pages[target];
      if (page) onOpen(page.id);
    } else if (event.key === "Delete") {
      refocus.current = true;
      onClose(active);
    } else {
      return;
    }
    event.preventDefault();
  }

  return (
    <div className="shrink-0 border-b bg-card">
      <p id="tabs-hint" hidden>
        {t("tabs.hint")}
      </p>
      <div
        ref={list}
        role="tablist"
        aria-label={t("tabs.label")}
        aria-describedby="tabs-hint"
        onKeyDown={onKeyDown}
        className="flex gap-1 overflow-x-auto px-2 pt-2"
      >
        {pages.map(({ id, label, icon: Icon }, index) => (
          <div
            key={id}
            role="presentation"
            draggable
            onDragStart={(event) => {
              event.dataTransfer.effectAllowed = "move";
              event.dataTransfer.setData("text/plain", label);
              setDragged(id);
            }}
            onDragOver={(event) => {
              if (dragged !== null) event.preventDefault();
            }}
            onDrop={(event) => {
              event.preventDefault();
              if (dragged !== null) onMove(dragged, index);
            }}
            onDragEnd={() => {
              setDragged(null);
            }}
            className={cn(
              "group flex h-9 max-w-52 shrink-0 items-center rounded-t-md border border-b-0 border-transparent text-muted-foreground hover:bg-muted",
              id === active && "border-border bg-background text-foreground hover:bg-background",
              id === dragged && "opacity-60",
            )}
          >
            <button
              type="button"
              role="tab"
              id={tabId(id)}
              aria-selected={id === active}
              aria-controls={panelId(id)}
              tabIndex={id === active ? 0 : -1}
              onClick={() => {
                onOpen(id);
              }}
              onAuxClick={(event) => {
                if (event.button === 1) onClose(id);
              }}
              className="flex h-full min-w-0 items-center gap-2 rounded-md ps-3 pe-1 -outline-offset-2"
            >
              <Icon aria-hidden className="size-4 shrink-0" />
              <span className="truncate">{label}</span>
            </button>
            {/* For the mouse. A tablist may hold only tabs, and the keyboard has Delete. */}
            <button
              type="button"
              aria-hidden
              tabIndex={-1}
              data-close={id}
              onClick={() => {
                onClose(id);
              }}
              className="me-1 flex size-6 shrink-0 items-center justify-center rounded hover:bg-border"
            >
              <X className="size-3.5" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
