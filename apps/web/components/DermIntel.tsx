"use client";

/**
 * Shared dermatology UI pieces.
 *
 * Two rules are enforced structurally rather than by convention:
 *
 * 1. **`GapBadge` is the only way to render an empty value.** There is no path
 *    that leaves a field blank, because a blank field reads as "normal" when it
 *    usually means "not sourced". Pass the value; if it is missing the badge
 *    says which kind of missing it is.
 * 2. **`StatusPill` never uses colour alone.** Every state carries its own word.
 *
 * Nothing here computes a clinical value. The components render what the API
 * returns, including the API's own reasons for returning nothing.
 */

import { useState } from "react";
import { useLang } from "./LangProvider";
import type { PopulationRow, SourceRecord } from "@/lib/derm-api";

/* ------------------------------------------------------------------ gaps */

export type GapKind = "no_data" | "not_addressed" | "declared_gap" | "unreachable" | "not_covered";

const GAP_COPY: Record<GapKind, { en: string; fa: string; tone: string }> = {
  no_data: {
    en: "No data — absence of evidence, not evidence of safety",
    fa: "داده‌ای نیست — نبودِ شواهد، نه شواهدِ ایمنی",
    tone: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  },
  not_addressed: {
    en: "Not addressed by the source",
    fa: "منبع به آن نپرداخته",
    tone: "border-slate-500/30 bg-slate-500/10 text-slate-300",
  },
  declared_gap: {
    en: "Declared gap — left empty on purpose",
    fa: "شکاف اعلام‌شده — تعمداً خالی",
    tone: "border-slate-500/30 bg-slate-500/10 text-slate-300",
  },
  unreachable: {
    en: "Source unreachable — nothing was fetched",
    fa: "منبع نادرسترس — چیزی دریافت نشد",
    tone: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  },
  not_covered: {
    en: "Not covered in this build",
    fa: "در این نسخه پوشش داده نشده",
    tone: "border-slate-500/30 bg-slate-500/10 text-slate-300",
  },
};

