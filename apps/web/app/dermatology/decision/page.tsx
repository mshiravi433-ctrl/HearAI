"use client";

import { useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { dermIntel, type DecisionResult, type InteractionCheck } from "@/lib/derm-intel-api";

/**
 * Clinical decision & opportunity engine.
 *
 * Every recommendation renders its rule id, its trigger and its "because" line.
 * A recommendation that cannot show those three is not rendered at all — the
 * backend guarantees it, the UI enforces it. Blocked rules get equal billing with
 * fired rules, because a rule that could not run is information the clinician needs.
 */

const PRIORITY_TONE: Record<string, string> = {
  emergency: "border-rose-500/40 bg-rose-500/10 text-rose-300",
  urgent: "border-amber-500/40 bg-amber-500/10 text-amber-300",
  routine: "border-sky-500/30 bg-sky-500/10 text-sky-300",
};
const PRIORITY_LABEL: Record<string, { en: string; fa: string }> = {
  emergency: { en: "emergency", fa: "فوری-اورژانسی" },
  urgent: { en: "urgent", fa: "فوری" },
  routine: { en: "routine", fa: "معمول" },
};

export default function DecisionPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [condition, setCondition] = useState("");
  const [severity, setSeverity] = useState("moderate");
  const [response, setResponse] = useState("partial");
  const [weeks, setWeeks] = useState("6");
  const [mucosal, setMucosal] = useState(false);
  const [pregnancy, setPregnancy] = useState(false);
  const [age, setAge] = useState("34");
  const [meds, setMeds] = useState("");
  const [result, setResult] = useState<DecisionResult | null>(null);
  const [dxi, setDxi] = useState<InteractionCheck | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run() {
    setBusy(true);
    setError("");
    const medList = meds.split(",").map((s) => s.trim()).filter(Boolean);
    try {
      // The key names are the engine's contract, not presentation. Getting one
      // wrong silently disables a rule: sending `mucosal` instead of
      // `mucosal_involvement` meant ticking the mucosal box produced no
      // emergency alert at all. Keep these in step with decision_engine.evaluate.
      const summary = {
        condition: condition || null,
        severity,
        response,
        treatment_duration_weeks: Number(weeks) || null,
        mucosal_involvement: mucosal,
        pregnancy: pregnancy,
        age_years: Number(age) || null,
        current_medications: medList,
        morphology: [],
        distribution: [],
      };
      const [d, i] = await Promise.all([
        dermIntel.decide(summary),
        medList.length ? dermIntel.checkInteractions(medList) : Promise.resolve(null),
      ]);
      setResult(d);
      setDxi(i);
    } catch {
      setError(fa ? "اجرای موتور تصمیم ناموفق بود." : "The decision engine failed to run.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "تصمیم بالینی" : "Clinical decision"}
        title={fa ? "موتور تصمیم و فرصت" : "Decision & opportunity engine"}
        description={
          fa
            ? "قواعد قابل حسابرسی روی خلاصهٔ بیمار. هر توصیه قاعده، محرک و دلیل خود را نشان می‌دهد؛ قاعده‌ای که نتواند اجرا شود، دلیلش را می‌گوید."
            : "Auditable rules over a patient summary. Every recommendation shows its rule, trigger and reason; a rule that cannot run says why."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "تصمیم" : "Decision" }]}
      />

      <div className="grid gap-4 lg:grid-cols-[300px_1fr]">
        <div className="glass space-y-2.5 p-4">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {fa ? "خلاصهٔ بیمار" : "Patient summary"}
          </h3>

          <Field label={fa ? "تشخیص کاری" : "Working diagnosis"}>
            <select value={condition} onChange={(e) => setCondition(e.target.value)} className={SELECT}>
              <option value="">—</option>
              <option value="atopic-dermatitis">atopic dermatitis</option>
              <option value="psoriasis">psoriasis</option>
              <option value="drug-induced-dermatitis">drug-induced dermatitis</option>
            </select>
          </Field>

          <Field label={fa ? "شدت" : "Severity"}>
            <select value={severity} onChange={(e) => setSeverity(e.target.value)} className={SELECT}>
              {["mild", "moderate", "severe"].map((v) => (
                <option key={v} value={v}>{v}</option>
              ))}
            </select>
          </Field>

          <Field label={fa ? "پاسخ به درمان" : "Response to treatment"}>
            <select value={response} onChange={(e) => setResponse(e.target.value)} className={SELECT}>
              {["none", "partial", "good", "not_tried"].map((v) => (
                <option key={v} value={v}>{v.replace("_", " ")}</option>
              ))}
            </select>
          </Field>

          <Field label={fa ? "مدت درمان فعلی (هفته)" : "Current treatment duration (weeks)"}>
            <input value={weeks} onChange={(e) => setWeeks(e.target.value)} inputMode="numeric" className={SELECT} />
          </Field>

          <Field label={fa ? "سن" : "Age"}>
            <input value={age} onChange={(e) => setAge(e.target.value)} inputMode="numeric" className={SELECT} />
          </Field>

          <Field label={fa ? "داروهای فعلی" : "Current medications"}>
            <input
              value={meds}
              onChange={(e) => setMeds(e.target.value)}
              placeholder="methotrexate, ibuprofen"
              className={SELECT}
            />
          </Field>

          <div className="space-y-1.5">
            <Toggle checked={mucosal} onChange={setMucosal} label={fa ? "درگیری مخاطی" : "Mucosal involvement"} />
            <Toggle checked={pregnancy} onChange={setPregnancy} label={fa ? "بارداری" : "Pregnancy"} />
          </div>

          <button
            type="button"
            onClick={run}
            disabled={busy}
            className="w-full rounded-md border border-white/20 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
          >
            {busy ? "…" : fa ? "اجرای قواعد" : "Run rules"}
          </button>
        </div>

        <div className="min-w-0 space-y-2.5">
          {error && <ErrorBox message={error} />}

          {!result && !error && (
            <div className="glass p-6 text-center">
              <p className="text-[11.5px] text-slate-500">
                {fa ? "خلاصه را پر کنید و قواعد را اجرا کنید." : "Fill the summary and run the rules."}
              </p>
            </div>
          )}

          {result && (
            <>
              <div className="glass p-4">
                <div className="flex items-center justify-between">
                  <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {fa ? "توصیه‌ها" : "Recommendations"}
                  </h3>
                  <span className="font-mono text-[9.5px] text-slate-600">
                    {result.audit.fired}/{result.audit.rules_evaluated} fired · {result.audit.blocked_for_missing_fact} blocked
                  </span>
                </div>
                {result.recommendations.length === 0 && (
                  <p className="mt-2 text-[11px] text-slate-500">
                    {fa ? "هیچ قاعده‌ای فعال نشد." : "No rule fired."}
                  </p>
                )}
                <div className="mt-2 space-y-2">
                  {result.recommendations.map((r, i) => (
                    <div key={i} className="rounded-md border border-white/5 bg-white/[0.015] p-2.5">
                      <div className="mb-1 flex flex-wrap items-center gap-1.5">
                        <span className={`rounded border px-1.5 py-0.5 text-[9px] ${PRIORITY_TONE[r.priority]}`}>
                          {fa ? PRIORITY_LABEL[r.priority]?.fa : PRIORITY_LABEL[r.priority]?.en}
                        </span>
                        <span className="font-mono text-[9px] text-slate-600">{r.rule}</span>
                      </div>
                      <p className="text-[11.5px] leading-relaxed text-slate-200">{fa ? r.action_fa : r.action_en}</p>
                      <p className="mt-1 text-[10px] leading-relaxed text-slate-500">
                        <span className="text-slate-600">{fa ? "محرک:" : "trigger:"}</span> {r.trigger_en}
                      </p>
                      <p className="text-[10px] leading-relaxed text-slate-500">
                        <span className="text-slate-600">{fa ? "دلیل:" : "because:"}</span> {fa ? r.because_fa : r.because_en}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              {result.blocked_rules.length > 0 && (
                <div className="rounded-lg border border-amber-500/25 bg-amber-500/[0.05] p-3">
                  <h4 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-amber-300/80">
                    {fa ? "قواعدی که اجرا نشدند" : "Rules that could not run"}
                  </h4>
                  {result.blocked_rules.map((b, i) => (
                    <p key={i} className="text-[10.5px] leading-relaxed text-amber-200/70">
                      <span className="font-mono text-[9px]">{b.rule}</span> — {b.missing_fact_en}
                    </p>
                  ))}
                </div>
              )}

              {result.missing_information.length > 0 && (
                <div className="glass p-3">
                  <h4 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                    {fa ? "اطلاعات غایب، اولویت‌دار" : "Missing information, ranked"}
                  </h4>
                  <div className="flex flex-wrap gap-1">
                    {result.missing_information.map((m) => (
                      <span
                        key={m.field}
                        className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-400"
                        title={`unblocks ${m.unblocks_rules}`}
                      >
                        {fa ? m.label_fa : m.label_en}
                        <span className="ml-1 font-mono text-[8.5px] text-slate-600">+{m.unblocks_rules}</span>
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {dxi && (
                <div className="glass p-4">
                  <div className="mb-1.5 flex items-center justify-between">
                    <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      {fa ? "تداخل دارویی" : "Interactions"}
                    </h4>
                    <span
                      className={`rounded border px-1.5 py-0.5 text-[9.5px] ${
                        dxi.coverage.can_claim_safety
                          ? "border-emerald-500/30 text-emerald-300"
                          : "border-amber-500/30 text-amber-300"
                      }`}
                    >
                      {dxi.verdict_label_en}
                    </span>
                  </div>
                  <p className="text-[10.5px] leading-relaxed text-slate-400">{dxi.verdict_basis_en}</p>
                  {dxi.axes.drug_drug.found.map((f, i) => (
                    <div key={i} className="mt-1.5 rounded border border-white/5 bg-white/[0.015] p-2">
                      <p className="text-[10.5px] text-slate-300">
                        {String(f.drug_a)} + {String(f.drug_b)} · {String(f.severity)}
                      </p>
                      <p className="text-[10px] leading-relaxed text-slate-500">{String(f.mechanism_en)}</p>
                    </div>
                  ))}
                  {!dxi.coverage.can_claim_safety && (
                    <p className="mt-1.5 text-[9.5px] leading-relaxed text-slate-600">{dxi.caveat_en}</p>
                  )}
                </div>
              )}
            </>
          )}
        </div>
      </div>

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

const SELECT =
  "w-full rounded-md border border-white/10 bg-white/[0.03] px-2 py-1 text-[11.5px] text-slate-200 focus:border-white/25 focus:outline-none";

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-0.5 block text-[9.5px] uppercase tracking-wider text-slate-600">{label}</span>
      {children}
    </label>
  );
}

function Toggle({ checked, onChange, label }: { checked: boolean; onChange: (v: boolean) => void; label: string }) {
  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      className={`flex w-full items-center gap-2 rounded-md border px-2 py-1 text-left text-[11px] transition ${
        checked ? "border-white/25 bg-white/10 text-slate-100" : "border-white/10 text-slate-400 hover:border-white/20"
      }`}
    >
      <span className={`flex h-3 w-3 items-center justify-center rounded-sm border text-[8px] ${checked ? "border-emerald-400 bg-emerald-500/30 text-emerald-200" : "border-white/20"}`}>
        {checked ? "✓" : ""}
      </span>
      {label}
    </button>
  );
}
