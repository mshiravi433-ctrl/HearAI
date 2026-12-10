"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useSearchParams } from "next/navigation";
import Link from "next/link";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { GraphCanvas } from "@/components/GraphCanvas";
import {
  AuthorityNotice,
  CitationChip,
  EvidenceStack,
  TierBadge,
} from "@/components/evidence";
import { GRAPH_TEXT } from "@/lib/graph-i18n";
import type {
  GraphEdge,
  GraphFocus,
  GraphNode,
  GraphPathResult,
  GraphSchema,
  GraphStats,
} from "@/lib/types";

/** Seed concepts shown before the user searches — one per major domain. */
const SUGGESTIONS: { id: string; en: string; fa: string }[] = [
  { id: "disease:hfpef", en: "HFpEF", fa: "HFpEF" },
  { id: "rf:hypertension", en: "Hypertension", fa: "فشار خون بالا" },
  { id: "disease:stemi", en: "STEMI", fa: "STEMI" },
  { id: "disease:af", en: "Atrial fibrillation", fa: "فیبریلاسیون دهلیزی" },
  { id: "disease:hcm", en: "HCM", fa: "HCM" },
  { id: "mech:atherosclerosis", en: "Atherosclerosis", fa: "آترواسکلروز" },
  { id: "disease:severe-as", en: "Aortic stenosis", fa: "تنگی آئورت" },
  { id: "gene:MYBPC3", en: "MYBPC3", fa: "MYBPC3" },
];

const KIND_LABEL: Record<string, { en: string; fa: string }> = {
  disease: { en: "Disease", fa: "بیماری" },
  mechanism: { en: "Mechanism", fa: "مکانیسم" },
  pathway: { en: "Pathway", fa: "مسیر" },
  gene: { en: "Gene", fa: "ژن" },
  drug_class: { en: "Drug class", fa: "گروه دارویی" },
  procedure: { en: "Procedure", fa: "اقدام" },
  biomarker: { en: "Biomarker", fa: "بیومارکر" },
  ecg_finding: { en: "ECG", fa: "نوار قلب" },
  echo_finding: { en: "Echo", fa: "اکو" },
  imaging_finding: { en: "Imaging", fa: "تصویربرداری" },
  anatomy: { en: "Anatomy", fa: "آناتومی" },
  symptom: { en: "Symptom", fa: "علامت" },
  sign: { en: "Sign", fa: "نشانه" },
  risk_factor: { en: "Risk factor", fa: "عامل خطر" },
  complication: { en: "Complication", fa: "عوارض" },
  prognostic_factor: { en: "Prognosis", fa: "پیش‌آگهی" },
};

