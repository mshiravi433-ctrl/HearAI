"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type Labelled = { kind: string; en: string; fa: string };

type ClassRow = {
  id: string;
  label_en: string;
  label_fa: string;
  tier: string;
  evidence_count: number;
  evidence: string[];
};

type Complication = {
  id: string;
  label_en: string;
  label_fa: string;
  kind: string;
  tier: string;
  treated_by: ClassRow[];
};

type Scenario = {
  label: Labelled;
  disease: {
    slug: string;
    name_en: string;
    name_fa: string;
    category: string | null;
    icd10: string | null;
    summary_en: string;
    summary_fa: string;
  };
  treatment_classes: ClassRow[];
  procedures: ClassRow[];
  complications: Complication[];
  gaps: string[];
  teaching_point: { en: string; fa: string };
};

type Catalogue = {
  scenarios: { slug: string; name_en: string; name_fa: string; treatment_classes: number; has_scenario: boolean }[];
  note_en: string;
  note_fa: string;
};

type Exploration = Scenario & {
  withheld: { classes: ClassRow[]; count: number; note_en: string; note_fa: string };
  no_outcome_prediction: { en: string; fa: string };
};

const TIER_STYLE: Record<string, string> = {
  established: "border-emerald-400/25 text-emerald-300",
  supported: "border-sky-400/25 text-sky-300",
  emerging: "border-amber-400/25 text-amber-300",
  uncertain: "border-rose-400/25 text-rose-300",
};

/* ----------------------------------------------------------------- page */

