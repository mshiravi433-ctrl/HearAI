"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { CitationChip } from "@/components/evidence";
import { api } from "@/lib/api";
import type { GraphEvidenceDoc } from "@/lib/types";

/* --------------------------------------------------------------- shapes */

type Side = {
  status: string;
  extracted: boolean;
  class: string | null;
  evidence_level: string | null;
  text_en: string | null;
  text_fa: string | null;
  source: string | null;
  source_document: GraphEvidenceDoc | null;
  caveat_en: string;
  caveat_fa: string;
};

type Row = {
  id: string;
  topic: { en: string; fa: string };
  population: { en: string; fa: string };
  alignment: string;
  status: string;
  status_label: { en: string; fa: string; meaning: { en: string; fa: string } };
  esc: Side;
  aha: Side;
  difference: { en: string | null; fa: string | null };
  expert_note_en: string;
  expert_note_fa: string;
  blocked_reason_en: string;
  blocked_reason_fa: string;
  documents: GraphEvidenceDoc[];
};

type Payload = {
  summary: {
    total: number;
    by_status: Record<string, number>;
    fully_compared: number;
    coverage_note_en: string;
    coverage_note_fa: string;
    extraction_status: string;
    known_limitation_en: string;
    known_limitation_fa: string;
    methods_en: string;
    methods_fa: string;
  };
  comparisons: Row[];
  class_systems: Record<string, unknown>;
};

const STATUS_STYLE: Record<string, { border: string; bg: string; text: string }> = {
  concordant: { border: "border-emerald-400/30", bg: "bg-emerald-400/[0.07]", text: "text-emerald-300" },
  partial: { border: "border-sky-400/30", bg: "bg-sky-400/[0.07]", text: "text-sky-300" },
  divergent: { border: "border-rose-400/30", bg: "bg-rose-400/[0.07]", text: "text-rose-300" },
  not_extracted: { border: "border-slate-400/20", bg: "bg-slate-400/[0.05]", text: "text-slate-400" },
  not_applicable: { border: "border-violet-400/25", bg: "bg-violet-400/[0.06]", text: "text-violet-300" },
  one_sided: { border: "border-amber-400/25", bg: "bg-amber-400/[0.06]", text: "text-amber-300" },
};

