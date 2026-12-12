"use client";

/**
 * The shell: a slim rail, and a menu that takes the whole screen.
 *
 * The previous shell was a 30-item sidebar in six collapsible groups. It was
 * accurate — every one of those pages exists — and it was the wrong shape for
 * this product. The product is one thing: a conversation. A permanent list of
 * thirty destinations around it says the app is a dashboard you visit, and it
 * puts fifteen clinical tools between the reader and the box they type in.
 *
 * So the rail holds only what a conversation needs — a new one, the history, and
 * the way into the menu — and the menu holds four doors:
 *
 *     آزمایشگاه · منابع · کتابخانه · تنظیمات
 *
 * Four is not a compromise; it is what the reader asked for, and each one is a
 * subject rather than a single page:
 *
 *   آزمایشگاه (labs)     — the lab workspace and the ECG reader: what was measured
 *   منابع   (resources)  — evidence, reasoning, cases, validation: what it rests on
 *   کتابخانه (library)   — the ICD-10 and ATC catalogue, drugs, calculators: what is indexed
 *   تنظیمات (settings)   — language, theme, storage
 *
 * Nothing was deleted. The other pages still exist and are still reachable: the
 * landing page has its map, ⌘K searches everything by name, and the four
 * subjects list their members explicitly. Removing the sidebar was a decision
 * about the shape of the app, not about the size of it — and hiding a page by
 * accident would be a data-loss bug wearing a redesign costume.
 */

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useCallback, useEffect, useState, type ReactElement } from "react";
import { useLang } from "./LangProvider";
import { useTheme } from "./ThemeProvider";
import { CommandPalette } from "./CommandPalette";
import {
  IconActivity,
  IconBook,
  IconChevron,
  IconEvidence,
  IconFlask,
  IconHeart,
  IconMenu,
  IconMoon,
  IconPulse,
  IconSearch,
  IconShield,
  IconSun,
  IconX,
} from "./Icons";

type Subject = {
  href: string;
  key: "labs" | "resources" | "library" | "dermatology" | "settings";
  fa: string;
  en: string;
  hintFa: string;
  hintEn: string;
  Icon: (p: { className?: string }) => ReactElement;
  /** The pages that live under this door. Every one is reachable and named. */
  members: { href: string; fa: string; en: string }[];
};

