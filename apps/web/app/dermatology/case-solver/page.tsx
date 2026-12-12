"use client";

import { useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { LoadingSkeleton } from "@/components/design";
import { dermApi, type CaseResult } from "@/lib/derm-api";
import { GapBadge } from "@/components/DermIntel";

/**
 * The case solver.
 *
 * Three deliberate UI decisions:
 *
 * 1. **The output order is red flags → differential → missing information.** A
 *    ranked list of eczemas under a rash that turns out to be SJS is the failure
 *    mode this ordering exists to prevent.
 * 2. **No probability bar.** The scores are relative and the component prints
 *    `relative support`, never `% likelihood`, because the engine returns
 *    `calibration: "none"`.
 * 3. **No image upload.** Not because it was forgotten: there is no measured
 *    image model, so the input does not exist.
 */

const MORPHOLOGY = [
  "erythematous", "scaly", "vesicular", "lichenified", "pustular",
  "annular", "nummular", "papular", "plaque",
];

const DISTRIBUTION = [
  "flexural", "extensor", "seborrhoeic", "acral",
  "palmoplantar", "generalised", "localised", "face",
];

export default function CaseSolverPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [morphology, setMorphology] = useState<string[]>([]);
  const [distribution, setDistribution] = useState<string[]>([]);
  const [history, setHistory] = useState("");
  const [duration, setDuration] = useState("");
  const [severity, setSeverity] = useState("moderate");
  const [meds, setMeds] = useState("");
  const [result, setResult] = useState<CaseResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const toggle = (list: string[], set: (v: string[]) => void, value: string) =>
    set(list.includes(value) ? list.filter((v) => v !== value) : [...list, value]);

  const submit = async () => {
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(
        await dermApi.solve({
          morphology,
          distribution,
          history_en: history,
          duration_weeks: duration ? Number(duration) : undefined,
          severity,
          current_medications: meds.split(",").map((m) => m.trim()).filter(Boolean),
        }),
      );
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "حل‌کنندهٔ مورد" : "Case solver"}
        description={
          fa
            ? "تشخیص افتراقی رتبه‌بندی‌شده با شواهد موافق، شواهد مخالف، اطلاعات کمبود و پرچم‌های قرمز. هیچ احتمالی ادعا نمی‌شود و هیچ تصویری تفسیر نمی‌شود."
            : "A ranked differential with supporting and opposing evidence, missing information and red flags. No probability is claimed and no image is interpreted."
        }
        breadcrumb={[
          { label: fa ? "خانه" : "Home", href: "/" },
          { label: fa ? "پوست" : "Dermatology", href: "/dermatology" },
          { label: fa ? "حل‌کنندهٔ مورد" : "Case solver" },
        ]}
      />

      <div className="grid gap-4 lg:grid-cols-[minmax(0,340px)_1fr]">
        {/* ------------------------------------------------------------- inputs */}
        <div className="space-y-3">
          <div className="glass p-4">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {fa ? "مورفولوژی" : "Morphology"}
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {MORPHOLOGY.map((m) => (
                <button
                  key={m}
                  type="button"
                  onClick={() => toggle(morphology, setMorphology, m)}
                  className={`rounded-md border px-2 py-1 text-[11px] transition ${
                    morphology.includes(m)
                      ? "border-white/25 bg-white/10 text-white"
                      : "border-white/10 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {m}
                </button>
              ))}
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {fa ? "توزیع" : "Distribution"}
            </h3>
            <div className="flex flex-wrap gap-1.5">
              {DISTRIBUTION.map((d) => (
                <button
                  key={d}
                  type="button"
                  onClick={() => toggle(distribution, setDistribution, d)}
                  className={`rounded-md border px-2 py-1 text-[11px] transition ${
                    distribution.includes(d)
                      ? "border-white/25 bg-white/10 text-white"
                      : "border-white/10 text-slate-400 hover:text-slate-200"
                  }`}
                >
                  {d}
                </button>
              ))}
            </div>
          </div>

          <div className="glass space-y-2 p-4">
            <label className="block">
              <span className="mb-1 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                {fa ? "شرح حال (انگلیسی)" : "History"}
              </span>
              <textarea
                value={history}
                onChange={(e) => setHistory(e.target.value)}
                rows={4}
                placeholder={
                  fa
                    ? "مثلاً itchy rash, started ibuprofen 10 days ago…"
                    : "e.g. itchy rash, started allopurinol 10 days ago…"
                }
                className="w-full resize-none rounded-md border border-white/10 bg-white/[0.03] p-2 text-[12px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
              />
            </label>
            <div className="grid grid-cols-2 gap-2">
              <label className="block">
                <span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">
                  {fa ? "مدت (هفته)" : "Duration (weeks)"}
                </span>
                <input
                  type="number"
                  min={0}
                  value={duration}
                  onChange={(e) => setDuration(e.target.value)}
                  className="w-full rounded-md border border-white/10 bg-white/[0.03] px-2 py-1.5 text-[12px] text-slate-200 focus:border-white/25 focus:outline-none"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">
                  {fa ? "شدت" : "Severity"}
                </span>
                <select
                  value={severity}
                  onChange={(e) => setSeverity(e.target.value)}
                  className="w-full rounded-md border border-white/10 bg-[#0b1220] px-2 py-1.5 text-[12px] text-slate-200 focus:border-white/25 focus:outline-none"
                >
                  <option value="mild">mild</option>
                  <option value="moderate">moderate</option>
                  <option value="severe">severe</option>
                </select>
              </label>
            </div>
            <label className="block">
              <span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">
                {fa ? "داروهای فعلی (slug، با کاما)" : "Current medications (slugs, comma-separated)"}
              </span>
              <input
                value={meds}
                onChange={(e) => setMeds(e.target.value)}
                placeholder="warfarin, ibuprofen"
                className="w-full rounded-md border border-white/10 bg-white/[0.03] px-2 py-1.5 font-mono text-[11.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
              />
            </label>
            <button
              type="button"
              onClick={submit}
              disabled={loading || (morphology.length === 0 && distribution.length === 0 && !history.trim())}
              className="w-full rounded-md border border-white/20 bg-white/10 py-2 text-[12px] font-medium text-white transition hover:bg-white/15 disabled:cursor-not-allowed disabled:opacity-40"
            >
              {loading ? (fa ? "در حال تحلیل…" : "Analysing…") : fa ? "تحلیل مورد" : "Analyse case"}
            </button>
            <p className="text-[10px] leading-relaxed text-slate-600">
              {fa
                ? "بدون بارگذاری تصویر. هیچ مدل تصویری در این ساختار سنجیده نشده، پس ورودی تصویر وجود ندارد."
                : "No image upload. No image model has been measured in this build, so the input does not exist."}
            </p>
          </div>
        </div>

        {/* ------------------------------------------------------------ results */}
        <div>
          {error && <ErrorBox message={error} />}
          {loading && <LoadingSkeleton rows={5} />}

          {!result && !loading && !error && (
            <div className="glass flex h-full min-h-[200px] flex-col items-center justify-center p-8 text-center">
              <p className="text-[12.5px] text-slate-400">
                {fa ? "مورد را وارد کنید تا تحلیل افتراقی ساخته شود." : "Enter a case to build the differential."}
              </p>
              <p className="mt-1 text-[11px] text-slate-600">
                {fa
                  ? "خروجی: پرچم‌های قرمز، سپس تشخیص افتراقی، سپس اطلاعات کمبود."
                  : "Output order: red flags, then differential, then missing information."}
              </p>
            </div>
          )}

          {result && (
            <div className="space-y-3">
              {/* Red flags first — they outrank the differential. */}
              {result.red_flags.length > 0 && (
                <div className="rounded-lg border border-rose-500/40 bg-rose-500/[0.09] p-4">
                  <h3 className="mb-2 flex items-center gap-2 font-display text-[13px] font-semibold text-rose-200">
                    {fa ? "پرچم قرمز — پیش از افتراق رسیدگی کنید" : "Red flag — address before the differential"}
                  </h3>
                  <div className="space-y-2">
                    {result.red_flags.map((f) => (
                      <div key={f.flag} className="text-[11.5px]">
                        <p className="text-rose-100">{fa ? f.message_fa : f.message_en}</p>
                        <p className="mt-0.5 text-rose-300/80">→ {fa ? f.action_fa : f.action_en}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Fit warning sits ABOVE the differential. A ranking whose whole
                  basis is weak looks identical to a confident one unless this is
                  read first, so it goes before the list, not after it. */}
              {result.fits_knowledge_base.assessment !== "plausible_fit" && (
                <div className="rounded-lg border border-amber-500/35 bg-amber-500/[0.08] p-3">
                  <div className="mb-1 flex items-center gap-1.5">
                    <span className="rounded bg-amber-500/20 px-1.5 py-0.5 font-mono text-[9px] text-amber-300">
                      {result.fits_knowledge_base.assessment}
                    </span>
                    <span className="text-[10.5px] font-medium text-amber-200">
                      {fa ? "این مورد با پایگاه دانش تطبیق نمی‌یابد" : "This case does not fit the knowledge base"}
                    </span>
                  </div>
                  <p className="text-[11px] leading-relaxed text-amber-200/85">
                    {fa ? result.fits_knowledge_base.fa : result.fits_knowledge_base.en}
                  </p>
                </div>
              )}

              <div className="glass p-4">
                <div className="mb-2 flex flex-wrap items-baseline justify-between gap-1">
                  <h3 className="font-display text-[13px] font-semibold text-white">
                    {fa ? "تشخیص افتراقی" : "Differential"}
                  </h3>
                  <span className="rounded bg-amber-500/10 px-1.5 py-0.5 font-mono text-[9.5px] text-amber-300">
                    calibration: {result.calibration}
                  </span>
                </div>
                <div className="space-y-2">
                  {result.differential.map((d, rank) => (
                    <div
                      key={d.slug}
                      className={`rounded-md border p-2.5 ${
                        rank === 0 ? "border-white/20 bg-white/[0.05]" : "border-white/5 bg-white/[0.015]"
                      }`}
                    >
                      <div className="flex flex-wrap items-baseline justify-between gap-1.5">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-[10px] text-slate-600">#{rank + 1}</span>
                          <span className="text-[12.5px] font-medium text-slate-100">
                            {fa && d.name_fa ? d.name_fa : d.name_en}
                          </span>
                        </div>
                        <span className="font-mono text-[10px] text-slate-500">
                          score {d.score} · {d.relative_support}
                        </span>
                      </div>

                      {d.support.length > 0 && (
                        <ul className="mt-1.5 space-y-0.5">
                          {d.support.map((s, i) => (
                            <li key={`s-${i}`} className="flex gap-1.5 text-[10.5px] leading-snug text-slate-400">
                              <span className="shrink-0 text-emerald-500">+{s.weight}</span>
                              <span>{fa ? s.rationale_fa : s.rationale_en}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                      {d.against.length > 0 && (
                        <ul className="mt-1 space-y-0.5">
                          {d.against.map((s, i) => (
                            <li key={`a-${i}`} className="flex gap-1.5 text-[10.5px] leading-snug text-slate-500">
                              <span className="shrink-0 text-rose-500">{s.weight}</span>
                              <span>{fa ? s.rationale_fa : s.rationale_en}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                      <p className="mt-1 font-mono text-[9px] text-slate-600">{d.confidence}</p>
                    </div>
                  ))}
                </div>
              </div>

              {result.missing_information.length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-2 font-display text-[13px] font-semibold text-white">
                    {fa ? "اطلاعات کمبود" : "Missing information"}
                  </h3>
                  <ul className="space-y-1.5">
                    {result.missing_information.map((m, i) => (
                      <li key={i} className="text-[11px]">
                        <span className="text-slate-200">{fa ? m.fa : m.en}</span>
                        <span className="text-slate-500"> — {fa ? m.why_fa : m.why_en}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.interactions.checked && (
                <div className="glass p-4">
                  <h3 className="mb-2 font-display text-[13px] font-semibold text-white">
                    {fa ? "تداخلات" : "Interactions"}
                  </h3>
                  {result.interactions.max_severity ? (
                    <p className="text-[11.5px] text-rose-300">
                      {fa ? "بالاترین شدت:" : "Highest severity:"} {result.interactions.max_severity}
                    </p>
                  ) : (
                    <p className="text-[11.5px] text-slate-400">
                      {fa ? "در مجموعهٔ گردآوری‌شده تداخلی یافت نشد." : "No pair found in the curated dataset."}
                    </p>
                  )}
                  {result.interaction_caveat_en && (
                    <div className="mt-2">
                      <GapBadge
                        kind="not_covered"
                        detail={fa ? (result.interaction_caveat_fa ?? undefined) : (result.interaction_caveat_en ?? undefined)}
                      />
                      <p className="mt-1.5 text-[10.5px] leading-relaxed text-slate-500">
                        {fa ? result.interaction_caveat_fa : result.interaction_caveat_en}
                      </p>
                    </div>
                  )}
                </div>
              )}

              {result.recommended_next_steps.length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-2 font-display text-[13px] font-semibold text-white">
                    {fa ? "گام‌های بعدی" : "Next steps"}
                  </h3>
                  <ol className="space-y-1.5">
                    {result.recommended_next_steps.map((s, i) => (
                      <li key={i} className="text-[11px]">
                        <span className="text-slate-200">
                          {i + 1}. {fa ? s.step_fa : s.step_en}
                        </span>
                        <span className="block pl-4 text-[10.5px] text-slate-500">{fa ? s.because_fa : s.because_en}</span>
                      </li>
                    ))}
                  </ol>
                </div>
              )}

              <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                <p className="text-[10.5px] leading-relaxed text-slate-500">
                  {fa ? result.disclaimer_fa : result.disclaimer_en}
                </p>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
