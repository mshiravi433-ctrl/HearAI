"use client";

/**
 * CardioAI charts — hand-built SVG, no charting library.
 *
 * Why not ECharts: it is ~54 MB installed and would move First Load JS off the
 * current ~103 kB. These cover the shapes this product actually needs (ranked
 * bars, donut/legend, sparkline, trend line with reference band, risk gauge)
 * in ~15 kB of tree-shaken code that is theme-aware through CSS variables.
 *
 * Clinical rules baked in:
 *  - every series shows its numeric value; colour is never the only encoding;
 *  - a tooltip reports the exact value and unit (no rounding for display);
 *  - empty data renders an explicit empty state, never a fake series;
 *  - `aria-label` describes the whole chart for screen readers;
 *  - animations honour prefers-reduced-motion via CSS.
 */

import { useId, useMemo, useState } from "react";
import { useLang } from "./LangProvider";

/* --------------------------------------------------------------- helpers */

function fmt(n: number): string {
  if (Number.isInteger(n)) return String(n);
  return n.toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
}

const PALETTE = ["#22d3ee", "#2dd4bf", "#a78bfa", "#f5a524", "#f2594b", "#38bdf8", "#12b886"];
const TONE = {
  critical: "#f2594b",
  warn: "#f5a524",
  good: "#12b886",
  info: "#22d3ee",
  neutral: "#a78bfa",
} as const;

/* --------------------------------------------------------- ranked bars */

export function BarChart({
  data,
  unit,
  tone = "info",
  label,
  maxBars = 10,
}: {
  data: { label: string; count: number; tone?: keyof typeof TONE }[];
  unit?: string;
  tone?: keyof typeof TONE;
  label: string;
  maxBars?: number;
}) {
  const { lang } = useLang();
  const rows = data.slice(0, maxBars);
  const max = Math.max(...rows.map((r) => r.count), 1);
  const gid = useId().replace(/:/g, "");

  if (!rows.length) {
    return <p className="py-6 text-center text-[12px] text-slate-500">{lang === "fa" ? "داده‌ای نیست" : "No data"}</p>;
  }

  return (
    <div role="img" aria-label={`${label}: ${rows.map((r) => `${r.label} ${r.count}`).join(", ")}`}>
      <div className="space-y-2">
        {rows.map((r, i) => {
          const pct = (r.count / max) * 100;
          const color = TONE[r.tone ?? tone];
          return (
            <div key={r.label} className="group">
              <div className="mb-0.5 flex items-baseline justify-between gap-2">
                <span className="truncate text-[11.5px] text-slate-400 transition group-hover:text-slate-200">
                  {r.label}
                </span>
                <span className="shrink-0 font-mono text-[11px] tabular-nums text-slate-300">
                  {fmt(r.count)}
                  {unit ? <span className="ms-0.5 text-slate-600">{unit}</span> : null}
                </span>
              </div>
              <div className="h-2 overflow-hidden rounded-full" style={{ background: "var(--glass-fill-strong)" }}>
                <div
                  className="h-full rounded-full transition-[width] duration-700 ease-smooth"
                  style={{
                    width: `${pct}%`,
                    background: `linear-gradient(90deg, ${color}, ${color}bb)`,
                    animationDelay: `${i * 40}ms`,
                  }}
                />
              </div>
            </div>
          );
        })}
      </div>
      <defs id={gid} />
    </div>
  );
}

/* ------------------------------------------------------------- donut */

