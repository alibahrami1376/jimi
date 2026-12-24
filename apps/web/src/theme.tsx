import {
  createContext,
  use,
  useEffect,
  useRef,
  useState,
  useSyncExternalStore,
  type ReactNode,
} from "react";

import { getSettings, putSettings, type Theme } from "./api";
import { readStored, writeStored } from "./storage";

// index.html reads the same key before the first paint.
const KEY = "jimi.theme";

const isTheme = (value: unknown): value is Theme =>
  value === "light" || value === "dark" || value === "system";

function subscribeToSystem(onChange: () => void) {
  const query = matchMedia("(prefers-color-scheme: dark)");
  query.addEventListener("change", onChange);
  return () => {
    query.removeEventListener("change", onChange);
  };
}

const systemIsDark = () => matchMedia("(prefers-color-scheme: dark)").matches;

interface ThemeState {
  theme: Theme;
  setTheme: (theme: Theme) => void;
  saveFailed: boolean;
}

const ThemeContext = createContext<ThemeState | null>(null);

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setLocal] = useState<Theme>(() => {
    const stored = readStored(KEY);
    return isTheme(stored) ? stored : "system";
  });
  const [saveFailed, setSaveFailed] = useState(false);
  const changedHere = useRef(false);
  const systemDark = useSyncExternalStore(subscribeToSystem, systemIsDark);
  const dark = theme === "dark" || (theme === "system" && systemDark);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    writeStored(KEY, theme);
  }, [dark, theme]);

  // The server's value wins over this browser's copy, unless the user was faster.
  useEffect(() => {
    getSettings().then(
      (settings) => {
        if (!changedHere.current && isTheme(settings.theme)) setLocal(settings.theme);
      },
      () => undefined, // Offline: keep the local copy.
    );
  }, []);

  function setTheme(next: Theme) {
    changedHere.current = true;
    setLocal(next);
    putSettings({ theme: next }).then(
      () => {
        setSaveFailed(false);
      },
      () => {
        setSaveFailed(true);
      },
    );
  }

  return <ThemeContext value={{ theme, setTheme, saveFailed }}>{children}</ThemeContext>;
}

export function useTheme(): ThemeState {
  const state = use(ThemeContext);
  if (!state) throw new Error("useTheme needs a ThemeProvider");
  return state;
}