function GraphPageInner() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [stats, setStats] = useState<GraphStats | null>(null);
  const [schema, setSchema] = useState<GraphSchema | null>(null);
  const [focus, setFocus] = useState<GraphFocus | null>(null);
  const searchParams = useSearchParams();
  // Deep links from unified search and from other pages arrive as
  // /graph?focus=<node id>. Without this the links would land on the default
  // node and look broken, so the parameter is read once at mount.
  const linkedFocus = searchParams.get("focus");
  const [selectedId, setSelectedId] = useState<string>(linkedFocus || "disease:hfpef");
  const [depth, setDepth] = useState(1);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<GraphNode[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Mechanism explorer
  const [fromId, setFromId] = useState("rf:hypertension");
  const [toId, setToId] = useState("disease:hfpef");
  const [mode, setMode] = useState<"mechanism" | "shortest">("mechanism");
  const [traced, setTraced] = useState<GraphPathResult | null>(null);
  const [tracing, setTracing] = useState(false);

  useEffect(() => {
    let alive = true;
    Promise.all([api.graphStats(), api.graphSchema()])
      .then(([s, sc]) => {
        if (!alive) return;
        setStats(s);
        setSchema(sc);
      })
      .catch(() => alive && setStats(null));
    return () => {
      alive = false;
    };
  }, []);

  const loadFocus = useCallback(
    (id: string, d: number) => {
      setLoading(true);
      setError(null);
      api
        .graphFocus(id, d)
        .then((res) => setFocus(res))
        .catch(() => setError(fa ? "بارگذاری گراف ناموفق بود." : "Could not load the graph."))
        .finally(() => setLoading(false));
    },
    [fa],
  );

  useEffect(() => {
    loadFocus(selectedId, depth);
  }, [selectedId, depth, loadFocus]);

  // Debounced search
  useEffect(() => {
    const trimmed = query.trim();
    if (trimmed.length < 2) {
      setResults([]);
      return;
    }
    const handle = window.setTimeout(() => {
      api
        .graphNodes({ q: trimmed, limit: 8 })
        .then((res) => setResults(res.nodes))
        .catch(() => setResults([]));
    }, 220);
    return () => window.clearTimeout(handle);
  }, [query]);

  const trace = useCallback(() => {
    if (!fromId || !toId) return;
    setTracing(true);
    setTraced(null);
    api
      .graphPath(fromId, toId, { mode, maxHops: 5 })
      .then(setTraced)
      .catch(() => setTraced(null))
      .finally(() => setTracing(false));
  }, [fromId, toId, mode]);

  const nodeMap = useMemo(() => {
    const map = new Map<string, GraphNode>();
    for (const node of focus?.nodes ?? []) map.set(node.id, node);
    return map;
  }, [focus]);

  const grouped = useMemo(() => {
    if (!focus) return null;
    const outgoing = focus.edges.filter((e) => e.source === focus.focus.id);
    const incoming = focus.edges.filter((e) => e.target === focus.focus.id);
    const other = focus.edges.filter(
      (e) => e.source !== focus.focus.id && e.target !== focus.focus.id,
    );
    return { outgoing, incoming, other };
  }, [focus]);

  return (
    <div className="mx-auto max-w-[1400px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? GRAPH_TEXT.graphEyebrow.fa : GRAPH_TEXT.graphEyebrow.en}
        title={fa ? GRAPH_TEXT.graphTitle.fa : GRAPH_TEXT.graphTitle.en}
        description={
          fa ? GRAPH_TEXT.graphDescription.fa : GRAPH_TEXT.graphDescription.en
        }
        breadcrumb={[{ label: fa ? "میزکار" : "Workspace", href: "/" }, { label: fa ? GRAPH_TEXT.graphTitle.fa : GRAPH_TEXT.graphTitle.en }]}
      />

      {/* ---------------------------------------------------- coverage strip */}
      {stats && (
        <div className="mb-5 grid grid-cols-2 gap-2 sm:grid-cols-4">
          {[
            { value: stats.nodes, label: fa ? GRAPH_TEXT.nodes.fa : GRAPH_TEXT.nodes.en },
            { value: stats.edges, label: fa ? GRAPH_TEXT.edges.fa : GRAPH_TEXT.edges.en },
            { value: stats.documents, label: fa ? GRAPH_TEXT.documents.fa : GRAPH_TEXT.documents.en },
            { value: stats.guidelines, label: fa ? GRAPH_TEXT.guidelines.fa : GRAPH_TEXT.guidelines.en },
          ].map((item) => (
            <GlassCard key={item.label} className="!p-3">
              <div className="font-display text-[20px] font-semibold leading-none text-white">
                {item.value}
              </div>
              <div className="mt-1 text-[10.5px] uppercase tracking-wider text-slate-500">
                {item.label}
              </div>
            </GlassCard>
          ))}
        </div>
      )}

      {/* ---------------------------------------------------------- search */}
      <div className="relative mb-5">
        <input
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          placeholder={fa ? GRAPH_TEXT.searchPlaceholder.fa : GRAPH_TEXT.searchPlaceholder.en}
          className="w-full rounded-xl border bg-white/[0.03] px-4 py-3 text-[13.5px] text-slate-100 outline-none transition placeholder:text-slate-600 focus:border-brand-cyan/50"
          style={{ borderColor: "var(--glass-border)" }}
          dir={fa ? "rtl" : "ltr"}
        />
        {results.length > 0 && (
          <div className="absolute inset-x-0 top-full z-20 mt-1.5 overflow-hidden rounded-xl border bg-[var(--ink-900)]/95 shadow-2xl backdrop-blur-xl"
               style={{ borderColor: "var(--glass-border-strong)" }}>
            {results.map((node) => (
              <button
                key={node.id}
                onClick={() => {
                  setSelectedId(node.id);
                  setQuery("");
                  setResults([]);
                }}
                className="flex w-full items-center justify-between gap-3 px-4 py-2.5 text-start transition hover:bg-white/[0.06]"
              >
                <span className="min-w-0">
                  <span className="block truncate text-[12.5px] text-slate-200">
                    {fa ? node.fa : node.en}
                  </span>
                  <span className="font-mono text-[9.5px] uppercase tracking-wide text-slate-600">
                    {KIND_LABEL[node.kind]?.[lang] ?? node.kind}
                  </span>
                </span>
                <span className="shrink-0 font-mono text-[9px] text-slate-700">{node.id}</span>
              </button>
            ))}
          </div>
        )}
      </div>

      <div className="mb-5 flex flex-wrap gap-1.5">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.id}
            onClick={() => setSelectedId(s.id)}
            className={`rounded-full border px-2.5 py-1 text-[11px] transition ${
              selectedId === s.id
                ? "border-brand-cyan/50 bg-brand-cyan/10 text-brand-cyan"
                : "border-white/10 text-slate-400 hover:border-white/20 hover:text-slate-200"
            }`}
          >
            {fa ? s.fa : s.en}
          </button>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        {/* ------------------------------------------------------- canvas */}
        <div className="space-y-4">
          {loading && (
            <div className="grid h-[520px] place-items-center rounded-xl border" style={{ borderColor: "var(--glass-border)" }}>
              <Spinner label={fa ? "در حال ساخت گراف…" : "Building the graph…"} />
            </div>
          )}
          {error && <ErrorBox message={error} onRetry={() => loadFocus(selectedId, depth)} />}
          {!loading && !error && focus && (
            <>
              <GraphCanvas
                nodes={focus.nodes}
                edges={focus.edges}
                focusId={focus.focus.id}
                onSelect={(node) => setSelectedId(node.id)}
              />
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] text-slate-500">
                  {fa ? GRAPH_TEXT.depth.fa : GRAPH_TEXT.depth.en}
                </span>
                {[1, 2].map((d) => (
                  <button
                    key={d}
                    onClick={() => setDepth(d)}
                    className={`rounded-md border px-2 py-0.5 text-[11px] transition ${
                      depth === d
                        ? "border-brand-cyan/50 bg-brand-cyan/10 text-brand-cyan"
                        : "border-white/10 text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {d}
                  </button>
                ))}
                <span className="ms-auto text-[10.5px] text-slate-600">
                  {focus.nodes.length} {fa ? GRAPH_TEXT.nodes.fa : GRAPH_TEXT.nodes.en} ·{" "}
                  {focus.edges.length} {fa ? GRAPH_TEXT.edges.fa : GRAPH_TEXT.edges.en}
                </span>
              </div>
            </>
          )}

          {/* ----------------------------------------------- tier legend */}
          {schema && (
            <GlassCard className="!p-4">
              <h3 className="mb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? GRAPH_TEXT.tierLegend.fa : GRAPH_TEXT.tierLegend.en}
              </h3>
              <dl className="space-y-2">
                {Object.entries(schema.evidence_tiers).map(([key, value]) => (
                  <div key={key} className="flex items-start gap-2.5">
                    <dt className="shrink-0 pt-0.5">
                      <TierBadge tier={key} size="xs" />
                    </dt>
                    <dd className="text-[11px] leading-relaxed text-slate-400">
                      {fa ? value.definition_fa : value.definition}
                    </dd>
                  </div>
                ))}
              </dl>
            </GlassCard>
          )}
        </div>

        {/* ----------------------------------------------------- side panel */}
        <div className="space-y-4">
          {focus && (
            <GlassCard className="!p-4">
              <div className="mb-1 flex flex-wrap items-center gap-1.5">
                <span className="rounded bg-white/[0.06] px-1.5 py-[1px] font-mono text-[9px] uppercase tracking-wider text-slate-400">
                  {KIND_LABEL[focus.focus.kind]?.[lang] ?? focus.focus.kind}
                </span>
                <span className="font-mono text-[9px] text-slate-700">{focus.focus.id}</span>
              </div>
              <h2 className="text-[16px] font-semibold leading-snug text-white">
                {fa ? focus.focus.fa : focus.focus.en}
              </h2>
              <p className="mt-1 text-[11.5px] text-slate-500">
                {focus.edges.length}{" "}
                {fa ? GRAPH_TEXT.relationships.fa : GRAPH_TEXT.relationships.en}
              </p>
              {focus.focus.seed_ref && focus.focus.kind === "disease" && (
                <Link
                  href={`/diseases/${focus.focus.slug}`}
                  className="mt-2.5 inline-flex items-center gap-1 rounded-lg border border-brand-cyan/30 bg-brand-cyan/[0.07] px-2.5 py-1 text-[11px] text-brand-cyan transition hover:bg-brand-cyan/15"
                >
                  {fa ? "پرونده کامل بیماری" : "Full disease record"} →
                </Link>
              )}
            </GlassCard>
          )}

          {grouped && focus && (
            <GlassCard className="!p-4">
              <h3 className="mb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? GRAPH_TEXT.outgoing.fa : GRAPH_TEXT.outgoing.en}
              </h3>
              {grouped.outgoing.length === 0 && grouped.incoming.length === 0 ? (
                <p className="text-[11.5px] text-slate-500">
                  {fa ? GRAPH_TEXT.noRelationships.fa : GRAPH_TEXT.noRelationships.en}
                </p>
              ) : (
                <ul className="space-y-2">
                  {[...grouped.outgoing, ...grouped.incoming].slice(0, 14).map((edge, index) => {
                    const isOut = edge.source === focus.focus.id;
                    const otherId = isOut ? edge.target : edge.source;
                    const other = nodeMap.get(otherId);
                    const relation = schema?.edge_kinds[edge.kind];
                    return (
                      <li key={`${edge.source}-${edge.target}-${index}`}>
                        <button
                          onClick={() => other && setSelectedId(other.id)}
                          className="w-full rounded-lg border p-2.5 text-start transition hover:border-brand-cyan/35"
                          style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}
                        >
                          <div className="flex items-start justify-between gap-2">
                            <div className="min-w-0">
                              <div className="mb-0.5 font-mono text-[9px] uppercase tracking-wide text-slate-600">
                                {isOut ? "→" : "←"}{" "}
                                {relation ? (fa ? relation.fa : relation.en) : edge.kind}
                              </div>
                              <div className="truncate text-[12px] text-slate-200">
                                {other ? (fa ? other.fa : other.en) : otherId}
                              </div>
                            </div>
                            <TierBadge tier={edge.tier} size="xs" />
                          </div>
                          {edge.evidence && edge.evidence.length > 0 && (
                            <div className="mt-1.5 flex flex-wrap gap-1">
                              {edge.evidence.slice(0, 2).map((doc) => (
                                <CitationChip key={doc.id} doc={doc} compact />
                              ))}
                            </div>
                          )}
                        </button>
                      </li>
                    );
                  })}
                </ul>
              )}
            </GlassCard>
          )}

          {/* ------------------------------------------- mechanism explorer */}
          <GlassCard className="!p-4">
            <h3 className="text-[12px] font-semibold text-slate-200">
              {fa ? GRAPH_TEXT.mechanismExplorer.fa : GRAPH_TEXT.mechanismExplorer.en}
            </h3>
            <p className="mt-1 text-[11px] leading-relaxed text-slate-500">
              {fa ? GRAPH_TEXT.mechanismExplorerDesc.fa : GRAPH_TEXT.mechanismExplorerDesc.en}
            </p>

            <div className="mt-3 space-y-2">
              <label className="block">
                <span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">
                  {fa ? GRAPH_TEXT.from.fa : GRAPH_TEXT.from.en}
                </span>
                <select
                  value={fromId}
                  onChange={(e) => setFromId(e.target.value)}
                  className="w-full rounded-lg border bg-white/[0.04] px-2.5 py-1.5 text-[11.5px] text-slate-200 outline-none"
                  style={{ borderColor: "var(--glass-border)" }}
                >
                  {(focus?.nodes ?? []).map((n) => (
                    <option key={n.id} value={n.id} className="bg-[var(--ink-900)]">
                      {fa ? n.fa : n.en}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">
                  {fa ? GRAPH_TEXT.to.fa : GRAPH_TEXT.to.en}
                </span>
                <select
                  value={toId}
                  onChange={(e) => setToId(e.target.value)}
                  className="w-full rounded-lg border bg-white/[0.04] px-2.5 py-1.5 text-[11.5px] text-slate-200 outline-none"
                  style={{ borderColor: "var(--glass-border)" }}
                >
                  {(focus?.nodes ?? []).map((n) => (
                    <option key={n.id} value={n.id} className="bg-[var(--ink-900)]">
                      {fa ? n.fa : n.en}
                    </option>
                  ))}
                </select>
              </label>
              <div className="flex gap-1.5">
                {(["mechanism", "shortest"] as const).map((m) => (
                  <button
                    key={m}
                    onClick={() => setMode(m)}
                    className={`flex-1 rounded-md border px-2 py-1 text-[10.5px] transition ${
                      mode === m
                        ? "border-brand-cyan/50 bg-brand-cyan/10 text-brand-cyan"
                        : "border-white/10 text-slate-500 hover:text-slate-300"
                    }`}
                  >
                    {m === "mechanism"
                      ? fa
                        ? GRAPH_TEXT.modeMechanism.fa
                        : GRAPH_TEXT.modeMechanism.en
                      : fa
                        ? GRAPH_TEXT.modeShortest.fa
                        : GRAPH_TEXT.modeShortest.en}
                  </button>
                ))}
              </div>
              <button
                onClick={trace}
                disabled={tracing}
                className="w-full rounded-lg border border-brand-cyan/40 bg-brand-cyan/10 px-3 py-1.5 text-[11.5px] font-medium text-brand-cyan transition hover:bg-brand-cyan/20 disabled:opacity-50"
              >
                {tracing
                  ? fa
                    ? GRAPH_TEXT.tracing.fa
                    : GRAPH_TEXT.tracing.en
                  : fa
                    ? GRAPH_TEXT.trace.fa
                    : GRAPH_TEXT.trace.en}
              </button>
            </div>

            {traced && (
              <div className="mt-3.5 border-t pt-3" style={{ borderColor: "var(--glass-border)" }}>
                {traced.found && traced.steps ? (
                  <>
                    <div className="mb-2 flex flex-wrap items-center gap-1.5">
                      <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                        {traced.hops} {fa ? GRAPH_TEXT.hops.fa : GRAPH_TEXT.hops.en}
                      </span>
                      <span className="text-slate-700">·</span>
                      <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                        {fa ? GRAPH_TEXT.weakestLink.fa : GRAPH_TEXT.weakestLink.en}
                      </span>
                      <TierBadge tier={traced.weakest_tier ?? "hypothesis"} size="xs" />
                    </div>
                    <ol className="space-y-2">
                      {traced.steps.map((step, index) => (
                        <li key={`${step.from.id}-${step.to.id}-${index}`}>
                          <div className="rounded-lg border p-2" style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}>
                            <div className="mb-1 text-[11px] font-medium text-slate-200">
                              {fa ? step.from.fa : step.from.en}
                            </div>
                            <div className="mb-1 font-mono text-[9px] uppercase tracking-wide text-brand-cyan/80">
                              ↓ {fa ? step.relationship_fa : step.relationship_en}
                            </div>
                            <div className="text-[11px] text-slate-300">
                              {fa ? step.to.fa : step.to.en}
                            </div>
                            <div className="mt-1.5">
                              <EvidenceStack
                                tier={step.tier}
                                certainty={step.certainty}
                                documents={step.evidence}
                              />
                            </div>
                          </div>
                        </li>
                      ))}
                    </ol>
                    <p className="mt-2 rounded-lg border border-amber-400/20 bg-amber-400/[0.06] px-2.5 py-1.5 text-[10.5px] leading-relaxed text-amber-200/90">
                      {fa ? traced.caveat_fa : traced.caveat_en}
                    </p>
                  </>
                ) : (
                  <div className="rounded-lg border border-rose-400/25 bg-rose-400/[0.06] p-2.5">
                    <p className="text-[11px] text-rose-200/90">
                      {fa ? GRAPH_TEXT.noPath.fa : GRAPH_TEXT.noPath.en}
                    </p>
                    <p className="mt-1 text-[10px] text-rose-300/60">
                      {fa ? GRAPH_TEXT.noPathNote.fa : GRAPH_TEXT.noPathNote.en}
                    </p>
                  </div>
                )}
              </div>
            )}
          </GlassCard>

          <AuthorityNotice />

          {stats && (
            <p className="text-[10.5px] leading-relaxed text-slate-600">
              <span className="uppercase tracking-wider">
                {fa ? GRAPH_TEXT.reviewStatusLabel.fa : GRAPH_TEXT.reviewStatusLabel.en}:{" "}
              </span>
              {stats.review_status}
              <br />
              {fa ? GRAPH_TEXT.reviewStatusNote.fa : GRAPH_TEXT.reviewStatusNote.en}
            </p>
          )}
        </div>
      </div>

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}


/**
 * `useSearchParams` opts the page out of static prerendering unless it sits
 * inside a Suspense boundary. The fallback is a real loading state rather than
 * null, so a slow graph fetch does not flash an empty page.
 */
export default function GraphPage() {
  return (
    <Suspense
      fallback={
        <div className="grid h-[60vh] place-items-center">
          <Spinner label="…" />
        </div>
      }
    >
      <GraphPageInner />
    </Suspense>
  );
}
