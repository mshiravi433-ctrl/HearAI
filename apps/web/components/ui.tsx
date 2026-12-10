"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { useLang } from "./LangProvider";
import { IconAlert, IconShield } from "./Icons";

/**
 * Shared page header. Upgrading this one component lifts the visual language of
 * every module at once — which is why it carries the eyebrow rule, the accent
 * glow and the optional breadcrumb trail rather than each page doing its own.
 */
export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
  breadcrumb,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
  /** Optional trail, e.g. [{label: "Diseases", href: "/diseases"}] */
  breadcrumb?: { label: string; href?: string }[];
}) {
  return (
    <div className="mb-6">
      {breadcrumb && breadcrumb.length > 0 && (
        <nav aria-label="Breadcrumb" className="mb-3 flex flex-wrap items-center gap-1 text-[11px]">
          {breadcrumb.map((b, i) => (
            <span key={`${b.label}-${i}`} className="flex items-center gap-1">
              {i > 0 && <span className="text-slate-600">/</span>}
              {b.href ? (
                <Link href={b.href} className="text-slate-500 transition hover:text-slate-300">
                  {b.label}
                </Link>
              ) : (
                <span className="text-slate-400">{b.label}</span>
              )}
            </span>
          ))}
        </nav>
      )}

      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div className="min-w-0">
          {eyebrow && (
            <p
              className="mb-1.5 inline-flex items-center gap-1.5 text-[10.5px] font-semibold uppercase tracking-[0.18em]"
              style={{ color: "var(--accent-cyan)" }}
            >
              <span
                className="inline-block h-[3px] w-[3px] rounded-full"
                style={{ background: "var(--accent-cyan)", boxShadow: "0 0 8px var(--accent-cyan)" }}
              />
              {eyebrow}
            </p>
          )}
          <h1 className="font-display text-[22px] font-semibold leading-tight tracking-tight text-white sm:text-[28px]">
            {title}
          </h1>
          {description && (
            <p className="mt-2 max-w-2xl text-[13px] leading-relaxed text-slate-400">{description}</p>
          )}
        </div>
        {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
      </div>
    </div>
  );
}

export function Severity({ severity }: { severity: string }) {
  const map: Record<string, string> = {
    contraindicated: "border-coral-500/40 bg-coral-500/15 text-coral-400",
    major: "border-coral-500/30 bg-coral-500/10 text-coral-400",
    moderate: "border-amberish-500/30 bg-amberish-500/10 text-amberish-400",
    minor: "border-sky-400/30 bg-sky-400/10 text-sky-300",
    critical: "border-coral-500/40 bg-coral-500/15 text-coral-400",
    info: "border-white/15 bg-white/5 text-slate-300",
  };
  const cls = map[severity] ?? map.info;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${cls}`}>
      {severity}
    </span>
  );
}

export function Disclaimer() {
  const { t } = useLang();
  return (
    <div
      className="mt-7 flex items-start gap-3 rounded-xl border p-3.5"
      style={{ borderColor: "rgba(245,165,36,.22)", background: "rgba(245,165,36,.055)" }}
    >
      <IconShield className="mt-0.5 h-4 w-4 shrink-0 text-amberish-400" />
      <p className="text-[12px] leading-relaxed text-slate-400">{t.disclaimer}</p>
    </div>
  );
}

export function EmergencyBanner({ text }: { text: string }) {
  const { lang } = useLang();
  return (
    <div className="emergency-surface flex items-start gap-3 rounded-2xl border p-4" role="alert">
      <IconAlert className="mt-0.5 h-5 w-5 shrink-0" style={{ color: "#f2594b" }} />
      <div>
        <p className="text-sm font-bold" style={{ color: "#f2594b" }}>
          {lang === "fa" ? "اورژانس" : "Emergency"}
        </p>
        <p className="mt-1 text-sm leading-relaxed text-slate-200">{text}</p>
      </div>
    </div>
  );
}

export function Stat({ value, label, tone = "default" }: { value: string | number; label: string; tone?: "default" | "mint" | "coral" }) {
  const toneCls =
    tone === "mint"
      ? "text-mint-400"
      : tone === "coral"
        ? "text-coral-400"
        : "text-white";
  return (
    <div className="glass p-4">
      <div className={`font-display text-2xl font-semibold tabular-nums ${toneCls}`}>{value}</div>
      <div className="mt-0.5 text-[10.5px] font-medium uppercase tracking-[0.12em] text-slate-500">{label}</div>
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  const { lang } = useLang();
  return (
    <div className="flex items-center gap-3 text-sm text-slate-400">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-mint-400" />
      {label ?? (lang === "fa" ? "در حال بارگذاری…" : "Loading…")}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const { lang } = useLang();
  return (
    <div
      className="animate-fade-in rounded-xl border p-4"
      style={{ borderColor: "rgba(242,89,75,.3)", background: "rgba(242,89,75,.09)" }}
      role="alert"
    >
      <p className="text-sm text-coral-400">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="btn-ghost mt-3 !py-1.5 !text-xs">
          {lang === "fa" ? "تلاش دوباره" : "Try again"}
        </button>
      )}
    </div>
  );
}

export function ConfidenceBar({ value, label }: { value: number; label?: string }) {
  const pct = Math.round(Math.max(0, Math.min(1, value)) * 100);
  return (
    <div>
      {label && <div className="mb-1 flex items-center justify-between text-[11px] text-slate-500"><span>{label}</span><span className="tabular-nums">{pct}%</span></div>}
      <div className="h-1.5 w-full overflow-hidden rounded-full" style={{ background: "var(--glass-fill-strong)" }}>
        <div
          className="h-full rounded-full transition-[width] duration-500 ease-smooth"
          style={{ width: `${pct}%`, background: "linear-gradient(90deg,#12b886,#22d3ee)" }}
        />
      </div>
    </div>
  );
}
