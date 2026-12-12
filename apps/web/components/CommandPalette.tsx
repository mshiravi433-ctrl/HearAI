"use client";

/**
 * Global command palette (⌘K / Ctrl-K).
 *
 * Searches the real route table and the whole knowledge platform — it does not
 * invent results. Typing a clinical term runs `/search`, which spans diseases,
 * drugs, procedures, monographs, calculators, the knowledge graph and the
 * evidence registry. Each result carries its own collection label, so the
 * palette can say whether a hit is a drug page or a monograph rather than
 * presenting three identically-titled rows and leaving the user to guess.
 */

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "./LangProvider";
import { IconArrow, IconSearch } from "./Icons";

type Item = {
  id: string;
  title: string;
  subtitle: string;
  href: string;
  kind: string;
};

const ROUTES: { href: string; en: string; fa: string; group: string }[] = [
  { href: "/", en: "Dashboard", fa: "داشبورد", group: "workspace" },
  { href: "/brain", en: "Medical Brain", fa: "مغز پزشکی", group: "workspace" },
  { href: "/ai-doctor", en: "AI Doctor", fa: "دکتر هوشمند", group: "workspace" },
  { href: "/analyser", en: "Unified Analyser", fa: "تحلیل‌گر یکپارچه", group: "workspace" },
  { href: "/diseases", en: "Disease Atlas", fa: "اطلس بیماری‌ها", group: "knowledge" },
  { href: "/drugs", en: "Drug Library", fa: "بانک دارو", group: "knowledge" },
  { href: "/interactions", en: "Drug Interactions", fa: "تداخل دارویی", group: "knowledge" },
  { href: "/dermatology", en: "Dermatology", fa: "پوست", group: "knowledge" },
  { href: "/dermatology/dossier", en: "Disease dossier (7 sections)", fa: "پروندهٔ هفت‌بخشی بیماری", group: "knowledge" },
  { href: "/dermatology/case-solver", en: "Dermatology Case Solver", fa: "حل‌کنندهٔ مورد پوست", group: "knowledge" },
  { href: "/dermatology/sources", en: "Dermatology Data Sources", fa: "منابع داده پوست", group: "knowledge" },
  { href: "/procedures", en: "Procedures", fa: "عمل‌ها", group: "knowledge" },
  { href: "/monographs", en: "Monographs", fa: "جزوه‌ها", group: "knowledge" },
  { href: "/calculators", en: "Risk Calculators", fa: "محاسبه‌گرها", group: "knowledge" },
  { href: "/ecg", en: "ECG Reader", fa: "خوانش نوار قلب", group: "diagnostics" },
  { href: "/labs", en: "Lab Reader", fa: "خوانش آزمایش", group: "diagnostics" },
  { href: "/prescription", en: "Precision Prescription", fa: "نسخه دقیق", group: "diagnostics" },
  { href: "/anatomy", en: "3D Heart Atlas", fa: "اطلس سه‌بعدی", group: "diagnostics" },
  { href: "/patients", en: "Patient Records", fa: "پرونده بیماران", group: "records" },
  { href: "/education", en: "Education", fa: "آموزش", group: "records" },
  { href: "/status", en: "System Status", fa: "وضعیت سیستم", group: "records" },
];

