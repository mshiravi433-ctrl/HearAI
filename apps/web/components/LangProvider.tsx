"use client";

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { dict, type Dict, type Lang } from "@/lib/i18n";

type Ctx = {
  lang: Lang;
  setLang: (l: Lang) => void;
  t: Dict;
  dir: "ltr" | "rtl";
};

const LangContext = createContext<Ctx | null>(null);
const STORAGE_KEY = "cardioai.lang";

export function LangProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>("fa");

  useEffect(() => {
    const stored = window.localStorage.getItem(STORAGE_KEY) as Lang | null;
    if (stored === "fa" || stored === "en") setLangState(stored);
  }, []);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "fa" ? "rtl" : "ltr";
  }, [lang]);

  const value = useMemo<Ctx>(
    () => ({
      lang,
      dir: lang === "fa" ? "rtl" : "ltr",
      t: dict[lang] as unknown as Dict,
      setLang: (l: Lang) => {
        window.localStorage.setItem(STORAGE_KEY, l);
        setLangState(l);
      },
    }),
    [lang],
  );

  return <LangContext.Provider value={value}>{children}</LangContext.Provider>;
}

export function useLang(): Ctx {
  const ctx = useContext(LangContext);
  if (!ctx) throw new Error("useLang must be used inside <LangProvider>");
  return ctx;
}

/** Pick the field for the active language, falling back to the other language. */
export function pick(record: Record<string, unknown> | undefined | null, base: string, lang: Lang): string {
  if (!record) return "";
  const primary = record[`${base}_${lang}`];
  if (typeof primary === "string" && primary) return primary;
  const other = lang === "fa" ? "en" : "fa";
  const secondary = record[`${base}_${other}`];
  return typeof secondary === "string" ? secondary : "";
}

export function localise(items: { en?: string; fa?: string; key?: boolean }[] | string[] | undefined, lang: Lang): string[] {
  if (!items) return [];
  return items
    .map((item) => {
      if (typeof item === "string") return item;
      return item[lang] ?? item.en ?? item.fa ?? "";
    })
    .filter(Boolean);
}
