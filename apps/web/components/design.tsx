"use client";

/**
 * CardioAI component library.
 *
 * One place for the primitives every module uses, so a visual decision is made
 * once. Nothing here invents data: every component renders what it is given.
 *
 * Safety rules encoded here rather than left to each page:
 *  - <ClinicalAlert> is a solid, high-contrast surface — never glass, never
 *    animated away, never dimmed.
 *  - <RiskIndicator> always shows the numeric value next to the colour; colour
 *    is never the only signal (colour-blind safe, and required for print).
 *  - <EmptyState> is used instead of fake sample rows.
 */

import Link from "next/link";
import {
  useEffect,
  useId,
  useRef,
  useState,
  type CSSProperties,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { useLang } from "./LangProvider";
import { IconAlert, IconArrow, IconCheck, IconSearch, IconShield, IconX } from "./Icons";

/* ------------------------------------------------------------------ surfaces */

export function GlassCard({
  children,
  className = "",
  hover = false,
  as: Tag = "div",
  ...rest
}: {
  children: ReactNode;
  className?: string;
  hover?: boolean;
  as?: "div" | "section" | "article" | "aside";
} & React.HTMLAttributes<HTMLElement>) {
  return (
    <Tag className={`glass ${hover ? "card-hover" : ""} ${className}`} {...rest}>
      {children}
    </Tag>
  );
}

export function GlassPanel({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`glass p-5 sm:p-6 ${className}`}>{children}</div>;
}

/* -------------------------------------------------------------------- inputs */

export function GlassInput({
  label,
  hint,
  error,
  className = "",
  ...rest
}: {
  label?: string;
  hint?: string;
  error?: string;
} & React.InputHTMLAttributes<HTMLInputElement>) {
  const id = useId();
  return (
    <div className={className}>
      {label && (
        <label htmlFor={id} className="label">
          {label}
        </label>
      )}
      <input id={id} className="input" aria-invalid={!!error} {...rest} />
      {error ? (
        <p className="mt-1 text-[11px] text-coral-400">{error}</p>
      ) : hint ? (
        <p className="mt-1 text-[11px] text-slate-500">{hint}</p>
      ) : null}
    </div>
  );
}

export function GlassButton({
  children,
  variant = "ghost",
  className = "",
  ...rest
}: {
  children: ReactNode;
  variant?: "primary" | "ghost" | "danger";
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  const cls = variant === "primary" ? "btn-primary" : variant === "danger" ? "btn-danger" : "btn-ghost";
  return (
    <button className={`${cls} ${className}`} {...rest}>
      {children}
    </button>
  );
}

/* ---------------------------------------------------------------------- tabs */

export function GlassTabs<T extends string>({
  tabs,
  value,
  onChange,
  className = "",
}: {
  tabs: { id: T; label: string; count?: number }[];
  value: T;
  onChange: (id: T) => void;
  className?: string;
}) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);

  // Roving arrow-key navigation: a tab strip must be usable without a mouse.
  function onKey(e: KeyboardEvent<HTMLDivElement>) {
    const i = tabs.findIndex((t) => t.id === value);
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    e.preventDefault();
    const dir = e.key === "ArrowRight" ? 1 : -1;
    const next = (i + dir + tabs.length) % tabs.length;
    onChange(tabs[next].id);
    refs.current[next]?.focus();
  }

  return (
    <div
      role="tablist"
      onKeyDown={onKey}
      className={`inline-flex flex-wrap gap-1 rounded-xl border p-1 ${className}`}
      style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}
    >
      {tabs.map((t, i) => {
        const active = t.id === value;
        return (
          <button
            key={t.id}
            ref={(el) => {
              refs.current[i] = el;
            }}
            role="tab"
            aria-selected={active}
            tabIndex={active ? 0 : -1}
            onClick={() => onChange(t.id)}
            className={`rounded-lg px-3 py-1.5 text-[12px] font-medium transition ${
              active ? "text-ink-950" : "text-slate-400 hover:text-slate-200"
            }`}
            style={
              active
                ? { background: "linear-gradient(135deg,#22d3ee,#12b886)", boxShadow: "0 6px 18px -8px rgba(34,211,238,.7)" }
                : undefined
            }
          >
            {t.label}
            {typeof t.count === "number" && (
              <span className={`ms-1.5 tabular-nums ${active ? "opacity-70" : "opacity-50"}`}>{t.count}</span>
            )}
          </button>
        );
      })}
    </div>
  );
}

