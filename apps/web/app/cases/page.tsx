"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type CaseSummary = {
  id: string;
  slug: string;
  title_en: string;
  title_fa: string;
  topic: string;
  difficulty: string;
  provenance: string;
  provenance_label: { en: string; fa: string; meaning: { en: string; fa: string } };
  review_status: string;
  review_status_label: { en: string; fa: string };
  is_synthetic: boolean;
  is_reviewed: boolean;
  authority_statement_en: string;
  authority_statement_fa: string;
};

type CaseFull = CaseSummary & {
  presentation_en: string;
  presentation_fa: string;
  key_features: { en: string[]; fa: string[] };
  reasoning_path: { n: number; step_en: string; step_fa: string; pitfall_en: string; pitfall_fa: string }[];
  learning_points: { en: string[]; fa: string[] };
  disease_slugs: string[];
  calculator_keys: string[];
  graph_nodes: string[];
  sources: string[];
};

type Library = {
  summary: {
    total: number;
    synthetic: number;
    reviewed: number;
    unreviewed: number;
    headline_en: string;
    headline_fa: string;
    review_policy_en: string;
    review_policy_fa: string;
  };
  cases: CaseSummary[];
};

const DIFFICULTY_STYLE: Record<string, string> = {
  intermediate: "border-sky-400/25 text-sky-300",
  advanced: "border-amber-400/25 text-amber-300",
};

/* ----------------------------------------------------------------- page */

