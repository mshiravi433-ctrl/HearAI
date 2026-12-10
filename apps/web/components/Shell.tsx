"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { Brand } from "./Brand";
import { useLang } from "./LangProvider";
import {
  IconActivity,
  IconBook,
  IconBrain,
  IconCalc,
  IconCube,
  IconGrad,
  IconHeart,
  IconMenu,
  IconPill,
  IconPulse,
  IconSwap,
  IconUsers,
  IconX,
  IconGlobe,
  IconShield,
  IconFlask,
} from "./Icons";

const items = [
  { href: "/", key: "dashboard" as const, Icon: IconPulse },
  { href: "/ai-doctor", key: "aiDoctor" as const, Icon: IconBrain },
  { href: "/brain", key: "brain" as const, Icon: IconBrain },
  { href: "/analyser", key: "analyser" as const, Icon: IconActivity },
  { href: "/labs", key: "labs" as const, Icon: IconFlask },
  { href: "/anatomy", key: "anatomy" as const, Icon: IconCube },
  { href: "/diseases", key: "diseases" as const, Icon: IconHeart },
  { href: "/drugs", key: "drugs" as const, Icon: IconPill },
  { href: "/interactions", key: "interactions" as const, Icon: IconSwap },
  { href: "/ecg", key: "ecg" as const, Icon: IconActivity },
  { href: "/calculators", key: "calculators" as const, Icon: IconCalc },
  { href: "/prescription", key: "prescription" as const, Icon: IconShield },
  { href: "/procedures", key: "procedures" as const, Icon: IconCube },
  { href: "/patients", key: "patients" as const, Icon: IconUsers },
  { href: "/education", key: "education" as const, Icon: IconGrad },
  { href: "/monographs", key: "monographs" as const, Icon: IconBook },
];

const bottomNav = [
  { href: "/", key: "dashboard" as const, Icon: IconPulse },
  { href: "/ai-doctor", key: "aiDoctor" as const, Icon: IconBrain },
  { href: "/diseases", key: "diseases" as const, Icon: IconHeart },
  { href: "/drugs", key: "drugs" as const, Icon: IconPill },
  { href: "/calculators", key: "calculators" as const, Icon: IconCalc },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const { t, lang, setLang } = useLang();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);

  useEffect(() => setOpen(false), [pathname]);

  const nav = (
    <nav className="space-y-1">
      {items.map(({ href, key, Icon }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            className={`group flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium transition ${
              active
                ? "bg-mint-500/12 text-mint-300 ring-1 ring-mint-400/25"
                : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200"
            }`}
          >
            <Icon className={`h-[18px] w-[18px] ${active ? "text-mint-400" : "text-slate-500 group-hover:text-slate-300"}`} />
            {t.nav[key]}
          </Link>
        );
      })}
      <a
        href="/api/docs"
        target="_blank"
        rel="noreferrer"
        className="mt-2 flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-medium text-slate-500 transition hover:bg-white/[0.04] hover:text-slate-300"
      >
        <IconBook className="h-[18px] w-[18px]" />
        {t.nav.docs}
      </a>
    </nav>
  );

  return (
    <div className="min-h-dvh">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 start-0 z-30 hidden w-64 flex-col border-e border-white/[0.06] bg-ink-950/80 px-4 py-5 backdrop-blur lg:flex">
        <Brand />
        <div className="mt-8 flex-1 overflow-y-auto scrollbar-thin">{nav}</div>
        <div className="rounded-xl border border-white/[0.07] bg-ink-900/60 p-3">
          <p className="text-[11px] leading-relaxed text-slate-500">
            <span className="font-semibold text-slate-400">v0.1.0 · Demo</span>
            <br />
            {t.disclaimer}
          </p>
        </div>
      </aside>

      {/* Mobile top bar */}
      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-white/[0.06] bg-ink-950/85 px-4 py-3 backdrop-blur lg:hidden">
        <Brand compact />
        <div className="flex items-center gap-2">
          <button
            onClick={() => setLang(lang === "fa" ? "en" : "fa")}
            className="chip"
            aria-label={t.language}
          >
            <IconGlobe className="h-3.5 w-3.5" />
            {lang === "fa" ? "EN" : "فا"}
          </button>
          <button onClick={() => setOpen(true)} className="btn-ghost !p-2" aria-label="Menu">
            <IconMenu />
          </button>
        </div>
      </header>

      {/* Mobile drawer */}
      {open && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-ink-950/80 backdrop-blur-sm" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 start-0 w-72 border-e border-white/10 bg-ink-900 p-4">
            <div className="mb-6 flex items-center justify-between">
              <Brand />
              <button onClick={() => setOpen(false)} className="btn-ghost !p-2" aria-label="Close">
                <IconX />
              </button>
            </div>
            {nav}
          </div>
        </div>
      )}

      {/* Desktop top bar */}
      <div className="lg:ps-64">
        <div className="sticky top-0 z-20 hidden items-center justify-between border-b border-white/[0.06] bg-ink-950/70 px-8 py-3 backdrop-blur lg:flex">
          <div className="flex items-center gap-2 text-xs text-slate-500">
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-mint-400" />
            {t.tagline}
          </div>
          <div className="flex items-center gap-3">
            <a href="/api/docs" target="_blank" rel="noreferrer" className="chip hover:border-mint-400/40">
              OpenAPI
            </a>
            <button onClick={() => setLang(lang === "fa" ? "en" : "fa")} className="chip hover:border-mint-400/40">
              <IconGlobe className="h-3.5 w-3.5" />
              {lang === "fa" ? "English" : "فارسی"}
            </button>
          </div>
        </div>

        <main className="mx-auto w-full max-w-6xl px-4 pb-24 pt-6 sm:px-6 lg:px-8 lg:pb-16">{children}</main>
      </div>

      {/* Mobile bottom nav */}
      <nav className="fixed inset-x-0 bottom-0 z-30 border-t border-white/[0.07] bg-ink-950/95 px-2 pb-[max(0.5rem,env(safe-area-inset-bottom))] pt-1.5 backdrop-blur lg:hidden">
        <div className="grid grid-cols-5">
          {bottomNav.map(({ href, key, Icon }) => {
            const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link key={href} href={href} className="flex flex-col items-center gap-0.5 py-1.5">
                <Icon className={`h-5 w-5 ${active ? "text-mint-400" : "text-slate-500"}`} />
                <span className={`text-[10px] ${active ? "font-semibold text-mint-300" : "text-slate-500"}`}>
                  {t.nav[key]}
                </span>
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