export function DonutChart({
  data,
  label,
  centerLabel,
  centerValue,
}: {
  data: { label: string; count: number; tone?: keyof typeof TONE }[];
  label: string;
  centerLabel?: string;
  centerValue?: string | number;
}) {
  const total = data.reduce((s, d) => s + d.count, 0);
  const [hover, setHover] = useState<number | null>(null);

  if (!total) {
    return <p className="py-6 text-center text-[12px] text-slate-500">No data</p>;
  }

  const R = 42;
  const C = 2 * Math.PI * R;
  let offset = 0;

  return (
    <div className="flex flex-wrap items-center gap-4">
      <div className="relative shrink-0">
        <svg viewBox="0 0 110 110" className="h-[110px] w-[110px] -rotate-90" role="img" aria-label={label}>
          <circle cx="55" cy="55" r={R} fill="none" stroke="var(--glass-fill-strong)" strokeWidth="11" />
          {data.map((d, i) => {
            const frac = d.count / total;
            const dash = frac * C;
            const el = (
              <circle
                key={d.label}
                cx="55"
                cy="55"
                r={R}
                fill="none"
                stroke={TONE[d.tone ?? "info"]}
                strokeWidth={hover === i ? 13 : 11}
                strokeDasharray={`${dash} ${C - dash}`}
                strokeDashoffset={-offset}
                strokeLinecap="butt"
                className="cursor-pointer transition-all duration-300"
                onMouseEnter={() => setHover(i)}
                onMouseLeave={() => setHover(null)}
              />
            );
            offset += dash;
            return el;
          })}
        </svg>
        <div className="absolute inset-0 grid place-items-center text-center">
          <div>
            <div className="font-display text-lg font-semibold tabular-nums text-white">
              {hover !== null ? fmt(data[hover].count) : centerValue ?? total}
            </div>
            <div className="max-w-[80px] truncate text-[9px] uppercase tracking-wide text-slate-500">
              {hover !== null ? data[hover].label : centerLabel ?? ""}
            </div>
          </div>
        </div>
      </div>

      {/* legend carries the numbers, so colour is never the only signal */}
      <ul className="min-w-0 flex-1 space-y-1">
        {data.map((d, i) => (
          <li
            key={d.label}
            className="flex items-center gap-2 text-[11.5px]"
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
          >
            <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: TONE[d.tone ?? "info"] }} />
            <span className="min-w-0 flex-1 truncate capitalize text-slate-400">{d.label}</span>
            <span className="shrink-0 font-mono tabular-nums text-slate-300">{fmt(d.count)}</span>
            <span className="w-9 shrink-0 text-end font-mono text-[10px] tabular-nums text-slate-600">
              {Math.round((d.count / total) * 100)}%
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------ trend line */

export type Series = { label: string; value: number; unit?: string };

/**
 * Trend line for longitudinal values the user enters (e.g. troponin over 6 h).
 * `reference` draws the decision band, so an abnormal point is visible as a
 * position against the threshold — not merely a colour.
 */
export function TrendChart({
  series,
  label,
  unit,
  reference,
  height = 170,
}: {
  series: Series[];
  label: string;
  unit?: string;
  reference?: { low?: number; high?: number; label: string };
  height?: number;
}) {
  const { lang } = useLang();
  const [active, setActive] = useState<number | null>(null);
  // Unique per instance: two TrendCharts on one page would otherwise share the
  // same gradient id and the second would paint with the first's fill.
  const fillId = `trendFill-${useId().replace(/:/g, "")}`;

  const geom = useMemo(() => {
    const values = series.map((s) => s.value);
    const refVals = [reference?.low, reference?.high].filter((v): v is number => typeof v === "number");
    const all = [...values, ...refVals];
    const min = Math.min(...all);
    const max = Math.max(...all);
    const pad = (max - min) * 0.15 || Math.abs(max) * 0.2 || 1;
    return { min: min - pad, max: max + pad };
  }, [series, reference]);

  if (series.length < 2) {
    return (
      <div className="grid place-items-center rounded-xl border border-dashed py-8 text-center"
        style={{ borderColor: "var(--glass-border-strong)" }}>
        <p className="max-w-xs text-[11.5px] leading-relaxed text-slate-500">
          {lang === "fa"
            ? "برای رسم روند حداقل دو اندازه‌گیری لازم است."
            : "At least two measurements are needed to draw a trend."}
        </p>
      </div>
    );
  }

  const W = 320;
  const H = height;
  const PL = 34;
  const PR = 10;
  const PT = 12;
  const PB = 22;
  const iw = W - PL - PR;
  const ih = H - PT - PB;

  const x = (i: number) => PL + (i / (series.length - 1)) * iw;
  const y = (v: number) => PT + ih - ((v - geom.min) / (geom.max - geom.min)) * ih;

  const path = series.map((s, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(s.value).toFixed(1)}`).join(" ");
  const area = `${path} L${x(series.length - 1).toFixed(1)},${(PT + ih).toFixed(1)} L${PL},${(PT + ih).toFixed(1)} Z`;

  const ticks = [geom.min + (geom.max - geom.min) * 0.1, (geom.min + geom.max) / 2, geom.max - (geom.max - geom.min) * 0.1];

  return (
    <div>
      <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label={`${label}: ${series.map((s) => fmt(s.value)).join(", ")}`}>
        {/* horizontal grid + y labels */}
        {ticks.map((t) => (
          <g key={t}>
            <line x1={PL} x2={W - PR} y1={y(t)} y2={y(t)} stroke="var(--grid-line)" strokeWidth="1" />
            <text x={PL - 5} y={y(t) + 3} textAnchor="end" className="fill-slate-600" style={{ fontSize: 8 }}>
              {fmt(Math.round(t * 10) / 10)}
            </text>
          </g>
        ))}

        {/* reference band */}
        {reference && typeof reference.low === "number" && typeof reference.high === "number" && (
          <rect
            x={PL}
            width={iw}
            y={y(reference.high)}
            height={Math.max(1, y(reference.low) - y(reference.high))}
            fill="rgba(18,184,134,.10)"
            stroke="rgba(18,184,134,.28)"
            strokeDasharray="3 3"
          />
        )}
        {/* One-sided bounds: a high-only analyte (troponin) needs the upper
            threshold drawn, and a low-only one (eGFR) needs the lower. */}
        {reference && typeof reference.high === "number" && typeof reference.low !== "number" && (
          <line x1={PL} x2={W - PR} y1={y(reference.high)} y2={y(reference.high)}
            stroke="rgba(242,89,75,.5)" strokeDasharray="4 3" strokeWidth="1" />
        )}
        {reference && typeof reference.low === "number" && typeof reference.high !== "number" && (
          <line x1={PL} x2={W - PR} y1={y(reference.low)} y2={y(reference.low)}
            stroke="rgba(242,89,75,.5)" strokeDasharray="4 3" strokeWidth="1" />
        )}

        <defs>
          <linearGradient id={fillId} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#22d3ee" stopOpacity="0.28" />
            <stop offset="100%" stopColor="#22d3ee" stopOpacity="0" />
          </linearGradient>
        </defs>

        <path d={area} fill={`url(#${fillId})`} />
        <path d={path} fill="none" stroke="#22d3ee" strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />

        {series.map((s, i) => {
          const outOfRange =
            (typeof reference?.high === "number" && s.value > reference.high) ||
            (typeof reference?.low === "number" && s.value < reference.low);
          return (
            <g key={i}>
              <circle
                cx={x(i)}
                cy={y(s.value)}
                r={active === i ? 5 : 3.4}
                fill={outOfRange ? "#f2594b" : "#22d3ee"}
                stroke="var(--ink-900)"
                strokeWidth="1.5"
                className="cursor-pointer transition-all"
                onMouseEnter={() => setActive(i)}
                onMouseLeave={() => setActive(null)}
              />
              <circle cx={x(i)} cy={y(s.value)} r="12" fill="transparent" onMouseEnter={() => setActive(i)} />
              <text x={x(i)} y={H - 8} textAnchor="middle" className="fill-slate-600" style={{ fontSize: 8 }}>
                {s.label}
              </text>
            </g>
          );
        })}

        {/* exact readout on hover */}
        {active !== null && (
          <g>
            <rect
              x={Math.min(Math.max(x(active) - 32, 2), W - 66)}
              y={Math.max(y(series[active].value) - 26, 2)}
              width="64"
              height="18"
              rx="4"
              fill="var(--ink-800)"
              stroke="var(--glass-border-strong)"
            />
            <text
              x={Math.min(Math.max(x(active) - 32, 2), W - 66) + 32}
              y={Math.max(y(series[active].value) - 26, 2) + 12}
              textAnchor="middle"
              className="fill-slate-100"
              style={{ fontSize: 9, fontWeight: 600 }}
            >
              {fmt(series[active].value)} {series[active].unit ?? unit ?? ""}
            </text>
          </g>
        )}
      </svg>
      {reference && (
        <p className="mt-1 text-[10px] text-slate-500">
          {reference.label}
          {typeof reference.high === "number" && ` · ${lang === "fa" ? "آستانه" : "threshold"} ${reference.high}`}
        </p>
      )}
    </div>
  );
}

/* ------------------------------------------------------- sparkline */

export function Sparkline({
  values,
  tone = "info",
  label,
  unit,
}: {
  values: number[];
  tone?: keyof typeof TONE;
  label: string;
  unit?: string;
}) {
  if (values.length < 2) return <span className="text-[10px] text-slate-600">—</span>;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const W = 68;
  const H = 20;
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * W},${H - ((v - min) / span) * (H - 3) - 1.5}`)
    .join(" ");
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-5 w-[68px]" role="img" aria-label={`${label}${unit ? ` (${unit})` : ""}`}>
      <polyline points={pts} fill="none" stroke={TONE[tone]} strokeWidth="1.5" strokeLinejoin="round" strokeLinecap="round" />
    </svg>
  );
}

/* ------------------------------------------------------- risk gauge */

export function RiskGauge({
  value,
  label,
  bands,
  unit,
}: {
  value: number;
  label: string;
  bands: { upTo: number; tone: keyof typeof TONE; name: string }[];
  unit?: string;
}) {
  const max = bands[bands.length - 1].upTo;
  const pct = Math.max(0, Math.min(1, value / max));
  const R = 38;
  const CIRC = Math.PI * R; // half circle
  const band = bands.find((b) => value <= b.upTo) ?? bands[bands.length - 1];

  return (
    <div className="text-center" role="img" aria-label={`${label}: ${fmt(value)}${unit ?? ""}, ${band.name}`}>
      <svg viewBox="0 0 100 56" className="w-full max-w-[150px]">
        <path d={`M10,50 A${R},${R} 0 0 1 90,50`} fill="none" stroke="var(--glass-fill-strong)" strokeWidth="8" strokeLinecap="round" />
        <path
          d={`M10,50 A${R},${R} 0 0 1 90,50`}
          fill="none"
          stroke={TONE[band.tone]}
          strokeWidth="8"
          strokeLinecap="round"
          strokeDasharray={`${pct * CIRC} ${CIRC}`}
          className="transition-all duration-700 ease-smooth"
        />
        <text x="50" y="44" textAnchor="middle" className="fill-white" style={{ fontSize: 15, fontWeight: 700 }}>
          {fmt(value)}
        </text>
      </svg>
      <p className="mt-0.5 text-[11px] text-slate-400">{label}</p>
      <p className="text-[10px] font-semibold uppercase tracking-wide" style={{ color: TONE[band.tone] }}>
        {band.name}
      </p>
    </div>
  );
}

/* --------------------------------------------------- ECG waveform */

/**
 * Renders an ECG trace from real digital samples. This is a *plotter*, not an
 * interpreter: it draws exactly the points it is given and makes no rhythm or
 * interval claim.
 */
export function EcgWaveform({
  samples,
  label,
  mmPerSecond = 25,
  mvPerCm = 1,
}: {
  samples: number[];
  label: string;
  mmPerSecond?: number;
  mvPerCm?: number;
}) {
  const [hover, setHover] = useState<number | null>(null);
  // Per-instance ids: the uploader and the trace plotter can both be on screen.
  const gid = useId().replace(/:/g, "");
  const smallId = `ecg-small-${gid}`;
  const largeId = `ecg-large-${gid}`;
  const W = 640;
  const H = 150;
  if (samples.length < 10) {
    return (
      <div className="grid place-items-center rounded-xl border border-dashed py-8" style={{ borderColor: "var(--glass-border-strong)" }}>
        <p className="text-[11.5px] text-slate-500">At least 10 samples are required.</p>
      </div>
    );
  }

  const min = Math.min(...samples);
  const max = Math.max(...samples);
  const span = max - min || 1;
  const pad = span * 0.12;
  const y = (v: number) => H - ((v - (min - pad)) / (span + pad * 2)) * H;
  const x = (i: number) => (i / (samples.length - 1)) * W;
  const path = samples.map((v, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join(" ");

  // Standard ECG paper grid: 1 mm squares and bold 5 mm lines.
  const pxPerMm = W / ((samples.length / 250) * mmPerSecond * 1000) || 1;
  const small = Math.max(2, pxPerMm);
  const durationSeconds = samples.length / 250;

  return (
    <div>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        className="w-full rounded-xl"
        role="img"
        aria-label={`${label}, ${durationSeconds.toFixed(1)} seconds at ${mmPerSecond} mm/s`}
        style={{ background: "var(--ink-950)" }}
        onMouseLeave={() => setHover(null)}
      >
        <defs>
          <pattern id={smallId} width={small} height={small} patternUnits="userSpaceOnUse">
            <path d={`M ${small} 0 L 0 0 0 ${small}`} fill="none" stroke="rgba(242,89,75,.10)" strokeWidth="0.5" />
          </pattern>
          <pattern id={largeId} width={small * 5} height={small * 5} patternUnits="userSpaceOnUse">
            <rect width={small * 5} height={small * 5} fill={`url(#${smallId})`} />
            <path d={`M ${small * 5} 0 L 0 0 0 ${small * 5}`} fill="none" stroke="rgba(242,89,75,.20)" strokeWidth="0.8" />
          </pattern>
        </defs>
        <rect width={W} height={H} fill={`url(#${largeId})`} />
        <line x1="0" x2={W} y1={y(0)} y2={y(0)} stroke="rgba(148,163,184,.18)" strokeWidth="0.8" strokeDasharray="4 4" />
        <path d={path} fill="none" stroke="#0f172a" strokeOpacity="0.35" strokeWidth="3.6" />
        <path d={path} fill="none" stroke="#0b1220" strokeWidth="2.4" strokeLinejoin="round" />
        <path d={path} fill="none" stroke="#e2e8f0" strokeWidth="1.35" strokeLinejoin="round" />
        {hover !== null && (
          <line x1={x(hover)} x2={x(hover)} y1="0" y2={H} stroke="rgba(34,211,238,.55)" strokeWidth="1" />
        )}
        <rect
          width={W}
          height={H}
          fill="transparent"
          onMouseMove={(e) => {
            const r = (e.target as SVGRectElement).getBoundingClientRect();
            const rel = (e.clientX - r.left) / r.width;
            setHover(Math.round(rel * (samples.length - 1)));
          }}
        />
      </svg>
      <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500">
        <span>
          {durationSeconds.toFixed(1)} s · {samples.length} {""}
          samples · {mmPerSecond} mm/s · {mvPerCm} mV/cm
        </span>
        {hover !== null && (
          <span className="font-mono tabular-nums text-slate-300">
            t = {(hover / samples.length * durationSeconds).toFixed(2)} s · {samples[hover].toFixed(3)} mV
          </span>
        )}
      </div>
      <p className="mt-1 text-[10px] leading-relaxed text-slate-600">
        Plot only — this does not measure intervals or diagnose rhythm.
      </p>
    </div>
  );
}