export default function CasesPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [library, setLibrary] = useState<Library | null>(null);
  const [selected, setSelected] = useState<CaseFull | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api
      .cases()
      .then((r) => {
        const data = r as unknown as Library;
        setLibrary(data);
        if (data.cases.length > 0) {
          api.casesGet(data.cases[0].id).then((c) => setSelected(c as unknown as CaseFull));
        }
      })
      .catch(() => setError(fa ? "بارگذاری کتابخانه موارد ناموفق بود." : "Could not load the case library."));
  }, [fa]);

  useEffect(() => {
    load();
  }, [load]);

  const open = async (id: string) => {
    try {
      const result = await api.casesGet(id);
      setSelected(result as unknown as CaseFull);
    } catch {
      setError(fa ? "بارگذاری مورد ناموفق بود." : "Could not load the case.");
    }
  };

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "کتابخانه موارد" : "Case library"}
        title={fa ? "موارد آموزشی با برچسب صریح" : "Teaching cases, explicitly labelled"}
        description={
          fa
            ? "هر مورد منشأ و وضعیت بازبینی خود را اعلام می‌کند. هیچ مورد ساختگی به‌عنوان بیمار واقعی ارائه نمی‌شود."
            : "Every case states its provenance and review status. No synthetic case is presented as a real patient."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "موارد" : "Cases" },
        ]}
      />

      {error && <ErrorBox message={error} onRetry={load} />}
      {!library && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {library && (
        <>
          {/* headline honesty */}
          <div className="mb-4 rounded-xl border border-amber-400/25 bg-amber-400/[0.05] px-3.5 py-2.5">
            <p className="text-[11.5px] leading-relaxed text-amber-200/85">
              {fa ? library.summary.headline_fa : library.summary.headline_en}
            </p>
          </div>

          <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
            {/* list */}
            <div className="space-y-1.5">
              {library.cases.map((item) => (
                <button
                  key={item.id}
                  onClick={() => open(item.id)}
                  className={`w-full rounded-xl border px-3 py-2.5 text-start transition ${
                    selected?.id === item.id
                      ? "border-brand-cyan/40 bg-brand-cyan/[0.07]"
                      : "border-white/10 hover:border-white/25"
                  }`}
                  style={selected?.id === item.id ? undefined : { borderColor: "var(--glass-border)" }}
                >
                  <div className="text-[12px] font-medium leading-snug text-slate-200">
                    {fa ? item.title_fa : item.title_en}
                  </div>
                  <div className="mt-1 flex flex-wrap items-center gap-1.5">
                    <span className="rounded border border-violet-400/30 px-1 py-px font-mono text-[8.5px] uppercase tracking-wider text-violet-300">
                      {fa ? "ساختگی" : "synthetic"}
                    </span>
                    <span className="rounded border border-slate-500/30 px-1 py-px font-mono text-[8.5px] uppercase tracking-wider text-slate-500">
                      {fa ? item.review_status_label.fa : item.review_status_label.en}
                    </span>
                  </div>
                </button>
              ))}
            </div>

            {/* detail */}
            {selected && (
              <div className="space-y-3">
                <GlassCard className="!p-4">
                  <h2 className="text-[15px] font-semibold text-white">
                    {fa ? selected.title_fa : selected.title_en}
                  </h2>
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                    <span className="rounded-full border border-violet-400/30 bg-violet-400/[0.07] px-2 py-0.5 text-[9.5px] text-violet-300">
                      {fa ? selected.provenance_label.fa : selected.provenance_label.en}
                    </span>
                    <span className="rounded-full border border-slate-500/30 px-2 py-0.5 text-[9.5px] text-slate-400">
                      {fa ? selected.review_status_label.fa : selected.review_status_label.en}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[9.5px] ${DIFFICULTY_STYLE[selected.difficulty] ?? ""}`}
                    >
                      {selected.difficulty}
                    </span>
                  </div>
                  <p className="mt-2 text-[10.5px] leading-relaxed text-slate-500">
                    {fa ? selected.authority_statement_fa : selected.authority_statement_en}
                  </p>
                  <p className="mt-2.5 border-t pt-2.5 text-[11.5px] leading-relaxed text-slate-300"
                     style={{ borderColor: "var(--glass-border)" }}>
                    {fa ? selected.presentation_fa : selected.presentation_en}
                  </p>
                </GlassCard>

                <GlassCard className="!p-3.5">
                  <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                    {fa ? "ویژگی‌های کلیدی" : "Key features"}
                  </h3>
                  <ul className="space-y-1">
                    {(fa ? selected.key_features.fa : selected.key_features.en).map((item) => (
                      <li key={item} className="text-[11.5px] leading-relaxed text-slate-400">
                        • {item}
                      </li>
                    ))}
                  </ul>
                </GlassCard>

                <GlassCard className="!p-3.5">
                  <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-emerald-300">
                    {fa ? "مسیر استدلال" : "Reasoning path"}
                  </h3>
                  <ol className="space-y-2">
                    {selected.reasoning_path.map((step) => (
                      <li key={step.n} className="rounded-lg border px-2.5 py-2"
                          style={{ borderColor: "var(--glass-border)" }}>
                        <div className="flex gap-2">
                          <span className="mt-0.5 grid h-4 w-4 shrink-0 place-items-center rounded-full bg-emerald-400/15 font-mono text-[8.5px] text-emerald-300">
                            {step.n}
                          </span>
                          <div className="min-w-0">
                            <p className="text-[11.5px] leading-relaxed text-slate-300">
                              {fa ? step.step_fa : step.step_en}
                            </p>
                            {(step.pitfall_en || step.pitfall_fa) && (
                              <p className="mt-1 border-l-2 border-amber-400/40 ps-2 text-[10.5px] leading-relaxed text-amber-200/75">
                                {fa ? step.pitfall_fa : step.pitfall_en}
                              </p>
                            )}
                          </div>
                        </div>
                      </li>
                    ))}
                  </ol>
                </GlassCard>

                <GlassCard className="!p-3.5">
                  <h3 className="mb-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                    {fa ? "نکات یادگیری" : "Learning points"}
                  </h3>
                  <ul className="space-y-1">
                    {(fa ? selected.learning_points.fa : selected.learning_points.en).map((item) => (
                      <li key={item} className="text-[11.5px] leading-relaxed text-slate-400">
                        • {item}
                      </li>
                    ))}
                  </ul>
                </GlassCard>

                <div className="flex flex-wrap gap-1.5">
                  {selected.disease_slugs.map((slug) => (
                    <Link
                      key={slug}
                      href={`/diseases/${slug}`}
                      className="rounded-full border border-brand-cyan/30 px-2 py-0.5 text-[10px] text-brand-cyan transition hover:bg-brand-cyan/10"
                    >
                      {slug}
                    </Link>
                  ))}
                  {selected.graph_nodes.slice(0, 3).map((node) => (
                    <Link
                      key={node}
                      href={`/graph?focus=${encodeURIComponent(node)}`}
                      className="rounded-full border border-white/10 px-2 py-0.5 font-mono text-[9.5px] text-slate-500 transition hover:border-brand-cyan/30 hover:text-white"
                    >
                      {node}
                    </Link>
                  ))}
                </div>

                {selected.sources.length > 0 && (
                  <p className="font-mono text-[9.5px] text-slate-600">
                    {fa ? "منابع: " : "sources: "}
                    {selected.sources.join(", ")}
                  </p>
                )}
              </div>
            )}
          </div>

          {library.summary.review_policy_en && (
            <p className="mt-4 text-[10.5px] leading-relaxed text-slate-600">
              {fa ? library.summary.review_policy_fa : library.summary.review_policy_en}
            </p>
          )}
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