const SUBJECTS: Subject[] = [
  {
    href: "/labs",
    key: "labs",
    fa: "آزمایشگاه",
    en: "Laboratory",
    hintFa: "نتیجهٔ آزمایش و نوار قلب — چیزی که اندازه گرفته شده",
    hintEn: "Lab results and ECGs — what was measured",
    Icon: IconFlask,
    members: [
      { href: "/labs", fa: "آزمایش‌ها", en: "Lab results" },
      { href: "/ecg", fa: "نوار قلب", en: "ECG" },
      { href: "/pharmacology", fa: "داروشناسی", en: "Pharmacology" },
    ],
  },
  {
    href: "/evidence",
    key: "resources",
    fa: "منابع",
    en: "Sources",
    hintFa: "شواهد، استدلال و پرونده‌ها — چیزی که پاسخ بر آن استوار است",
    hintEn: "Evidence, reasoning and cases — what the answer rests on",
    Icon: IconEvidence,
    members: [
      { href: "/evidence", fa: "شواهد", en: "Evidence" },
      { href: "/reasoning", fa: "استدلال بالینی", en: "Reasoning" },
      { href: "/cases", fa: "پرونده‌ها", en: "Cases" },
      { href: "/validation", fa: "اعتبارسنجی", en: "Validation" },
      { href: "/governance", fa: "راهبری", en: "Governance" },
    ],
  },
  {
    href: "/catalogue",
    key: "library",
    fa: "کتابخانه",
    en: "Library",
    hintFa: "کدهای ICD-10، مواد ATC، داروها و محاسبه‌گرها — چیزی که نمایه شده",
    hintEn: "ICD-10 codes, ATC substances, drugs and calculators — what is indexed",
    Icon: IconBook,
    members: [
      { href: "/catalogue", fa: "نمایهٔ کامل", en: "Full catalogue" },
      { href: "/diseases", fa: "بیماری‌ها", en: "Diseases" },
      { href: "/drugs", fa: "داروها", en: "Drugs" },
      { href: "/interactions", fa: "تداخل دارویی", en: "Interactions" },
      { href: "/calculators", fa: "محاسبه‌گرها", en: "Calculators" },
      { href: "/monographs", fa: "تک‌نگاری‌ها", en: "Monographs" },
      { href: "/procedures", fa: "اقدامات", en: "Procedures" },
    ],
  },
  {
    href: "/dermatology",
    key: "dermatology",
    fa: "پوست",
    en: "Dermatology",
    hintFa: "پروفایل بیماری، پروتکل درمان، پروندهٔ دارو با ماتریس جمعیت، و حل‌کنندهٔ مورد",
    hintEn: "Disease profiles, treatment protocols, drug dossiers with population matrix, and case solver",
    Icon: IconHeart,
    members: [
      { href: "/dermatology", fa: "نمای کلی", en: "Overview" },
      // The seven-section answer, first in the list because it is the one a
      // clinician opens with a disease name already in mind.
      { href: "/dermatology/dossier", fa: "پروندهٔ هفت‌بخشی", en: "Seven-section dossier" },
      { href: "/dermatology/search", fa: "جست‌وجوی همگانی", en: "Universal search" },
      { href: "/dermatology/diseases", fa: "بیماری‌ها", en: "Diseases" },
      { href: "/dermatology/treatment", fa: "درمان", en: "Treatment" },
      { href: "/dermatology/medications", fa: "داروها", en: "Medications" },
      { href: "/dermatology/case-solver", fa: "حل‌کنندهٔ مورد", en: "Case solver" },
      { href: "/dermatology/research", fa: "پژوهش زنده", en: "Live research" },
      { href: "/dermatology/research-engine", fa: "موتور پژوهش", en: "Research engine" },
      { href: "/dermatology/profiles", fa: "پروفایل بیماری", en: "Disease profiles" },
      { href: "/dermatology/phytotherapy", fa: "گیاه‌درمانی", en: "Phytotherapy" },
      { href: "/dermatology/labs", fa: "موتور آزمایش", en: "Lab engine" },
      { href: "/dermatology/pathology", fa: "پاتولوژی و ترکیب", en: "Pathology" },
      { href: "/dermatology/image-intel", fa: "هوش تصویر", en: "Image intelligence" },
      { href: "/dermatology/decision", fa: "موتور تصمیم", en: "Decision engine" },
      { href: "/dermatology/safety", fa: "لایهٔ ایمنی", en: "Safety layer" },
      { href: "/dermatology/compare", fa: "مقایسه", en: "Compare" },
      { href: "/dermatology/reports", fa: "گزارش", en: "Reports" },
      { href: "/dermatology/sources", fa: "منابع داده", en: "Data sources" },
    ],
  },
  {
    // Its own group because it is *not* a dermatology page: it describes the
    // sources that serve all thirty specialties, and filing it under dermatology
    // would contradict the change that made it cross-specialty.
    href: "/providers",
    key: "resources",
    fa: "همهٔ تخصص‌ها",
    en: "All specialties",
    hintFa: "ثبت منابع یکپارچه: چه منبعی برای کدام بخش در کدام تخصص متصل است",
    hintEn: "Universal provider registry: which source serves which section in which specialty",
    Icon: IconHeart,
    members: [
      { href: "/providers", fa: "ثبت منابع", en: "Provider registry" },
    ],
  },
  {
    href: "/settings",
    key: "settings",
    fa: "تنظیمات",
    en: "Settings",
    hintFa: "زبان، ظاهر و ذخیره‌سازی",
    hintEn: "Language, appearance and storage",
    Icon: IconShield,
    members: [{ href: "/settings", fa: "تنظیمات", en: "Settings" }],
  },
];

/** One line for the rail and the menu header: what this deployment is. */
function useStatus(fa: boolean) {
  const [state, setState] = useState<"checking" | "up" | "down">("checking");
  useEffect(() => {
    let live = true;
    fetch("/api/v1/catalogue")
      .then((r) => (r.ok ? "up" : "down"))
      .catch(() => "down")
      .then((s) => live && setState(s as "up" | "down"));
    return () => {
      live = false;
    };
  }, []);
  return {
    state,
    text:
      state === "up"
        ? fa ? "API در دسترس" : "API online"
        : state === "down"
          ? fa ? "API در دسترس نیست" : "API offline"
          : fa ? "در حال بررسی…" : "Checking…",
    dot: state === "up" ? "#1d9bf0" : state === "down" ? "#f4212e" : "#71767b",
  };
}