function StatusPill({ status, label }: { status: string; label: { en: string; fa: string } }) {
  const { lang } = useLang();
  const style = STATUS_STYLE[status] ?? STATUS_STYLE.not_extracted;
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border ${style.border} ${style.bg} ${style.text} px-2 py-0.5 text-[10.5px] font-medium`}
    >
      <span className="inline-block h-1 w-1 rounded-full bg-current" />
      {lang === "fa" ? label.fa : label.en}
    </span>
  );
}

function SideColumn({
  side,
  society,
  highlight,
}: {
  side: Side;
  society: string;
  highlight: "esc" | "aha";
}) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const accent = highlight === "esc" ? "var(--accent-cyan)" : "var(--accent-violet)";

  if (!side.extracted) {
    return (
      <div className="rounded-xl border border-dashed p-3" style={{ borderColor: "var(--glass-border)" }}>
        <div className="mb-1.5 flex items-center gap-1.5">
          <span className="h-1.5 w-1.5 rounded-full" style={{ background: accent }} />
          <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
            {society}
          </span>
        </div>
        <p className="text-[11.5px] leading-relaxed text-slate-500">
          {side.status === "not_a_guideline"
            ? fa
              ? "این سند راهنمای بالینی نیست."
              : "This document is not a clinical practice guideline."
            : side.status === "not_registered"
              ? fa
                ? "سندی از این انجمن در ثبت وجود ندارد."
                : "No document from this society is registered."
              : fa
                ? "توصیه هنوز استخراج نشده است."
                : "Recommendation not yet extracted."}
        </p>
      </div>
    );
  }

  const text = fa ? side.text_fa : side.text_en;
  return (
    <div className="rounded-xl border p-3" style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}>
      <div className="mb-2 flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5">
          <span className="h-1.5 w-1.5 rounded-full" style={{ background: accent }} />
          <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-400">
            {society}
          </span>
        </div>
        <div className="flex items-center gap-1">
          {side.class && (
            <span
              className="rounded px-1.5 py-[1px] font-mono text-[10px] font-semibold"
              style={{ background: `${accent}1f`, color: accent }}
            >
              {side.class}
            </span>
          )}
          {side.evidence_level ? (
            <span className="rounded bg-white/[0.06] px-1.5 py-[1px] font-mono text-[10px] text-slate-400">
              {side.evidence_level}
            </span>
          ) : (
            <span className="font-mono text-[9px] text-slate-600">
              {fa ? "سطح شواهد ثبت نشده" : "level not recorded"}
            </span>
          )}
        </div>
      </div>
      <p className="text-[11.5px] leading-relaxed text-slate-300">{text}</p>
      {side.caveat_en && (
        <p className="mt-2 border-l-2 border-amber-400/40 pl-2 text-[10.5px] leading-relaxed text-amber-200/75">
          {fa ? side.caveat_fa : side.caveat_en}
        </p>
      )}
      {side.source_document && (
        <div className="mt-2">
          <CitationChip doc={side.source_document} compact />
        </div>
      )}
    </div>
  );
}

/* ----------------------------------------------------------------- page */

export default function ComparePage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<Payload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api
      .graphComparisons()
      .then((res) => setData(res as unknown as Payload))
      .catch(() =>
        setError(fa ? "بارگذاری مقایسه‌ها ناموفق بود." : "Could not load the comparisons."),
      );
  }, [fa]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="mx-auto max-w-[1200px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "مقایسه راهنماها" : "Guideline comparison"}
        title={fa ? "ESC در برابر ACC/AHA" : "ESC vs ACC/AHA"}
        description={
          fa
            ? "توصیه‌های دو انجمن، کنار هم، با کلاس و سطح شواهد هر یک. آنچه استخراج نشده، به‌عنوان «استخراج‌نشده» نمایش داده می‌شود، نه «همسو»."
            : "The two societies' recommendations side by side, each with its own class and evidence level. What has not been transcribed is shown as not extracted — never as agreement."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "مرکز شواهد" : "Evidence centre", href: "/evidence" },
          { label: fa ? "مقایسه" : "Compare" },
        ]}
      />

      {error && <ErrorBox message={error} onRetry={load} />}
      {!data && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {data && (
        <>
          {/* ------------------------------------------------- coverage */}
          <GlassCard className="mb-5 !p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <h2 className="text-[12px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                  {fa ? "پوشش مقایسه" : "Comparison coverage"}
                </h2>
                <p className="mt-1.5 max-w-2xl text-[11.5px] leading-relaxed text-slate-400">
                  {fa ? data.summary.coverage_note_fa : data.summary.coverage_note_en}
                </p>
              </div>
              <div className="flex items-baseline gap-1.5">
                <span className="font-display text-[28px] font-semibold leading-none text-white">
                  {data.summary.fully_compared}
                </span>
                <span className="text-[12px] text-slate-500">/ {data.summary.total}</span>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap gap-1.5">
              {Object.entries(data.summary.by_status).map(([status, count]) => (
                <span
                  key={status}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-[10.5px] ${
                    STATUS_STYLE[status]?.border ?? "border-white/10"
                  } ${STATUS_STYLE[status]?.bg ?? ""} ${STATUS_STYLE[status]?.text ?? "text-slate-400"}`}
                >
                  {status.replace(/_/g, " ")}
                  <span className="font-mono opacity-70">{count}</span>
                </span>
              ))}
            </div>

            {data.summary.known_limitation_en && (
              <p className="mt-3 border-t pt-2.5 text-[11px] leading-relaxed text-amber-200/70"
                 style={{ borderColor: "var(--glass-border)" }}>
                {fa ? data.summary.known_limitation_fa : data.summary.known_limitation_en}
              </p>
            )}
          </GlassCard>

          {/* ---------------------------------------------------- comparisons */}
          <div className="space-y-4">
            {data.comparisons.map((row) => (
              <GlassCard key={row.id} className="!p-4">
                <div className="mb-3 flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <h3 className="text-[14px] font-semibold leading-snug text-white">
                      {fa ? row.topic.fa : row.topic.en}
                    </h3>
                    <p className="mt-1 text-[11px] text-slate-500">
                      <span className="uppercase tracking-wider">
                        {fa ? "جمعیت" : "Population"}:
                      </span>{" "}
                      {fa ? row.population.fa : row.population.en}
                    </p>
                  </div>
                  <StatusPill status={row.status} label={row.status_label} />
                </div>

                <div className="grid gap-2.5 md:grid-cols-2">
                  <SideColumn side={row.esc} society="ESC" highlight="esc" />
                  <SideColumn side={row.aha} society="ACC / AHA" highlight="aha" />
                </div>

                {row.difference.en && (
                  <div className="mt-3 rounded-xl border border-brand-cyan/20 bg-brand-cyan/[0.05] p-3">
                    <h4 className="mb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-brand-cyan/90">
                      {fa ? "تفاوت ثبت‌شده" : "Recorded difference"}
                    </h4>
                    <p className="text-[11.5px] leading-relaxed text-slate-300">
                      {fa ? row.difference.fa : row.difference.en}
                    </p>
                  </div>
                )}

                {(row.expert_note_en || row.blocked_reason_en) && (
                  <p className="mt-2.5 text-[11px] leading-relaxed text-slate-500">
                    {row.expert_note_en
                      ? fa
                        ? row.expert_note_fa
                        : row.expert_note_en
                      : fa
                        ? row.blocked_reason_fa
                        : row.blocked_reason_en}
                  </p>
                )}

                {row.status === "not_extracted" && (
                  <p className="mt-2.5 rounded-lg border border-slate-400/20 bg-slate-400/[0.04] px-2.5 py-1.5 text-[10.5px] leading-relaxed text-slate-400">
                    {row.status_label.meaning[fa ? "fa" : "en"]}
                  </p>
                )}

                {row.documents.length > 0 && (
                  <div className="mt-2.5 flex flex-wrap gap-1.5">
                    {row.documents.map((doc) => (
                      <CitationChip key={doc.id} doc={doc} compact />
                    ))}
                  </div>
                )}
              </GlassCard>
            ))}
          </div>

          {/* ------------------------------------------------------ methods */}
          {data.summary.methods_en && (
            <div className="mt-6 rounded-xl border p-3.5" style={{ borderColor: "var(--glass-border)" }}>
              <h2 className="mb-1.5 text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                {fa ? "روش" : "Method"}
              </h2>
              <p className="text-[11px] leading-relaxed text-slate-500">
                {fa ? data.summary.methods_fa : data.summary.methods_en}
              </p>
            </div>
          )}

          <div className="mt-4">
            <Link
              href="/evidence"
              className="text-[11.5px] text-brand-cyan transition hover:underline"
            >
              ← {fa ? "همه منابع تأییدشده" : "All verified sources"}
            </Link>
          </div>
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
