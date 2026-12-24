import { useCallback, useEffect, useState, type RefObject } from "react";

import { getModel, type ModelState } from "./api";

const RETRY_MS = 3000;

/**
 * The connected model. It is changed on another page while this one stays open, so it is read
 * again whenever this page is shown, and regularly while it cannot be used.
 */
export function useModel(page: RefObject<HTMLElement | null>) {
  const [model, setModel] = useState<ModelState | null>(null);

  const refresh = useCallback(() => {
    getModel().then(setModel, () => undefined);
  }, []);

  useEffect(() => {
    if (!page.current) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) refresh();
    });
    observer.observe(page.current);
    window.addEventListener("focus", refresh);
    return () => {
      observer.disconnect();
      window.removeEventListener("focus", refresh);
    };
  }, [page, refresh]);

  const usable = model !== null && model.problem === null;
  useEffect(() => {
    if (usable) return;
    const timer = setInterval(refresh, RETRY_MS);
    return () => {
      clearInterval(timer);
    };
  }, [usable, refresh]);

  return model;
}