export function GapBadge({ kind, detail }: { kind: GapKind; detail?: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const copy = GAP_COPY[kind];
  return (
    <span
      className={`inline-flex flex-wrap items-center gap-1.5 rounded-md border px-2 py-1 text-[11px] leading-snug ${copy.tone}`}
      title={detail ?? undefined}
    >
      <span className="font-semibold">{fa ? "شکاف" : "Gap"}</span>
      <span className="opacity-90">{fa ? copy.fa : copy.en}</span>
    </span>
  );
}

/** Renders `value`, or a `GapBadge` when the value is absent. */
export function ValueOrGap({
  value,
  kind = "no_data",
  className = "",
}: {
  value?: string | null;
  kind?: GapKind;
  className?: string;
}) {
  if (value && value.trim()) return <span className={className}>{value}</span>;
  return <GapBadge kind={kind} />;
}

/* ------------------------------------------------------------------ pills */

const STATUS_TONE: Record<string, string> = {
  api_reachable: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  // Reachable HTML with parsable sections but no documented API. Distinct from
  // `api_reachable` on purpose: the parser can break on a layout change, so the
  // reader is told the guarantee is weaker.
  page_reachable: "border-teal-500/30 bg-teal-500/10 text-teal-300",
  integrated: "border-cyan-500/30 bg-cyan-500/10 text-cyan-300",
  search_only: "border-slate-500/30 bg-slate-500/10 text-slate-300",
  blocked_egress: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  requires_licence: "border-amber-500/30 bg-amber-500/10 text-amber-300",
};

export function StatusPill({ status, label }: { status: string; label?: string }) {
  const tone = STATUS_TONE[status] ?? "border-slate-500/30 bg-slate-500/10 text-slate-300";
  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2 py-0.5 font-mono text-[10.5px] ${tone}`}
    >
      {/* A dot plus the word: colour is never the only signal. */}
      <span className="h-1 w-1 rounded-full bg-current" aria-hidden />
      {label ?? status.replace(/_/g, " ")}
    </span>
  );
}

/* ------------------------------------------------------------------ matrix */

const POP_LABEL: Record<string, { en: string; fa: string }> = {
  neonate: { en: "Neonate (0–28 d)", fa: "نوزاد (۰–۲۸ روز)" },
  under_1: { en: "Infant < 1 y", fa: "شیرخوار زیر ۱ سال" },
  "1_2": { en: "1–2 y", fa: "۱–۲ سال" },
  "2_5": { en: "2–5 y", fa: "۲–۵ سال" },
  "5_10": { en: "5–10 y", fa: "۵–۱۰ سال" },
  "10_14": { en: "10–14 y", fa: "۱۰–۱۴ سال" },
  over_14: { en: "14–18 y", fa: "۱۴–۱۸ سال" },
  adult: { en: "Adult", fa: "بزرگسال" },
  elderly: { en: "Elderly", fa: "سالمند" },
  preg_t1: { en: "Pregnancy T1", fa: "بارداری سه‌ماههٔ اول" },
  preg_t2: { en: "Pregnancy T2", fa: "بارداری سه‌ماههٔ دوم" },
  preg_t3: { en: "Pregnancy T3", fa: "بارداری سه‌ماههٔ سوم" },
  breastfeeding: { en: "Breastfeeding", fa: "شیردهی" },
};

const ROW_TONE: Record<PopulationRow["status"], string> = {
  label_addressed: "border-l-emerald-500/50",
  kb_only: "border-l-cyan-500/50",
  no_data: "border-l-amber-500/50",
  not_addressed: "border-l-slate-600",
};

export function DosingMatrix({ rows, source }: { rows: PopulationRow[]; source?: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";

  return (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-left text-[12px]">
        <thead>
          <tr className="border-b border-white/10 text-[10.5px] uppercase tracking-wider text-slate-500">
            <th className="py-2 pr-3 font-semibold">{fa ? "جمعیت" : "Population"}</th>
            <th className="py-2 pr-3 font-semibold">{fa ? "وضعیت" : "Status"}</th>
            <th className="py-2 font-semibold">{fa ? "آنچه منبع می‌گوید" : "What the source says"}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const label = POP_LABEL[row.population] ?? { en: row.label, fa: row.label };
            const detail = fa ? row.detail_fa : row.detail_en;
            return (
              <tr key={row.population} className={`border-b border-white/[0.06] border-l-2 ${ROW_TONE[row.status]}`}>
                <td className="py-2 pl-2 pr-3 font-medium text-slate-200">{fa ? label.fa : label.en}</td>
                <td className="py-2 pr-3">
                  {row.status === "label_addressed" && (
                    <StatusPill status="integrated" label={fa ? "برچسب پاسخ داده" : "label addressed"} />
                  )}
                  {row.status === "kb_only" && (
                    <StatusPill status="integrated" label={fa ? "فقط پایگاه دانش" : "KB only"} />
                  )}
                  {row.status === "no_data" && (
                    <span className="font-mono text-[10.5px] text-amber-300">{fa ? "بدون داده" : "no data"}</span>
                  )}
                  {row.status === "not_addressed" && (
                    <span className="font-mono text-[10.5px] text-slate-500">
                      {fa ? "بررسی‌نشده" : "not addressed"}
                    </span>
                  )}
                </td>
                <td className={`py-2 ${row.status === "not_addressed" ? "text-slate-500" : "text-slate-300"}`}>
                  {detail?.trim() ? detail : <GapBadge kind={row.status === "no_data" ? "no_data" : "not_addressed"} />}
                  {row.source_section && (
                    <span className="ml-1.5 font-mono text-[10px] text-slate-600">[{row.source_section}]</span>
                  )}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
        {fa
          ? "«بررسی‌نشده» یعنی برچسب آن جمعیت را نام نمی‌برد — نه اینکه ایمن است. دوز بزرگسال هرگز به کودک تعمیم داده نمی‌شود."
          : "“Not addressed” means the label does not name that population — not that it is safe. Adult doses are never extrapolated to children."}
        {source && <span className="ml-1 text-slate-600">· {source}</span>}
      </p>
    </div>
  );
}

/* ------------------------------------------------------------------ sources */

export function SourceTable({ sources }: { sources: SourceRecord[] }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [filter, setFilter] = useState<string>("");

  const buckets = Array.from(new Set(sources.map((s) => s.status)));
  const shown = filter ? sources.filter((s) => s.status === filter) : sources;

  return (
    <div>
      <div className="mb-3 flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => setFilter("")}
          className={`rounded-md border px-2 py-1 text-[11px] transition ${
            filter === "" ? "border-white/25 bg-white/10 text-white" : "border-white/10 text-slate-400 hover:text-slate-200"
          }`}
        >
          {fa ? "همه" : "All"} ({sources.length})
        </button>
        {buckets.map((b) => (
          <button
            key={b}
            type="button"
            onClick={() => setFilter(b)}
            className={`rounded-md border px-2 py-1 text-[11px] transition ${
              filter === b ? "border-white/25 bg-white/10 text-white" : "border-white/10 text-slate-400 hover:text-slate-200"
            }`}
          >
            {b.replace(/_/g, " ")} ({sources.filter((s) => s.status === b).length})
          </button>
        ))}
      </div>

      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-left text-[11.5px]">
          <thead>
            <tr className="border-b border-white/10 text-[10px] uppercase tracking-wider text-slate-500">
              <th className="py-2 pr-3 font-semibold">{fa ? "منبع" : "Source"}</th>
              <th className="py-2 pr-3 font-semibold">{fa ? "وضعیت" : "Status"}</th>
              <th className="py-2 pr-3 font-semibold">{fa ? "مجوز" : "Licence"}</th>
              <th className="py-2 font-semibold">{fa ? "محدودیت" : "Caveat"}</th>
            </tr>
          </thead>
          <tbody>
            {shown.map((s) => (
              <tr key={s.id} className="border-b border-white/[0.06] align-top">
                <td className="py-2 pr-3">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[11px] text-slate-200">{s.id}</span>
                    <span className="rounded bg-white/5 px-1 py-0.5 text-[9.5px] text-slate-500">{s.jurisdiction}</span>
                  </div>
                  <div className="mt-0.5 text-[10.5px] text-slate-500">{s.kind.replace(/_/g, " ")}</div>
                </td>
                <td className="py-2 pr-3">
                  <StatusPill status={s.status} />
                </td>
                <td className="py-2 pr-3 text-[10.5px] text-slate-400">{s.licence}</td>
                <td className="py-2 text-[10.5px] leading-snug text-slate-500">{fa ? s.caveats_fa : s.caveats_en}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
