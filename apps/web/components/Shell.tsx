"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState, type ReactElement } from "react";
import { Brand } from "./Brand";
import { useLang } from "./LangProvider";
import { useTheme } from "./ThemeProvider";
import { CommandPalette } from "./CommandPalette";
import { api } from "@/lib/api";
import {
  IconActivity,
  IconBook,
  IconBrain,
  IconCalc,
  IconChevron,
  IconCube,
  IconFlask,
  IconGlobe,
  IconGrad,
  IconHeart,
  IconMenu,
  IconMoon,
  IconPill,
  IconPulse,
  IconSearch,
  IconShield,
  IconSun,
  IconSwap,
  IconUsers,
  IconX,
  IconTrend,
  IconNetwork,
  IconEvidence,
} from "./Icons";

type NavItem = {
  href: string;
  key: "chat" | "dashboard" | "catalogue" | "pharmacology" | "aiDoctor" | "brain" | "analyser" | "labs" | "anatomy" | "diseases" | "drugs" | "interactions" | "ecg" | "calculators" | "prescription" | "procedures" | "patients" | "education" | "monographs" | "graph" | "evidence" | "reasoning" | "validation" | "models" | "interop" | "simulation" | "cases" | "governance" | "research";
  Icon: (p: { className?: string }) => ReactElement;
};

/** Grouped navigation — 17 flat links is a menu; groups are a system. */
const NAV_GROUPS: {
  id: string;
  en: string;
  fa: string;
  /** Rendered collapsed by default. Every route stays reachable. */
  collapsed?: boolean;
  items: NavItem[];
}[] = [
  {
    id: "workspace",
    en: "Workspace",
    fa: "میزکار",
    items: [
      { href: "/chat", key: "chat", Icon: IconPulse },
      { href: "/", key: "dashboard", Icon: IconActivity },
    ],
  },
  {
    id: "diagnostics",
    en: "Diagnostics",
    fa: "تشخیص",
    items: [
      { href: "/ecg", key: "ecg", Icon: IconActivity },
      { href: "/labs", key: "labs", Icon: IconFlask },
      { href: "/anatomy", key: "anatomy", Icon: IconCube },
      { href: "/prescription", key: "prescription", Icon: IconShield },
    ],
  },
  {
    id: "knowledge",
    en: "Knowledge",
    fa: "دانش",
    items: [
      // First, because it is the widest door: 12,246 codes and 1,896 substances
      // against the nineteen written records below it.
      { href: "/catalogue", key: "catalogue", Icon: IconSearch },
      { href: "/diseases", key: "diseases", Icon: IconHeart },
      { href: "/drugs", key: "drugs", Icon: IconPill },
      { href: "/interactions", key: "interactions", Icon: IconSwap },
      { href: "/calculators", key: "calculators", Icon: IconCalc },
      { href: "/evidence", key: "evidence", Icon: IconEvidence },
      { href: "/graph", key: "graph", Icon: IconNetwork },
      { href: "/cases", key: "cases", Icon: IconBook },
    ],
  },
  // Everything below is still reachable at its old address. It sits in one
  // collapsed group because the product is now the chat: a physician should not
  // have to scan twenty tools before asking a question, and nothing here is a
  // better starting point than the composer.
  {
    id: "more",
    en: "Tools & system",
    fa: "ابزارها و سامانه",
    collapsed: true,
    items: [
      { href: "/patients", key: "patients", Icon: IconUsers },
      { href: "/education", key: "education", Icon: IconGrad },
      { href: "/brain", key: "brain", Icon: IconBrain },
      { href: "/ai-doctor", key: "aiDoctor", Icon: IconBrain },
      { href: "/analyser", key: "analyser", Icon: IconActivity },
      { href: "/procedures", key: "procedures", Icon: IconCube },
      { href: "/monographs", key: "monographs", Icon: IconBook },
      { href: "/reasoning", key: "reasoning", Icon: IconBrain },
      { href: "/validation", key: "validation", Icon: IconShield },
      { href: "/models", key: "models", Icon: IconTrend },
      { href: "/interop", key: "interop", Icon: IconSwap },
      { href: "/simulation", key: "simulation", Icon: IconCube },
      { href: "/governance", key: "governance", Icon: IconShield },
      { href: "/research", key: "research", Icon: IconSearch },
      { href: "/pharmacology", key: "pharmacology", Icon: IconTrend },
    ],
  },
];

/** The bottom bar is the four things a phone user actually needs. */


const bottomNav = [
  { href: "/chat", key: "chat" as const, Icon: IconPulse },
  { href: "/diseases", key: "diseases" as const, Icon: IconHeart },
  { href: "/drugs", key: "drugs" as const, Icon: IconPill },
  { href: "/ecg", key: "ecg" as const, Icon: IconActivity },
];

