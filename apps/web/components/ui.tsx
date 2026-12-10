"use client";

import type { ReactNode } from "react";
import { useLang } from "./LangProvider";
import { IconAlert, IconShield } from "./Icons";

export function PageHeader({
  eyebrow,
  title,
  description,
  actions,
}: {
  eyebrow?: string;
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        {eyebrow && (
          <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.18em] text-mint-400">{eyebrow}</p>
        )}
        <h1 className="font-display text-2xl font-semibold tracking-tight text-white sm:text-3xl">{title}</h1>
        {description && <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-400">{description}</p>}
      </div>
      {actions && <div className="flex shrink-0 flex-wrap gap-2">{actions}</div>}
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
    <div className="mt-8 flex items-start gap-3 rounded-xl border border-amberish-500/20 bg-amberish-500/[0.06] p-3.5">
      <IconShield className="mt-0.5 h-4 w-4 shrink-0 text-amberish-400" />
      <p className="text-[12px] leading-relaxed text-slate-400">{t.disclaimer}</p>
    </div>
  );
}

export function EmergencyBanner({ text }: { text: string }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-coral-500/40 bg-coral-500/12 p-4">
      <IconAlert className="mt-0.5 h-5 w-5 shrink-0 text-coral-400" />
      <div>
        <p className="text-sm font-semibold text-coral-400">Emergency</p>
        <p className="mt-1 text-sm leading-relaxed text-slate-200">{text}</p>
      </div>
    </div>
  );
}

export function Stat({ value, label, tone = "default" }: { value: string | number; label: string; tone?: "default" | "mint" | "coral" }) {
  const toneCls =
    tone === "mint" ? "text-mint-300" : tone === "coral" ? "text-coral-400" : "text-white";
  return (
    <div className="card p-4">
      <div className={`font-display text-2xl font-semibold tabular-nums ${toneCls}`}>{value}</div>
      <div className="mt-0.5 text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</div>
    </div>
  );
}

export function Spinner({ label }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 text-sm text-slate-400">
      <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/20 border-t-mint-400" />
      {label ?? "Loading…"}
    </div>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div className="rounded-xl border border-coral-500/30 bg-coral-500/10 p-4">
      <p className="text-sm text-coral-400">{message}</p>
      {onRetry && (
        <button onClick={onRetry} className="btn-ghost mt-3 !py-1.5 !text-xs">
          Try again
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
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-white/10">
        <div className="h-full rounded-full bg-gradient-to-r from-mint-500 to-mint-300" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}