export function Shell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { lang, setLang } = useLang();
  const { theme, toggle } = useTheme();
  const fa = lang === "fa";
  const [open, setOpen] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(false);
  const status = useStatus(fa);

  const closeMenu = useCallback(() => setOpen(false), []);

  // A menu that covers the screen must also cover the scroll, or the page
  // underneath drifts while it is open and the body stays at the offset.
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = prev;
      window.removeEventListener("keydown", onKey);
    };
  }, [open]);

  // A route change while the menu is open would leave it drawn over the new
  // page. Close on navigation rather than on click, so every exit is covered.
  useEffect(() => {
    setOpen(false);
    setHistoryOpen(false);
  }, [pathname]);

  // The chat page hides the shell's own header — it has its own — but its menu
  // button must still open *this* menu rather than a second copy of one.
  useEffect(() => {
    const openMenu = () => setOpen(true);
    window.addEventListener("cardioai:menu", openMenu);
    return () => window.removeEventListener("cardioai:menu", openMenu);
  }, []);

  const isChat = pathname === "/chat" || pathname.startsWith("/chat/");
  const inSubject = SUBJECTS.some((s) => pathname === s.href || pathname.startsWith(`${s.href}/`));

  return (
    <div className="relative min-h-dvh">
      {!isChat && (
        <header className="sticky top-0 z-30 flex items-center gap-2 px-3 py-2.5 sm:px-4">
          <button
            onClick={() => setOpen(true)}
            className="grid h-9 w-9 place-items-center rounded-lg text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
            aria-label={fa ? "منو" : "Menu"}
            aria-expanded={open}
          >
            <IconMenu className="h-[19px] w-[19px]" />
          </button>
          <Link href="/" className="flex items-center gap-1.5 text-[13px] font-medium text-[var(--fg-muted)] transition hover:text-[var(--fg-strong)]">
            <IconPulse className="h-4 w-4 text-[var(--accent-grok)]" />
            CardioAI
          </Link>
          <div className="ms-auto">
            <button
              onClick={() => window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true }))}
              className="grid h-9 w-9 place-items-center rounded-lg text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
              aria-label={fa ? "جست‌وجو" : "Search"}
            >
              <IconSearch className="h-[17px] w-[17px]" />
            </button>
          </div>
        </header>
      )}

      <main className={isChat ? "" : "mx-auto w-full max-w-[1180px] px-3 pb-16 sm:px-6"}>
        {children}
      </main>

      {/* ------------------------------------------------------------ menu */}
      {open && (
        <div className="fixed inset-0 z-[70] flex flex-col bg-[var(--chat-canvas)] text-[var(--fg)]" role="dialog" aria-modal="true">
          {/* header */}
          <div className="flex items-center gap-2 px-4 py-3 sm:px-6">
            <button
              onClick={closeMenu}
              className="grid h-9 w-9 place-items-center rounded-lg text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
              aria-label={fa ? "بستن" : "Close"}
            >
              <IconX className="h-[19px] w-[19px]" />
            </button>
            <span className="text-[13px] font-medium text-[var(--fg-muted)]">CardioAI</span>
            <div className="ms-auto flex items-center gap-1.5">
              <button
                onClick={toggle}
                className="grid h-9 w-9 place-items-center rounded-lg text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
                aria-label={fa ? "تغییر تم" : "Toggle theme"}
              >
                {theme === "dark" ? <IconSun className="h-[17px] w-[17px]" /> : <IconMoon className="h-[17px] w-[17px]" />}
              </button>
              <button
                onClick={() => setLang(fa ? "en" : "fa")}
                className="rounded-lg px-2 py-1.5 text-[11.5px] font-semibold text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
                aria-label={fa ? "تغییر زبان" : "Switch language"}
              >
                {fa ? "EN" : "فا"}
              </button>
            </div>
          </div>

          {/* the four doors */}
          <div className="flex-1 overflow-y-auto px-4 pb-6 sm:px-6">
            <div className="mx-auto w-full max-w-3xl">
              <p className="mb-4 mt-2 px-1 text-[11px] font-medium uppercase tracking-[0.18em] text-[var(--fg-faint)]">
                {fa ? "برو به" : "Go to"}
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                {SUBJECTS.map((s) => {
                  const active = pathname === s.href || pathname.startsWith(`${s.href}/`);
                  return (
                    <Link
                      key={s.href}
                      href={s.href}
                      onClick={closeMenu}
                      className={`group flex items-start gap-3 rounded-2xl border p-4 transition ${
                        active
                          ? "border-transparent bg-[var(--hover-wash)]"
                          : "border-[var(--hairline)] bg-[var(--hover-wash)] hover:border-[var(--hairline-strong)]"
                      }`}
                    >
                      <span className="mt-0.5 grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[var(--hover-wash)] text-[var(--fg-muted)] transition group-hover:text-[var(--accent-grok)]">
                        <s.Icon className="h-[18px] w-[18px]" />
                      </span>
                      <span className="min-w-0">
                        <span className="block text-[15px] font-medium text-[var(--fg-strong)]">
                          {fa ? s.fa : s.en}
                        </span>
                        <span className="mt-0.5 block text-[11.5px] leading-relaxed text-[var(--fg-subtle)]">
                          {fa ? s.hintFa : s.hintEn}
                        </span>
                      </span>
                    </Link>
                  );
                })}
              </div>

              {/* everything the four doors cover, named rather than hidden */}
              <details className="group mt-6 rounded-2xl border border-[var(--hairline)] bg-[var(--hover-wash)]">
                <summary className="flex cursor-pointer list-none items-center gap-2 px-4 py-3 text-[12px] font-medium text-[var(--fg-muted)]">
                  <IconChevron className="h-3.5 w-3.5 transition group-open:rotate-90 flip-rtl" />
                  {fa ? "همهٔ صفحه‌ها" : "Every page"}
                </summary>
                <div className="grid gap-x-6 gap-y-4 px-4 pb-4 sm:grid-cols-2">
                  {SUBJECTS.map((s) => (
                    <div key={`all-${s.href}`}>
                      <p className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-[var(--fg-faint)]">
                        {fa ? s.fa : s.en}
                      </p>
                      <ul className="space-y-0.5">
                        {s.members.map((m) => (
                          <li key={m.href}>
                            <Link
                              href={m.href}
                              onClick={closeMenu}
                              className="block rounded-md px-1.5 py-1 text-[12.5px] text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
                            >
                              {fa ? m.fa : m.en}
                            </Link>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              </details>

              <div className="mt-6 flex flex-wrap items-center gap-x-4 gap-y-2 px-1 text-[11px] text-[var(--fg-faint)]">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-1.5 w-1.5 rounded-full" style={{ background: status.dot }} />
                  {status.text}
                </span>
                <button onClick={() => setHistoryOpen((v) => !v)} className="hover:text-[var(--fg-muted)]">
                  {historyOpen ? (fa ? "پنهان کردن گفتگوها" : "Hide conversations") : fa ? "گفتگوهای پیشین" : "Past conversations"}
                </button>
                <a href="/api/docs" target="_blank" rel="noreferrer" className="hover:text-[var(--fg-muted)]">
                  OpenAPI
                </a>
                <span className="ms-auto hidden sm:inline">CardioAI — {fa ? "پشتیبان تصمیم" : "decision support"}</span>
              </div>

              {historyOpen && <MenuHistory fa={fa} onNavigate={closeMenu} />}
            </div>
          </div>
        </div>
      )}

      <CommandPalette />
    </div>
  );
}

/**
 * Past conversations, inside the menu.
 *
 * The chat page keeps its own history rail; this is the way back to a thread
 * from anywhere else without first navigating to the chat and opening a drawer.
 * It reads the same endpoint and fails quietly, because a menu is not the place
 * to report an API error.
 */
function MenuHistory({ fa, onNavigate }: { fa: boolean; onNavigate: () => void }) {
  const [items, setItems] = useState<{ id: string; title: string; updated_at?: string }[] | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let live = true;
    fetch("/api/v1/chat/conversations")
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((d) => {
        if (live) setItems((d.conversations ?? d.items ?? []).slice(0, 8));
      })
      .catch(() => live && setFailed(true));
    return () => {
      live = false;
    };
  }, []);

  if (failed) {
    return (
      <p className="mt-3 px-1 text-[11px] text-[var(--fg-faint)]">
        {fa ? "فهرست گفتگوها در دسترس نیست." : "The conversation list is unavailable."}
      </p>
    );
  }
  if (!items) {
    return <p className="mt-3 px-1 text-[11px] text-[var(--fg-faint)]">{fa ? "در حال خواندن…" : "Loading…"}</p>;
  }
  if (items.length === 0) {
    return (
      <p className="mt-3 px-1 text-[11px] text-[var(--fg-faint)]">
        {fa ? "هنوز گفتگویی ذخیره نشده است." : "Nothing saved yet."}
      </p>
    );
  }
  return (
    <ul className="mt-3 space-y-0.5 border-t border-[var(--hairline)] pt-3">
      {items.map((c) => (
        <li key={c.id}>
          <Link
            href={`/chat?c=${encodeURIComponent(c.id)}`}
            onClick={onNavigate}
            className="flex items-center gap-2 rounded-lg px-2 py-1.5 text-[12.5px] text-[var(--fg-muted)] transition hover:bg-[var(--hover-wash)] hover:text-[var(--fg-strong)]"
          >
            <IconActivity className="h-3.5 w-3.5 shrink-0 opacity-50" />
            <span className="truncate">{c.title || (fa ? "بدون عنوان" : "Untitled")}</span>
          </Link>
        </li>
      ))}
    </ul>
  );
}
