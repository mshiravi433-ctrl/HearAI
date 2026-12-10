"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { CitationCard, TierBadge, AuthorityNotice } from "@/components/evidence";
import { GRAPH_TEXT } from "@/lib/graph-i18n";
import type { GraphEvidenceDoc, GraphEvidenceList, GraphSchema } from "@/lib/types";

const TYPE_ORDER = ["guideline", "focused_update", "scientific_statement", "position_statement", "consensus"];

export default function EvidencePage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [data, setData] = useState<GraphEvidenceList | null>(null);
  const [schema, setSchema] = useState<GraphSchema | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState<string>("all");

  const load = useCallback(() => {
    setError(null);
    Promise.all([api.graphEvidence(), api.graphSchema()])
      .then(([evidence, sc]) => {
        setData(evidence);
        setSchema(sc);
      })
      .catch(() => setError(fa ? "بارگذاری شواهد ناموفق بود." : "Could not load the evidence registry."));
  }, [fa]);

  useEffect(() => {
    load();
  }, [load]);

  const filtered = useMemo(() => {
    if (!data) return [];
    const needle = query.trim().toLowerCase();
    return data.documents.filter((doc) => {
      if (typeFilter !== "all" && doc.type !== typeFilter) return false;
      if (!needle) return true;
      return (
        doc.title_en.toLowerCase().includes(needle) ||
        doc.title_fa.includes(query.trim()) ||
        doc.society.toLowerCase().includes(needle) ||
        doc.journal.toLowerCase().includes(needle) ||
        (doc.doi ?? "").includes(needle)
      );
    });
  }, [data, query, typeFilter]);

  const typeCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const doc of data?.documents ?? []) {
      counts[doc.type] = (counts[doc.type] ?? 0) + 1;
    }
    return counts;
  }, [data]);

  const byYear = useMemo(() => {
    const groups = new Map<number, GraphEvidenceDoc[]>();
    for (const doc of filtered) {
      const list = groups.get(doc.year) ?? [];
      list.push(doc);
      groups.set(doc.year, list);
    }
    return [...groups.entries()].sort((a, b) => b[0] - a[0]);
  }, [filtered]);

  return (
    <div className="mx-auto max-w-[1200px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? GRAPH_TEXT.evidenceEyebrow.fa : GRAPH_TEXT.evidenceEyebrow.en}
        title={fa ? GRAPH_TEXT.evidenceTitle.fa : GRAPH_TEXT.evidenceTitle.en}
        description={fa ? GRAPH_TEXT.evidenceDescription.fa : GRAPH_TEXT.evidenceDescription.en}
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? GRAPH_TEXT.evidenceTitle.fa : GRAPH_TEXT.evidenceTitle.en },
        ]}
      />

      <div className="mb-4 flex flex-wrap gap-2">
        <Link
          href="/evidence/compare"
          className="inline-flex items-center gap-1.5 rounded-lg border border-brand-cyan/30 bg-brand-cyan/[0.07] px-3 py-1.5 text-[11.5px] text-brand-cyan transition hover:bg-brand-cyan/15"
        >
          {fa ? "مقایسه ESC و ACC/AHA" : "Compare ESC vs ACC/AHA"} →
        </Link>
        <Link
          href="/graph"
          className="inline-flex items-center gap-1.5 rounded-lg border border-white/12 px-3 py-1.5 text-[11.5px] text-slate-300 transition hover:border-brand-cyan/40 hover:text-white"
        >
          {fa ? "گراف دانش" : "Knowledge graph"} →
        </Link>
      </div>

      <div className="mb-5">
        <AuthorityNotice />
      </div>

      {error && <ErrorBox message={error} onRetry={load} />}
      {!data && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {data && (
        <>
          {/* ---------------------------------------------------- filters */}
          <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center">
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                fa
                  ? "جستجو بر اساس عنوان، انجمن، مجله یا DOI…"
                  : "Search by title, society, journal or DOI…"
              }
              className="w-full rounded-xl border bg-white/[0.03] px-4 py-2.5 text-[13px] text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-brand-cyan/50 sm:max-w-md"
              style={{ borderColor: "var(--glass-border)" }}
              dir={fa ? "rtl" : "ltr"}
            />
            <div className="flex flex-wrap gap-1.5">
              <button
                onClick={() => setTypeFilter("all")}
                className={`rounded-full border px-2.5 py-1 text-[11px] transition ${
                  typeFilter === "all"
                    ? "border-brand-cyan/50 bg-brand-cyan/10 text-brand-cyan"
                    : "border-white/10 text-slate-400 hover:text-slate-200"
                }`}
              >
                {fa ? "همه" : "All"} ({data.count})
              </button>
              {TYPE_ORDER.filter((t) => typeCounts[t]).map((t) => (
                <button
                  key={t}
                  onClick={() => setTypeFilter(t)}
                  className={`rounded-full border px-2.5 py-1 text-[11px] transition ${
                    typeFilter === t
                      ? "border-brand-cyan/50 bg-brand-cyan/10 text-brand-cyan"
                      : "border-white/10 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {t.replace(/_/g, " ")} ({typeCounts[t]})
                </button>
              ))}
            </div>
          </div>

          {/* ------------------------------------------------ authority tiers */}
          {schema && (
            <GlassCard className="mb-5 !p-4">
              <h2 className="mb-3 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? "سلسله‌مراتب اعتبار سند" : "Document authority"}
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {Object.entries(schema.evidence_tiers).map(([key, value]) => (
                  <div key={key} className="flex items-start gap-2">
                    <TierBadge tier={key} size="xs" />
                    <p className="text-[10.5px] leading-relaxed text-slate-500">
                      {fa ? value.definition_fa : value.definition}
                    </p>
                  </div>
                ))}
              </div>
            </GlassCard>
          )}

          {/* ---------------------------------------------------- documents */}
          {byYear.length === 0 && (
            <p className="py-10 text-center text-[12.5px] text-slate-500">
              {fa ? "سندی با این مشخصات یافت نشد." : "No document matches that filter."}
            </p>
          )}

          <div className="space-y-6">
            {byYear.map(([year, docs]) => (
              <section key={year}>
                <h2 className="mb-2.5 flex items-center gap-2 font-display text-[15px] font-semibold text-slate-200">
                  <span className="font-mono text-[11px] text-slate-600">{year}</span>
                  <span className="h-px flex-1 bg-white/[0.06]" />
                  <span className="font-mono text-[10px] text-slate-600">{docs.length}</span>
                </h2>
                <div className="grid gap-3 md:grid-cols-2">
                  {docs.map((doc) => (
                    <CitationCard key={doc.id} doc={doc} />
                  ))}
                </div>
              </section>
            ))}
          </div>

          {/* --------------------------------------------------------- gaps */}
          {data.gaps.length > 0 && (
            <section className="mt-8">
              <h2 className="font-display text-[15px] font-semibold text-slate-200">
                {fa ? GRAPH_TEXT.gapsTitle.fa : GRAPH_TEXT.gapsTitle.en}
              </h2>
              <p className="mt-1 max-w-2xl text-[11.5px] leading-relaxed text-slate-500">
                {fa ? GRAPH_TEXT.gapsLead.fa : GRAPH_TEXT.gapsLead.en}
              </p>
              <ul className="mt-3 space-y-2">
                {data.gaps.map((gap) => (
                  <li
                    key={gap.id}
                    className="rounded-xl border border-amber-400/20 bg-amber-400/[0.04] p-3 text-[11.5px] leading-relaxed text-amber-100/80"
                  >
                    {fa ? gap.fa : gap.en}
                  </li>
                ))}
              </ul>
            </section>
          )}

          <p className="mt-6 rounded-xl border p-3 text-[10.5px] leading-relaxed text-slate-500"
             style={{ borderColor: "var(--glass-border)" }}>
            {fa ? data.registry_note_fa : data.registry_note_en}
          </p>
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