type Health = { status: string; knowledge_base?: Record<string, number> };

export function Shell({ children }: { children: React.ReactNode }) {
  const { t, lang, setLang } = useLang();
  const { theme, toggle } = useTheme();
  const pathname = usePathname();
  const fa = lang === "fa";
  const [open, setOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set());
  const [health, setHealth] = useState<Health | null>(null);
  const [healthState, setHealthState] = useState<"loading" | "up" | "down">("loading");

  useEffect(() => setOpen(false), [pathname]);

  // Real system status in the sidebar — not a decorative green dot.
  useEffect(() => {
    let cancelled = false;
    api
      .health()
      .then((r) => {
        if (cancelled) return;
        setHealth(r as Health);
        setHealthState("up");
      })
      .catch(() => !cancelled && setHealthState("down"));
    return () => {
      cancelled = true;
    };
  }, [pathname]);

  useEffect(() => {
    const stored = window.localStorage.getItem("cardioai.sidebar");
    if (stored === "collapsed") setCollapsed(true);
  }, []);

  const toggleCollapsed = useCallback(() => {
    setCollapsed((c) => {
      window.localStorage.setItem("cardioai.sidebar", c ? "expanded" : "collapsed");
      return !c;
    });
  }, []);

  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  const nav = (compact: boolean) => (
    <nav className="space-y-4" aria-label={fa ? "ناوبری اصلی" : "Main navigation"}>
      {NAV_GROUPS.map((g) => {
        // Groups flagged `collapsed` open on demand. The group holding the
        // current page is always forced open, so a deep link is never hidden.
        const holdsActive = g.items.some((i) => isActive(i.href));
        const open = !g.collapsed || holdsActive || expandedGroups.has(g.id);
        return (
        <div key={g.id}>
          {!compact && (
            g.collapsed ? (
              <button
                onClick={() =>
                  setExpandedGroups((prev) => {
                    const next = new Set(prev);
                    if (next.has(g.id)) next.delete(g.id);
                    else next.add(g.id);
                    return next;
                  })
                }
                aria-expanded={open}
                className="mb-1.5 flex w-full items-center gap-1 px-2.5 text-[9.5px] font-semibold uppercase tracking-[0.16em] text-slate-600 hover:text-slate-400"
              >
                {fa ? g.fa : g.en}
                <span className={`transition-transform ${open ? "rotate-90" : ""}`}>›</span>
              </button>
            ) : (
              <p className="mb-1.5 px-2.5 text-[9.5px] font-semibold uppercase tracking-[0.16em] text-slate-600">
                {fa ? g.fa : g.en}
              </p>
            )
          )}
          <ul className={`space-y-0.5 ${open ? "" : "hidden"}`}>
            {g.items.map(({ href, key, Icon }) => {
              const active = isActive(href);
              return (
                <li key={href}>
                  <Link
                    href={href}
                    title={compact ? t.nav[key] : undefined}
                    aria-current={active ? "page" : undefined}
                    className={`group relative flex items-center gap-2.5 rounded-xl text-[13px] font-medium transition-all duration-200 ${
                      compact ? "justify-center px-2 py-2.5" : "px-2.5 py-2"
                    } ${
                      active
                        ? "text-white"
                        : "text-slate-400 hover:bg-white/[0.045] hover:text-slate-100"
                    }`}
                    style={
                      active
                        ? {
                            background: "linear-gradient(90deg, rgba(34,211,238,.16), rgba(45,212,191,.06))",
                            boxShadow: "inset 0 0 0 1px rgba(34,211,238,.22)",
                          }
                        : undefined
                    }
                  >
                    {active && (
                      <span
                        className="absolute inset-y-1.5 start-0 w-[2.5px] rounded-full"
                        style={{ background: "linear-gradient(180deg,#22d3ee,#2dd4bf)" }}
                      />
                    )}
                    <Icon
                      className={`h-[17px] w-[17px] shrink-0 transition ${
                        active ? "text-brand-cyan" : "text-slate-500 group-hover:text-slate-300"
                      }`}
                    />
                    {!compact && <span className="truncate">{t.nav[key]}</span>}
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
        );
      })}

      <a
        href="/api/docs"
        target="_blank"
        rel="noreferrer"
        title={compact ? t.nav.docs : undefined}
        className={`flex items-center gap-2.5 rounded-xl text-[13px] font-medium text-slate-500 transition hover:bg-white/[0.04] hover:text-slate-300 ${
          compact ? "justify-center px-2 py-2.5" : "px-2.5 py-2"
        }`}
      >
        <IconBook className="h-[17px] w-[17px] shrink-0" />
        {!compact && t.nav.docs}
      </a>
    </nav>
  );

  const statusChip = (
    <div className="flex items-center gap-2">
      <span
        className="h-1.5 w-1.5 shrink-0 rounded-full"
        style={{
          background: healthState === "up" ? "#12b886" : healthState === "down" ? "#f2594b" : "#7c8ba3",
        }}
      />
      <span className="truncate text-[10px] text-slate-500">
        {healthState === "up"
          ? fa
            ? `سیستم فعال · ${health?.knowledge_base?.drugs ?? 0} دارو`
            : `Online · ${health?.knowledge_base?.drugs ?? 0} drugs`
          : healthState === "down"
            ? fa
              ? "API در دسترس نیست"
              : "API offline"
            : fa
              ? "بررسی وضعیت…"
              : "Checking…"}
      </span>
    </div>
  );

  return (
    <div className="relative min-h-dvh">
      {/* ---------------------------------------------------- desktop sidebar */}
      <aside
        className={`fixed inset-y-0 start-0 z-40 hidden flex-col border-e px-3 py-4 transition-[width] duration-300 ease-smooth lg:flex ${
          collapsed ? "w-[76px]" : "w-64"
        }`}
        style={{
          borderColor: "var(--glass-border)",
          background: "var(--glass-fill)",
          backdropFilter: "blur(24px) saturate(160%)",
          WebkitBackdropFilter: "blur(24px) saturate(160%)",
        }}
      >
        <div className={`flex items-center ${collapsed ? "justify-center" : "justify-between"} gap-2 px-1.5`}>
          <Brand compact={collapsed} />
          {!collapsed && (
            <button
              onClick={toggleCollapsed}
              className="rounded-lg p-1.5 text-slate-500 transition hover:bg-white/5 hover:text-slate-200"
              aria-label={fa ? "جمع کردن نوار" : "Collapse sidebar"}
            >
              <IconChevron className="h-4 w-4 rotate-180 flip-rtl" />
            </button>
          )}
        </div>

        {collapsed && (
          <button
            onClick={toggleCollapsed}
            className="mx-auto mt-3 rounded-lg p-1.5 text-slate-500 transition hover:bg-white/5 hover:text-slate-200"
            aria-label={fa ? "باز کردن نوار" : "Expand sidebar"}
          >
            <IconChevron className="h-4 w-4 flip-rtl" />
          </button>
        )}

        <div className="mt-6 flex-1 overflow-y-auto scrollbar-thin">{nav(collapsed)}</div>

        <div className="mt-3 space-y-2">
          {!collapsed && (
            <div
              className="rounded-xl border p-2.5"
              style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}
            >
              {statusChip}
            </div>
          )}
          <div className={`flex gap-1.5 ${collapsed ? "flex-col items-center" : ""}`}>
            <button
              onClick={() => setLang(lang === "fa" ? "en" : "fa")}
              className="chip flex-1 justify-center"
              aria-label={t.language}
            >
              <IconGlobe className="h-3.5 w-3.5" />
              {!collapsed && (fa ? "EN" : "فا")}
            </button>
            <button
              onClick={toggle}
              className="chip justify-center"
              aria-label={theme === "dark" ? (fa ? "حالت روشن" : "Light mode") : fa ? "حالت تاریک" : "Dark mode"}
            >
              {theme === "dark" ? <IconSun className="h-3.5 w-3.5" /> : <IconMoon className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>
      </aside>

      {/* ---------------------------------------------------- desktop top bar */}
      <div className={`transition-[padding] duration-300 ease-smooth ${collapsed ? "lg:ps-[76px]" : "lg:ps-64"}`}>
        <header
          className="sticky top-0 z-30 hidden items-center gap-3 border-b px-6 py-2.5 lg:flex"
          style={{
            borderColor: "var(--glass-border)",
            background: "var(--glass-fill)",
            backdropFilter: "blur(20px) saturate(160%)",
            WebkitBackdropFilter: "blur(20px) saturate(160%)",
          }}
        >
          <button
            onClick={() => window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true }))}
            className="flex w-72 items-center gap-2 rounded-xl border px-3 py-2 text-[12px] text-slate-500 transition hover:border-brand-cyan/30 hover:text-slate-300"
            style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}
          >
            <IconSearch className="h-3.5 w-3.5" />
            <span className="flex-1 text-start">{fa ? "جست‌وجو…" : "Search…"}</span>
            <kbd className="rounded border px-1 font-mono text-[9.5px]" style={{ borderColor: "var(--glass-border-strong)" }}>
              ⌘K
            </kbd>
          </button>

          <div className="ms-auto flex items-center gap-2">
            <Link
              href="/brain"
              className="flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-[12px] font-medium text-ink-950 transition hover:brightness-110"
              style={{ background: "linear-gradient(135deg,#22d3ee,#12b886)" }}
            >
              <IconBrain className="h-3.5 w-3.5" />
              {fa ? "مغز پزشکی" : "Medical Brain"}
            </Link>
            <a href="/api/docs" target="_blank" rel="noreferrer" className="chip">
              OpenAPI
            </a>
          </div>
        </header>

        {/* ------------------------------------------------------- mobile bar */}
        <header
          className="sticky top-0 z-40 flex items-center justify-between gap-2 border-b px-3 py-2.5 lg:hidden"
          style={{
            borderColor: "var(--glass-border)",
            background: "var(--glass-fill-strong)",
            backdropFilter: "blur(20px) saturate(160%)",
            WebkitBackdropFilter: "blur(20px) saturate(160%)",
          }}
        >
          <Brand compact />
          <div className="flex items-center gap-1.5">
            <button
              onClick={() => window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true }))}
              className="rounded-lg p-2 text-slate-400"
              aria-label={fa ? "جست‌وجو" : "Search"}
            >
              <IconSearch className="h-[18px] w-[18px]" />
            </button>
            <button onClick={toggle} className="rounded-lg p-2 text-slate-400" aria-label={fa ? "تغییر تم" : "Toggle theme"}>
              {theme === "dark" ? <IconSun className="h-[18px] w-[18px]" /> : <IconMoon className="h-[18px] w-[18px]" />}
            </button>
            <button
              onClick={() => setLang(lang === "fa" ? "en" : "fa")}
              className="rounded-lg px-2 py-1.5 text-[11px] font-semibold text-slate-400"
              aria-label={t.language}
            >
              {fa ? "EN" : "فا"}
            </button>
            <button onClick={() => setOpen(true)} className="rounded-lg p-2 text-slate-300" aria-label="Menu">
              <IconMenu className="h-[18px] w-[18px]" />
            </button>
          </div>
        </header>

        <main className="relative z-10 mx-auto w-full max-w-[1400px] px-4 pb-28 pt-5 sm:px-6 lg:px-8 lg:pb-14 lg:pt-7">
          {children}
        </main>
      </div>

      {/* ------------------------------------------------------- mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-[60] lg:hidden">
          <div className="absolute inset-0 animate-fade-in bg-ink-950/80 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div
            className="absolute inset-y-0 start-0 w-[85vw] max-w-[320px] animate-slide-in-start overflow-y-auto p-4 scrollbar-thin"
            style={{ background: "var(--ink-900)", borderInlineEnd: "1px solid var(--glass-border)" }}
          >
            <div className="mb-5 flex items-center justify-between">
              <Brand />
              <button onClick={() => setOpen(false)} className="rounded-lg p-2 text-slate-400" aria-label="Close">
                <IconX />
              </button>
            </div>
            {nav(false)}
            <div className="mt-4 rounded-xl border p-2.5" style={{ borderColor: "var(--glass-border)" }}>
              {statusChip}
            </div>
          </div>
        </div>
      )}

      {/* --------------------------------------------------- mobile bottom nav */}
      <nav
        className="fixed inset-x-0 bottom-0 z-40 border-t px-1 pb-[max(0.4rem,env(safe-area-inset-bottom))] pt-1 lg:hidden"
        style={{
          borderColor: "var(--glass-border)",
          background: "var(--glass-fill-strong)",
          backdropFilter: "blur(20px) saturate(160%)",
          WebkitBackdropFilter: "blur(20px) saturate(160%)",
        }}
        aria-label={fa ? "ناوبری پایین" : "Bottom navigation"}
      >
        <div className="grid grid-cols-5">
          {bottomNav.map(({ href, key, Icon }) => {
            const active = isActive(href);
            return (
              <Link
                key={href}
                href={href}
                className="relative flex min-h-[52px] flex-col items-center justify-center gap-0.5"
                aria-current={active ? "page" : undefined}
              >
                {active && (
                  <span
                    className="absolute top-0 h-[2px] w-8 rounded-full"
                    style={{ background: "linear-gradient(90deg,#22d3ee,#2dd4bf)" }}
                  />
                )}
                <Icon className={`h-[19px] w-[19px] ${active ? "text-brand-cyan" : "text-slate-500"}`} />
                <span className={`text-[9.5px] ${active ? "font-semibold text-brand-cyan" : "text-slate-500"}`}>
                  {t.nav[key]}
                </span>
              </Link>
            );
          })}
        </div>
      </nav>

      <CommandPalette />
    </div>
  );
}