export default function SimulationPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [catalogue, setCatalogue] = useState<Catalogue | null>(null);
  const [slug, setSlug] = useState("hfref");
  const [scenario, setScenario] = useState<Scenario | null>(null);
  const [withheld, setWithheld] = useState<string[]>([]);
  const [exploration, setExploration] = useState<Exploration | null>(null);
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .simulationScenarios()
      .then((r) => setCatalogue(r as unknown as Catalogue))
      .catch(() => setCatalogue(null));
  }, []);

  useEffect(() => {
    setBusy(true);
    setError(null);
    setWithheld([]);
    setExploration(null);
    api
      .simulationScenario(slug)
      .then((r) => setScenario(r as unknown as Scenario))
      .catch(() => setError(fa ? "بارگذاری سناریو ناموفق بود." : "Could not load the scenario."))
      .finally(() => setBusy(false));
  }, [slug, fa]);

  const runExploration = async () => {
    if (withheld.length === 0) {
      setExploration(null);
      return;
    }
    try {
      const result = await api.simulationExplore(slug, withheld);
      setExploration(result as unknown as Exploration);
    } catch {
      setError(fa ? "اجرای کاوش ناموفق بود." : "Exploration failed.");
    }
  };

  const visible = useMemo(
    () => (exploration ? exploration.treatment_classes : scenario?.treatment_classes ?? []),
    [exploration, scenario],
  );

  const allClasses = scenario?.treatment_classes ?? [];

  return (
    <div className="mx-auto max-w-[1050px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "آزمایشگاه شبیه‌سازی" : "Simulation lab"}
        title={fa ? "کاوش آموزشی، نه پیش‌بینی بیمار" : "An educational exploration, not a patient prediction"}
        description={
          fa
            ? "روابط درمانی ثبت‌شده در گراف دانش را کاوش کنید. هیچ پیامد، مرگ‌ومیر یا کسر جهشی پیش‌بینی نمی‌شود."
            : "Explore the treatment relationships recorded in the knowledge graph. No outcome, mortality or ejection fraction is predicted."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "شبیه‌سازی" : "Simulation" },
        ]}
      />

      {/* the educational label, always visible */}
      <div className="mb-4 rounded-xl border border-violet-400/25 bg-violet-400/[0.05] px-3.5 py-2.5">
        <p className="text-[11.5px] leading-relaxed text-violet-200/85">
          {fa
            ? "این یک شبیه‌سازی آموزشی از استدلال است، نه فیزیولوژی. هیچ بیمار و هیچ متغیر فیزیولوژیک در این صفحه وجود ندارد."
            : "This simulates reasoning, not physiology. There is no patient and no physiological variable on this page."}
        </p>
      </div>

      {/* scenario picker */}
      {catalogue && (
        <GlassCard className="mb-4 !p-3.5">
          <div className="flex flex-wrap gap-1.5">
            {catalogue.scenarios
              .filter((entry) => entry.has_scenario)
              .map((entry) => (
                <button
                  key={entry.slug}
                  onClick={() => setSlug(entry.slug)}
                  className={`rounded-full border px-2.5 py-1 text-[10.5px] transition ${
                    slug === entry.slug
                      ? "border-brand-cyan/50 bg-brand-cyan/10 text-brand-cyan"
                      : "border-white/10 text-slate-400 hover:border-brand-cyan/30 hover:text-white"
                  }`}
                >
                  {fa ? entry.name_fa : entry.name_en}
                  <span className="ms-1 font-mono opacity-60">{entry.treatment_classes}</span>
                </button>
              ))}
          </div>
        </GlassCard>
      )}

      {error && <ErrorBox message={error} onRetry={() => setSlug(slug)} />}
      {busy && !scenario && (
        <div className="grid h-32 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {scenario && (
        <>
          <GlassCard className="mb-4 !p-4">
            <h2 className="text-[15px] font-semibold text-white">
              {fa ? scenario.disease.name_fa : scenario.disease.name_en}
            </h2>
            <p className="mt-1 text-[11.5px] leading-relaxed text-slate-400">
              {fa ? scenario.disease.summary_fa : scenario.disease.summary_en}
            </p>
            {scenario.disease.icd10 && (
              <p className="mt-1 font-mono text-[9.5px] text-slate-600">ICD-10 {scenario.disease.icd10}</p>
            )}
          </GlassCard>

          {/* treatments */}
          <div className="mb-2 flex items-center gap-2">
            <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-emerald-300/90">
              {fa ? "کلاس‌های درمانی ثبت‌شده" : "Recorded treatment classes"}
            </h2>
            <span className="h-px flex-1 bg-emerald-400/20" />
          </div>
          <div className="mb-3 space-y-1.5">
            {visible.map((item) => (
              <div
                key={item.id}
                className="flex flex-wrap items-center gap-2 rounded-xl border px-3 py-2"
                style={{ borderColor: "var(--glass-border)" }}
              >
                <span className="flex-1 text-[12px] text-slate-200">
                  {fa ? item.label_fa : item.label_en}
                </span>
                <span
                  className={`rounded-full border px-1.5 py-0.5 font-mono text-[9px] ${TIER_STYLE[item.tier] ?? ""}`}
                >
                  {item.tier}
                </span>
                <span className="font-mono text-[9.5px] text-slate-600">{item.evidence_count} src</span>
              </div>
            ))}
            {visible.length === 0 && (
              <p className="text-[11.5px] text-slate-500">
                {fa ? "هیچ کلاس درمانی در گراف ثبت نشده است." : "No treatment class is recorded in the graph."}
              </p>
            )}
          </div>

          {/* exploration controls */}
          <GlassCard className="mb-4 !p-3.5">
            <h3 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-500">
              {fa ? "کلاس‌ها را حذف کنید و ببینید چه چیزی از دست می‌رود" : "Withhold classes and see what is lost"}
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {allClasses.map((item) => {
                const selected = withheld.includes(item.id);
                return (
                  <button
                    key={item.id}
                    onClick={() =>
                      setWithheld((prev) =>
                        prev.includes(item.id) ? prev.filter((x) => x !== item.id) : [...prev, item.id],
                      )
                    }
                    className={`rounded-full border px-2.5 py-1 text-[10.5px] transition ${
                      selected
                        ? "border-rose-400/50 bg-rose-500/10 text-rose-300 line-through"
                        : "border-white/10 text-slate-400 hover:border-white/25"
                    }`}
                  >
                    {fa ? item.label_fa : item.label_en}
                  </button>
                );
              })}
            </div>
            <button
              onClick={runExploration}
              disabled={withheld.length === 0}
              className="mt-2.5 rounded-lg bg-brand-cyan/90 px-3.5 py-1.5 text-[11.5px] font-medium text-slate-900 transition hover:bg-brand-cyan disabled:opacity-40"
            >
              {fa ? "اجرای کاوش" : "Run exploration"}
            </button>
            {exploration && (
              <div className="mt-2.5 rounded-lg border border-amber-400/25 bg-amber-400/[0.05] px-2.5 py-1.5">
                <p className="text-[10.5px] leading-relaxed text-amber-200/85">
                  {fa ? exploration.withheld.note_fa : exploration.withheld.note_en}
                </p>
                <p className="mt-1 text-[10px] leading-relaxed text-amber-200/60">
                  {fa ? exploration.no_outcome_prediction.fa : exploration.no_outcome_prediction.en}
                </p>
              </div>
            )}
          </GlassCard>

          {/* complications */}
          {scenario.complications.length > 0 && (
            <>
              <div className="mb-2 flex items-center gap-2">
                <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                  {fa ? "عوارض و درمان آن‌ها" : "Complications and their treatment"}
                </h2>
                <span className="h-px flex-1 bg-white/10" />
              </div>
              <div className="mb-3 space-y-2">
                {scenario.complications.map((complication) => (
                  <GlassCard key={complication.id} className="!p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[12px] font-medium text-slate-200">
                        {fa ? complication.label_fa : complication.label_en}
                      </span>
                      <span className="font-mono text-[9px] text-slate-600">{complication.kind}</span>
                    </div>
                    {complication.treated_by.length > 0 ? (
                      <p className="mt-1 text-[10.5px] text-slate-500">
                        {fa ? "درمان: " : "Treated by: "}
                        {complication.treated_by.map((t) => (fa ? t.label_fa : t.label_en)).join(" · ")}
                      </p>
                    ) : (
                      <p className="mt-1 text-[10.5px] text-slate-600">
                        {fa ? "درمانی برای این عارضه ثبت نشده." : "No treatment recorded for this complication."}
                      </p>
                    )}
                  </GlassCard>
                ))}
              </div>
            </>
          )}

          {scenario.gaps.length > 0 && (
            <div className="mb-3 rounded-xl border border-amber-400/20 bg-amber-400/[0.04] px-3 py-2">
              <h3 className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
                {fa ? "شکاف‌های گراف" : "Graph gaps"}
              </h3>
              <ul className="space-y-0.5">
                {scenario.gaps.map((gap) => (
                  <li key={gap} className="text-[10.5px] leading-relaxed text-slate-400">• {gap}</li>
                ))}
              </ul>
            </div>
          )}

          <p className="mb-3 text-[11px] leading-relaxed text-slate-500">
            {fa ? scenario.teaching_point.fa : scenario.teaching_point.en}
          </p>

          <div className="flex flex-wrap gap-3 text-[11.5px]">
            <Link href="/graph" className="text-brand-cyan transition hover:underline">
              {fa ? "گراف دانش" : "Knowledge graph"} →
            </Link>
            <Link href={`/diseases/${slug}`} className="text-brand-cyan transition hover:underline">
              {fa ? "صفحه بیماری" : "Disease page"} →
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