/* --------------------------------------------------------------------- modal */

export function GlassModal({
  open,
  onClose,
  title,
  children,
  footer,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  footer?: ReactNode;
}) {
  const { lang } = useLang();
  const panelRef = useRef<HTMLDivElement>(null);

  // Escape to close + focus trap + scroll lock.
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key !== "Tab" || !panelRef.current) return;
      const nodes = panelRef.current.querySelectorAll<HTMLElement>(
        'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])',
      );
      if (!nodes.length) return;
      const first = nodes[0];
      const last = nodes[nodes.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    const overflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    panelRef.current?.focus();
    return () => {
      document.removeEventListener("keydown", onKey);
      document.body.style.overflow = overflow;
      prev?.focus();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-[70] grid place-items-center p-4" role="dialog" aria-modal="true" aria-label={title}>
      <div
        className="absolute inset-0 animate-fade-in bg-ink-950/70 backdrop-blur-sm"
        onClick={onClose}
      />
      <div
        ref={panelRef}
        tabIndex={-1}
        className="glass relative w-full max-w-lg animate-scale-in p-5 shadow-float outline-none"
      >
        <div className="mb-3 flex items-start justify-between gap-3">
          <h2 className="font-display text-lg font-semibold">{title}</h2>
          <button
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 transition hover:bg-white/5 hover:text-slate-200"
            aria-label={lang === "fa" ? "بستن" : "Close"}
          >
            <IconX className="h-4 w-4" />
          </button>
        </div>
        <div className="max-h-[65vh] overflow-y-auto scrollbar-thin">{children}</div>
        {footer && <div className="mt-4 flex justify-end gap-2">{footer}</div>}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------- search */

export function GlassSearch({
  value,
  onChange,
  placeholder,
  className = "",
  autoFocus = false,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder?: string;
  className?: string;
  autoFocus?: boolean;
}) {
  return (
    <div className={`relative ${className}`}>
      <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        autoFocus={autoFocus}
        className="input ps-9"
        type="search"
      />
      {value && (
        <button
          onClick={() => onChange("")}
          className="absolute end-2.5 top-1/2 -translate-y-1/2 rounded p-1 text-slate-500 hover:text-slate-200"
          aria-label="Clear"
        >
          <IconX className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ tooltip */

export function GlassTooltip({ label, children }: { label: string; children: ReactNode }) {
  const [show, setShow] = useState(false);
  return (
    <span
      className="relative inline-flex"
      onMouseEnter={() => setShow(true)}
      onMouseLeave={() => setShow(false)}
      onFocus={() => setShow(true)}
      onBlur={() => setShow(false)}
    >
      {children}
      {show && (
        <span
          role="tooltip"
          className="pointer-events-none absolute bottom-full start-1/2 z-50 mb-2 -translate-x-1/2 whitespace-nowrap rounded-lg border px-2.5 py-1.5 text-[11px] shadow-float"
          style={{
            borderColor: "var(--glass-border-strong)",
            background: "var(--ink-800)",
            color: "var(--fg)",
          }}
        >
          {label}
        </span>
      )}
    </span>
  );
}

/* ---------------------------------------------------------- medical widgets */

export function MedicalMetricCard({
  label,
  value,
  unit,
  trend,
  hint,
  tone = "default",
  icon,
}: {
  label: string;
  value: string | number;
  unit?: string;
  trend?: { dir: "up" | "down" | "flat"; text: string; good?: boolean };
  hint?: string;
  tone?: "default" | "good" | "warn" | "critical";
  icon?: ReactNode;
}) {
  const toneColor: Record<string, string> = {
    default: "var(--fg-strong)",
    good: "var(--accent-teal)",
    warn: "#c77f14",
    critical: "#f2594b",
  };
  return (
    <div className="glass p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-500">{label}</p>
        {icon && <span className="text-slate-500">{icon}</span>}
      </div>
      <div className="mt-1.5 flex items-baseline gap-1.5">
        <span
          className="font-display text-[26px] font-semibold leading-none tabular-nums"
          style={{ color: toneColor[tone] }}
        >
          {value}
        </span>
        {unit && <span className="text-[12px] text-slate-500">{unit}</span>}
      </div>
      {trend && (
        <p
          className={`mt-1.5 inline-flex items-center gap-1 text-[11px] ${
            trend.good === true ? "text-mint-400" : trend.good === false ? "text-coral-400" : "text-slate-500"
          }`}
        >
          {trend.dir === "up" ? "↑" : trend.dir === "down" ? "↓" : "→"} {trend.text}
        </p>
      )}
      {hint && <p className="mt-1 text-[10.5px] leading-relaxed text-slate-600">{hint}</p>}
    </div>
  );
}

export function RiskIndicator({
  value,
  max = 100,
  label,
  bands,
}: {
  value: number;
  max?: number;
  label: string;
  /** Ascending thresholds; the first band whose `upTo` >= value wins. */
  bands?: { upTo: number; label: string; tone: "good" | "warn" | "critical" }[];
}) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  const band = bands?.find((b) => value <= b.upTo) ?? bands?.[bands.length - 1];
  const color =
    band?.tone === "critical" ? "#f2594b" : band?.tone === "warn" ? "#f5a524" : "var(--accent-teal)";

  return (
    <div>
      <div className="mb-1 flex items-baseline justify-between gap-2">
        <span className="text-[12px] text-slate-400">{label}</span>
        {/* numeric value always shown — colour is never the only signal */}
        <span className="font-mono text-[12px] tabular-nums" style={{ color }}>
          {value}
          {max !== 100 ? `/${max}` : ""}
        </span>
      </div>
      <div
        className="h-1.5 w-full overflow-hidden rounded-full"
        style={{ background: "var(--glass-fill-strong)" }}
        role="meter"
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-label={label}
      >
        <div
          className="h-full rounded-full transition-all duration-700 ease-smooth"
          style={{ width: `${pct}%`, background: color }}
        />
      </div>
      {band && <p className="mt-1 text-[10.5px] text-slate-500">{band.label}</p>}
    </div>
  );
}

export function AIInsightCard({
  title,
  children,
  engine,
  confidence,
}: {
  title: string;
  children: ReactNode;
  /** Provenance badge — never imply an LLM ran when it did not. */
  engine?: "llm" | "deterministic";
  confidence?: number;
}) {
  const { lang } = useLang();
  return (
    <div
      className="glass p-4"
      style={{ borderColor: "rgba(34,211,238,.28)", boxShadow: "0 0 0 1px rgba(34,211,238,.12), var(--shadow-card)" }}
    >
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <span className="grid h-6 w-6 place-items-center rounded-lg" style={{ background: "rgba(34,211,238,.14)" }}>
          <span className="h-1.5 w-1.5 animate-breathe rounded-full bg-brand-cyan" />
        </span>
        <h3 className="text-[13px] font-semibold">{title}</h3>
        {engine && (
          <span className="chip text-[10px]">
            {engine === "llm"
              ? lang === "fa"
                ? "مدل زبانی"
                : "LLM synthesis"
              : lang === "fa"
                ? "بازیابی منبع"
                : "Source retrieval"}
          </span>
        )}
        {typeof confidence === "number" && (
          <span className="chip text-[10px]">
            {lang === "fa" ? "اطمینان" : "Confidence"} {Math.round(confidence * 100)}%
          </span>
        )}
      </div>
      <div className="text-[12.5px] leading-relaxed text-slate-300">{children}</div>
    </div>
  );
}

/**
 * Critical alert. Solid surface, strong contrast, no animation, cannot be
 * dismissed. This is deliberate: a clinical warning must never be transient.
 */
export function ClinicalAlert({
  title,
  children,
  level = "critical",
}: {
  title: string;
  children: ReactNode;
  level?: "critical" | "warning" | "info";
}) {
  const styles: Record<string, CSSProperties> = {
    critical: {
      borderColor: "rgba(242,89,75,.6)",
      background: "linear-gradient(180deg, rgba(217,59,43,.18), rgba(217,59,43,.07))",
    },
    warning: {
      borderColor: "rgba(245,165,36,.5)",
      background: "linear-gradient(180deg, rgba(245,165,36,.14), rgba(245,165,36,.05))",
    },
    info: { borderColor: "var(--glass-border-strong)", background: "var(--glass-fill-strong)" },
  };
  const iconColor =
    level === "critical" ? "#f2594b" : level === "warning" ? "#f5a524" : "var(--accent-cyan)";
  return (
    <div
      className="rounded-2xl border p-4"
      style={styles[level]}
      role={level === "critical" ? "alert" : "status"}
    >
      <div className="flex items-start gap-3">
        <IconAlert className="mt-0.5 h-4.5 w-4.5 shrink-0" style={{ color: iconColor }} />
        <div className="min-w-0">
          <p className="text-[13px] font-bold" style={{ color: iconColor }}>
            {title}
          </p>
          <div className="mt-1 text-[12.5px] leading-relaxed text-slate-200">{children}</div>
        </div>
      </div>
    </div>
  );
}

export function EvidencePanel({
  items,
}: {
  items: { n: number; title: string; kind: string; route: string; doc_id?: string }[];
}) {
  const { lang } = useLang();
  if (!items.length) return null;
  return (
    <div className="glass p-4">
      <h3 className="mb-2.5 text-[12px] font-semibold uppercase tracking-[0.12em] text-slate-500">
        {lang === "fa" ? "شواهد" : "Evidence"}
      </h3>
      <ol className="space-y-1.5">
        {items.map((it) => (
          <li key={`${it.n}-${it.route}`}>
            <Link
              href={it.route}
              className="group flex items-start gap-2.5 rounded-lg border p-2.5 transition hover:border-brand-cyan/40"
              style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}
            >
              <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded bg-white/[0.06] font-mono text-[10px] text-slate-400">
                {it.n}
              </span>
              <span className="min-w-0 flex-1">
                <span className="block truncate text-[12.5px] text-slate-200 group-hover:text-white">
                  {it.title}
                </span>
                <span className="block font-mono text-[9.5px] uppercase tracking-wide text-slate-600">
                  {it.kind}
                  {it.doc_id ? ` · ${it.doc_id}` : ""}
                </span>
              </span>
              <IconArrow className="mt-1 h-3 w-3 shrink-0 text-slate-600 transition group-hover:text-brand-cyan" />
            </Link>
          </li>
        ))}
      </ol>
    </div>
  );
}

export function AgentStatusCard({
  name,
  role,
  status,
}: {
  name: string;
  role: string;
  /** "idle" and "unavailable" are honest states; only "active" means running. */
  status: "active" | "idle" | "unavailable";
}) {
  const { lang } = useLang();
  const map = {
    active: { c: "var(--accent-teal)", t: lang === "fa" ? "فعال" : "Active" },
    idle: { c: "var(--fg-faint)", t: lang === "fa" ? "آماده" : "Idle" },
    unavailable: { c: "#c77f14", t: lang === "fa" ? "بدون کلید" : "No provider" },
  } as const;
  const s = map[status];
  return (
    <div className="glass p-3">
      <div className="flex items-center gap-2">
        <span className="relative flex h-2 w-2">
          {status === "active" && (
            <span
              className="absolute inset-0 animate-pulse-ring rounded-full"
              style={{ background: s.c, opacity: 0.5 }}
            />
          )}
          <span className="relative inline-flex h-2 w-2 rounded-full" style={{ background: s.c }} />
        </span>
        <p className="truncate text-[12px] font-semibold text-slate-200">{name}</p>
      </div>
      <p className="mt-0.5 truncate text-[10.5px] text-slate-500">{role}</p>
      <p className="mt-1.5 text-[10px] font-medium uppercase tracking-wide" style={{ color: s.c }}>
        {s.t}
      </p>
    </div>
  );
}

export function PatientSummaryCard({
  name,
  mrn,
  detail,
  flags = [],
  href,
}: {
  name: string;
  mrn?: string;
  detail?: string;
  flags?: { text: string; tone: "critical" | "warn" | "good" }[];
  href?: string;
}) {
  const body = (
    <div className="glass card-hover p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="truncate text-[13px] font-semibold text-slate-100">{name}</p>
          {mrn && <p className="font-mono text-[10px] text-slate-500">{mrn}</p>}
        </div>
        {href && <IconArrow className="h-3.5 w-3.5 shrink-0 text-slate-600" />}
      </div>
      {detail && <p className="mt-1.5 text-[11.5px] leading-relaxed text-slate-400">{detail}</p>}
      {flags.length > 0 && (
        <div className="mt-2 flex flex-wrap gap-1">
          {flags.map((f) => (
            <span
              key={f.text}
              className="rounded-full border px-2 py-0.5 text-[10px] font-medium"
              style={{
                borderColor:
                  f.tone === "critical" ? "rgba(242,89,75,.4)" : f.tone === "warn" ? "rgba(245,165,36,.4)" : "var(--glass-border)",
                color: f.tone === "critical" ? "#f2594b" : f.tone === "warn" ? "#f5a524" : "var(--fg-muted)",
              }}
            >
              {f.text}
            </span>
          ))}
        </div>
      )}
    </div>
  );
  return href ? <Link href={href}>{body}</Link> : body;
}

/* -------------------------------------------------------------- table shell */

export function MedicalDataTable<T>({
  columns,
  rows,
  rowKey,
  empty,
  caption,
}: {
  columns: { key: string; header: string; align?: "start" | "end"; width?: string; render: (row: T) => ReactNode }[];
  rows: T[];
  rowKey: (row: T) => string;
  empty?: ReactNode;
  caption?: string;
}) {
  if (!rows.length) return <>{empty}</>;
  return (
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full border-collapse text-[12.5px]">
        {caption && <caption className="sr-only">{caption}</caption>}
        <thead>
          <tr>
            {columns.map((c) => (
              <th
                key={c.key}
                scope="col"
                style={{ width: c.width }}
                className={`sticky top-0 border-b px-3 py-2 font-semibold uppercase tracking-wide text-[10px] ${
                  c.align === "end" ? "text-end" : "text-start"
                }`}
              >
                <span className="text-slate-500">{c.header}</span>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, i) => (
            <tr
              key={rowKey(row)}
              className="transition-colors hover:bg-white/[0.03]"
              style={{ borderBottom: "1px solid var(--glass-border)" }}
            >
              {columns.map((c) => (
                <td
                  key={c.key}
                  className={`px-3 py-2 align-top ${c.align === "end" ? "text-end" : "text-start"}`}
                  style={{ borderBottom: i === rows.length - 1 ? "none" : "1px solid var(--glass-border)" }}
                >
                  {c.render(row)}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* -------------------------------------------------------------- states */

export function EmptyState({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description?: string;
  icon?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <div className="grid place-items-center rounded-2xl border border-dashed px-6 py-12 text-center"
      style={{ borderColor: "var(--glass-border-strong)" }}>
      <div className="grid h-12 w-12 place-items-center rounded-2xl" style={{ background: "var(--glass-fill-strong)" }}>
        {icon ?? <IconShield className="h-5 w-5 text-slate-500" />}
      </div>
      <p className="mt-3 text-[13px] font-semibold text-slate-200">{title}</p>
      {description && <p className="mt-1 max-w-sm text-[12px] leading-relaxed text-slate-500">{description}</p>}
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function LoadingSkeleton({ rows = 3, className = "" }: { rows?: number; className?: string }) {
  return (
    <div className={`space-y-2 ${className}`} aria-busy="true" aria-live="polite">
      <span className="sr-only">Loading</span>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="skeleton h-16 w-full" style={{ opacity: 1 - i * 0.12 }} />
      ))}
    </div>
  );
}

export function UploadZone({
  onFile,
  accept = "image/*,application/pdf",
  label,
  hint,
  busy = false,
}: {
  onFile: (f: File) => void;
  accept?: string;
  label: string;
  hint?: string;
  busy?: boolean;
}) {
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        setDrag(true);
      }}
      onDragLeave={() => setDrag(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDrag(false);
        const f = e.dataTransfer.files?.[0];
        if (f) onFile(f);
      }}
      onClick={() => inputRef.current?.click()}
      onKeyDown={(e) => e.key === "Enter" && inputRef.current?.click()}
      role="button"
      tabIndex={0}
      aria-label={label}
      className="grid cursor-pointer place-items-center rounded-2xl border-2 border-dashed px-6 py-8 text-center transition"
      style={{
        borderColor: drag ? "var(--accent-cyan)" : "var(--glass-border-strong)",
        background: drag ? "rgba(34,211,238,.06)" : "var(--glass-fill)",
      }}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0];
          if (f) onFile(f);
          e.target.value = "";
        }}
      />
      <p className="text-[12.5px] font-semibold text-slate-200">{busy ? "…" : label}</p>
      {hint && <p className="mt-1 max-w-xs text-[11px] leading-relaxed text-slate-500">{hint}</p>}
    </div>
  );
}

export function SuccessNote({ children }: { children: ReactNode }) {
  return (
    <p className="inline-flex items-center gap-1.5 text-[11.5px] text-mint-400">
      <IconCheck className="h-3.5 w-3.5" />
      {children}
    </p>
  );
}
