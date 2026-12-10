"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

export type Theme = "dark" | "light";

type Ctx = {
  theme: Theme;
  setTheme: (t: Theme) => void;
  toggle: () => void;
};

const ThemeContext = createContext<Ctx | null>(null);
const STORAGE_KEY = "cardioai.theme";

/**
 * Theme persists in localStorage and is applied to `<html data-theme>`.
 *
 * The initial read happens in a layout effect that runs before paint on the
 * client. Because the app is statically exported, a no-JS visitor gets the
 * `dark` default declared on `<html>` in layout.tsx — never an unstyled frame.
 */
export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<Theme>("dark");

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY) as Theme | null;
    if (stored === "dark" || stored === "light") {
      setThemeState(stored);
      document.documentElement.dataset.theme = stored;
      return;
    }
    // Respect the OS preference on first visit only.
    if (window.matchMedia?.("(prefers-color-scheme: light)").matches) {
      setThemeState("light");
      document.documentElement.dataset.theme = "light";
    }
  }, []);

  const setTheme = useCallback((t: Theme) => {
    window.localStorage.setItem(STORAGE_KEY, t);
    document.documentElement.dataset.theme = t;
    setThemeState(t);
  }, []);

  const toggle = useCallback(() => {
    setTheme(theme === "dark" ? "light" : "dark");
  }, [setTheme, theme]);

  const value = useMemo(() => ({ theme, setTheme, toggle }), [theme, setTheme, toggle]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export function useTheme(): Ctx {
  const ctx = useContext(ThemeContext);
  if (!ctx) throw new Error("useTheme must be used inside <ThemeProvider>");
  return ctx;
}

/**
 * Inline script that applies the stored theme before first paint, preventing a
 * flash of the wrong theme on reload. Rendered in <head> by layout.tsx.
 */
export const THEME_SCRIPT = `(function(){try{var t=localStorage.getItem("cardioai.theme");if(t!=="light"&&t!=="dark"){t=window.matchMedia&&window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";}document.documentElement.dataset.theme=t;}catch(e){document.documentElement.dataset.theme="dark";}})();`;