export function CommandPalette() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [q, setQ] = useState("");
  const [items, setItems] = useState<Item[]>([]);
  const [active, setActive] = useState(0);
  const [searching, setSearching] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const listRef = useRef<HTMLUListElement>(null);

  // Route matches are instant and local.
  const localItems: Item[] = ROUTES.filter(
    (r) => !q || (fa ? r.fa : r.en).toLowerCase().includes(q.toLowerCase()) || r.href.includes(q.toLowerCase()),
  ).map((r) => ({
    id: `route:${r.href}`,
    title: fa ? r.fa : r.en,
    subtitle: r.href,
    href: r.href,
    kind: r.group,
  }));

  // Knowledge matches come from the real retriever.
  useEffect(() => {
    if (!open || q.trim().length < 2) {
      setItems([]);
      return;
    }
    let cancelled = false;
    setSearching(true);
    const t = setTimeout(() => {
      api
        .unifiedSearch(q, 30)
        .then((res) => {
          if (cancelled) return;
          const groups =
            (res.groups as {
              collection: string;
              label: { en: string; fa: string };
              items: {
                id: string;
                title_en: string;
                title_fa: string;
                subtitle_en: string;
                href: string;
              }[];
            }[]) ?? [];
          // Flatten the grouped response while keeping the collection name,
          // which is the part that tells the user where a hit will take them.
          setItems(
            groups.flatMap((group) =>
              group.items.slice(0, 4).map((item) => ({
                id: `${group.collection}:${item.id}`,
                title: lang === "fa" && item.title_fa ? item.title_fa : item.title_en,
                subtitle: `${group.label[lang === "fa" ? "fa" : "en"]}${
                  item.subtitle_en ? ` · ${item.subtitle_en}` : ""
                }`,
                href: item.href,
                kind: group.collection,
              })),
            ),
          );
        })
        .catch(() => !cancelled && setItems([]))
        .finally(() => !cancelled && setSearching(false));
    }, 220);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [q, lang, open]);

  const all = [...localItems, ...items];

  const go = useCallback(
    (href: string) => {
      setOpen(false);
      setQ("");
      router.push(href);
    },
    [router],
  );

  // Global shortcut.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (open) {
      setActive(0);
      setTimeout(() => inputRef.current?.focus(), 30);
    }
  }, [open]);

  useEffect(() => setActive(0), [q]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[80] flex items-start justify-center p-4 pt-[12vh]" role="dialog" aria-modal="true">
      <div className="absolute inset-0 animate-fade-in bg-ink-950/75 backdrop-blur-md" onClick={() => setOpen(false)} />

      <div className="glass relative w-full max-w-xl animate-scale-in overflow-hidden shadow-float">
        <div className="flex items-center gap-2.5 border-b px-4 py-3" style={{ borderColor: "var(--glass-border)" }}>
          <IconSearch className="h-4 w-4 shrink-0 text-slate-500" />
          <input
            ref={inputRef}
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") setOpen(false);
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setActive((i) => Math.min(i + 1, all.length - 1));
              }
              if (e.key === "ArrowUp") {
                e.preventDefault();
                setActive((i) => Math.max(i - 1, 0));
              }
              if (e.key === "Enter" && all[active]) {
                e.preventDefault();
                go(all[active].href);
              }
            }}
            placeholder={fa ? "جست‌وجوی صفحه، بیماری، دارو…" : "Search pages, diseases, drugs…"}
            className="w-full bg-transparent text-[13.5px] text-slate-100 outline-none placeholder:text-slate-600"
            aria-label={fa ? "جست‌وجوی فرمان" : "Command search"}
          />
          <kbd className="hidden shrink-0 rounded border px-1.5 py-0.5 font-mono text-[10px] text-slate-500 sm:block"
            style={{ borderColor: "var(--glass-border)" }}>
            ESC
          </kbd>
        </div>

        <ul ref={listRef} className="max-h-[52vh] overflow-y-auto p-1.5 scrollbar-thin" role="listbox">
          {all.length === 0 && (
            <li className="px-3 py-6 text-center text-[12px] text-slate-500">
              {searching
                ? fa
                  ? "در حال جست‌وجو…"
                  : "Searching…"
                : fa
                  ? "نتیجه‌ای نیست."
                  : "No results."}
            </li>
          )}
          {all.map((it, i) => (
            <li key={it.id} role="option" aria-selected={i === active}>
              <button
                onMouseEnter={() => setActive(i)}
                onClick={() => go(it.href)}
                className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-start transition ${
                  i === active ? "bg-white/[0.08]" : ""
                }`}
              >
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[12.5px] text-slate-200">{it.title}</span>
                  <span className="block truncate font-mono text-[9.5px] uppercase tracking-wide text-slate-600">
                    {it.kind} · {it.subtitle}
                  </span>
                </span>
                <IconArrow className="h-3 w-3 shrink-0 text-slate-600" />
              </button>
            </li>
          ))}
        </ul>

        <div className="flex items-center justify-between border-t px-3 py-2" style={{ borderColor: "var(--glass-border)" }}>
          <span className="text-[10px] text-slate-600">
            {fa ? "↑↓ حرکت · Enter باز کردن" : "↑↓ navigate · Enter open"}
          </span>
          <span className="font-mono text-[10px] text-slate-600">CardioAI</span>
        </div>
      </div>
    </div>
  );
}
