"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { AgentResult, DrugSummary } from "@/lib/types";
import { PageHeader, Disclaimer, ErrorBox, Spinner, EmergencyBanner, ConfidenceBar, Severity } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconBrain, IconCheck, IconShield } from "@/components/Icons";

const SYMPTOMS = [
  { key: "chest_pain", en: "Chest pain", fa: "درد قفسه سینه" },
  { key: "radiating_pain", en: "Radiating pain", fa: "انتشار درد" },
  { key: "dyspnoea", en: "Breathlessness", fa: "تنگی نفس" },
  { key: "palpitations", en: "Palpitations", fa: "تپش قلب" },
  { key: "syncope", en: "Syncope / fainting", fa: "سنکوپ / غش" },
  { key: "diaphoresis", en: "Sweating", fa: "تعریق" },
  { key: "nausea", en: "Nausea", fa: "تهوع" },
  { key: "orthopnoea", en: "Orthopnoea", fa: "ارتوپنه" },
  { key: "oedema", en: "Leg swelling", fa: "تورم پا" },
  { key: "fever", en: "Fever", fa: "تب" },
  { key: "exertional", en: "Worse on exertion", fa: "بدتر با فعالیت" },
  { key: "fatigue", en: "Fatigue", fa: "خستگی" },
];

const RISK_FACTORS = [
  { key: "hypertension", en: "Hypertension", fa: "فشار خون" },
  { key: "diabetes", en: "Diabetes", fa: "دیابت" },
  { key: "smoking", en: "Smoking", fa: "سیگار" },
  { key: "hyperlipidaemia", en: "High cholesterol", fa: "کلسترول بالا" },
  { key: "family_history_scd", en: "Family sudden death", fa: "مرگ ناگهانی خانوادگی" },
  { key: "obesity", en: "Obesity", fa: "چاقی" },
  { key: "immobilisation", en: "Immobility", fa: "بی‌حرکتی" },
  { key: "recent_surgery", en: "Recent surgery", fa: "جراحی اخیر" },
];

const TASKS = [
  { key: "diagnosis", en: "Differential diagnosis", fa: "تشخیص افتراقی" },
  { key: "symptoms", en: "Symptom triage", fa: "تریاژ علائم" },
  { key: "emergency", en: "Emergency screen", fa: "غربال اورژانس" },
] as const;

export default function AIDoctorPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [task, setTask] = useState<(typeof TASKS)[number]["key"]>("diagnosis");
  const [symptoms, setSymptoms] = useState<string[]>([]);
  const [riskFactors, setRiskFactors] = useState<string[]>([]);
  const [age, setAge] = useState("58");
  const [sex, setSex] = useState<"male" | "female">("male");
  const [duration, setDuration] = useState("1");
  const [drugs, setDrugs] = useState<DrugSummary[]>([]);
  const [selectedDrugs, setSelectedDrugs] = useState<string[]>([]);
  const [result, setResult] = useState<AgentResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    api.drugs(lang).then((r) => setDrugs(r.items)).catch(() => {});
  }, [lang]);

  const toggle = (arr: string[], set: (v: string[]) => void, key: string) =>
    set(arr.includes(key) ? arr.filter((x) => x !== key) : [...arr, key]);

  const consult = async () => {
    if (symptoms.length === 0) return;
    setLoading(true);
    setError(false);
    setResult(null);
    try {
      const res = await api.consult({
        task,
        symptoms,
        age: Number(age) || null,
        sex,
        risk_factors: riskFactors,
        duration_days: Number(duration) || null,
        drugs: selectedDrugs,
      });
      setResult(res);
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  };

  const topDifferential = useMemo(() => {
    const diag = result?.agents.find((a) => a.agent === "diagnosis-agent");
    const data = diag?.data as { differential?: { name_en: string; name_fa: string; heuristic_confidence: number; slug: string }[] } | undefined;
    return data?.differential?.[0];
  }, [result]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "دکتر هوشمند" : "AI Doctor" },
        ]}
        eyebrow={fa ? "Central Cardio Brain" : "Central Cardio Brain"}
        title={fa ? "دکتر هوشمند" : "AI Doctor"}
        description={
          fa
            ? "ارکستراسیون چندعاملی روی موتورهای قطعی: تریاژ، تشخیص افتراقی، محاسبه ریسک و بررسی شواهد. موتور نمایشی است و هیچ LLM فراخوانی نمی‌شود."
            : "Multi-agent orchestration over deterministic engines: triage, differential, risk and evidence. This build uses a mock engine — no LLM is called."
        }
        actions={<span className="chip border-mint-400/30 bg-mint-400/10 text-mint-300"><IconBrain className="h-3.5 w-3.5" />mock orchestrator</span>}
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-5">
          <div className="glass p-5">
            <h2 className="text-[13px] font-semibold text-white">{fa ? "نوع درخواست" : "Consult type"}</h2>
            <div className="mt-2 grid grid-cols-3 gap-1.5">
              {TASKS.map((t) => (
                <button
                  key={t.key}
                  onClick={() => setTask(t.key)}
                  className={`rounded-lg border px-2 py-2 text-[11.5px] font-medium transition ${
                    task === t.key
                      ? "border-mint-400/40 bg-mint-400/10 text-mint-300"
                      : "border-white/10 bg-white/[0.02] text-slate-400 hover:border-white/20"
                  }`}
                >
                  {fa ? t.fa : t.en}
                </button>
              ))}
            </div>

            <h2 className="mt-5 text-[13px] font-semibold text-white">{fa ? "علائم" : "Symptoms"}</h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {SYMPTOMS.map((s) => {
                const on = symptoms.includes(s.key);
                return (
                  <button
                    key={s.key}
                    onClick={() => toggle(symptoms, setSymptoms, s.key)}
                    className={`rounded-full border px-2.5 py-1 text-[11.5px] transition ${
                      on
                        ? "border-coral-400/40 bg-coral-400/15 text-coral-400"
                        : "border-white/10 bg-white/[0.02] text-slate-400 hover:border-white/25"
                    }`}
                  >
                    {fa ? s.fa : s.en}
                  </button>
                );
              })}
            </div>

            <h2 className="mt-5 text-[13px] font-semibold text-white">{fa ? "عوامل خطر" : "Risk factors"}</h2>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {RISK_FACTORS.map((r) => {
                const on = riskFactors.includes(r.key);
                return (
                  <button
                    key={r.key}
                    onClick={() => toggle(riskFactors, setRiskFactors, r.key)}
                    className={`rounded-full border px-2.5 py-1 text-[11.5px] transition ${
                      on
                        ? "border-amberish-500/40 bg-amberish-500/15 text-amberish-400"
                        : "border-white/10 bg-white/[0.02] text-slate-400 hover:border-white/25"
                    }`}
                  >
                    {fa ? r.fa : r.en}
                  </button>
                );
              })}
            </div>

            <div className="mt-5 grid grid-cols-3 gap-2.5">
              <div>
                <label className="label">{fa ? "سن" : "Age"}</label>
                <input className="field" type="number" value={age} onChange={(e) => setAge(e.target.value)} />
              </div>
              <div>
                <label className="label">{fa ? "جنسیت" : "Sex"}</label>
                <select className="field" value={sex} onChange={(e) => setSex(e.target.value as "male" | "female")}>
                  <option value="male">{fa ? "مرد" : "Male"}</option>
                  <option value="female">{fa ? "زن" : "Female"}</option>
                </select>
              </div>
              <div>
                <label className="label">{fa ? "مدت (روز)" : "Days"}</label>
                <input className="field" type="number" value={duration} onChange={(e) => setDuration(e.target.value)} />
              </div>
            </div>

            <h2 className="mt-5 text-[13px] font-semibold text-white">{fa ? "داروهای فعلی (اختیاری)" : "Current drugs (optional)"}</h2>
            <details className="mt-2">
              <summary className="cursor-pointer text-[12px] text-slate-400 hover:text-slate-200">
                {selectedDrugs.length === 0
                  ? fa ? "افزودن دارو" : "Add medications"
                  : `${selectedDrugs.length} ${fa ? "دارو انتخاب شد" : "selected"}`}
              </summary>
              <div className="mt-2 max-h-40 space-y-0.5 overflow-y-auto rounded-lg border border-white/[0.07] p-1.5 scrollbar-thin">
                {drugs.slice(0, 36).map((d) => (
                  <label key={d.slug} className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-[12px] text-slate-300 hover:bg-white/[0.04]">
                    <input
                      type="checkbox"
                      className="h-3.5 w-3.5 accent-mint-500"
                      checked={selectedDrugs.includes(d.slug)}
                      onChange={() => toggle(selectedDrugs, setSelectedDrugs, d.slug)}
                    />
                    {d.name}
                  </label>
                ))}
              </div>
            </details>

            <button onClick={consult} className="btn-primary mt-5 w-full" disabled={loading || symptoms.length === 0}>
              <IconBrain className="h-[18px] w-[18px]" />
              {loading ? (fa ? "در حال مشاوره…" : "Consulting…") : fa ? "دریافت مشاوره" : "Run consult"}
            </button>
            {symptoms.length === 0 && (
              <p className="mt-2 text-center text-[11px] text-slate-600">
                {fa ? "حداقل یک علامت انتخاب کنید." : "Select at least one symptom."}
              </p>
            )}
          </div>
        </div>

        <div className="space-y-4 lg:col-span-7">
          {loading && <LoadingSkeleton rows={4} />}
          {error && (
            <EmptyState
              title={fa ? "مشاوره ناموفق بود" : "Consult failed"}
              description={
                fa
                  ? "مغز مرکزی پاسخ نداد. علائم را بررسی و دوباره بفرستید."
                  : "The central brain did not respond. Review the inputs and send again."
              }
            />
          )}
          {!result && !loading && !error && (
            <div className="glass flex min-h-80 flex-col items-center justify-center p-8 text-center">
              <div className="grid h-14 w-14 place-items-center rounded-2xl bg-mint-500/10 ring-1 ring-mint-400/25">
                <IconBrain className="h-7 w-7 text-mint-400" />
              </div>
              <h3 className="mt-4 font-display text-lg font-semibold text-white">
                {fa ? "آماده مشاوره" : "Ready to consult"}
              </h3>
              <p className="mt-1.5 max-w-sm text-[12.5px] leading-relaxed text-slate-500">
                {fa
                  ? "علائم و عوامل خطر را انتخاب کنید تا مغز مرکزی، مسیر درخواست را تشخیص داده و عوامل مرتبط را هم‌زمان فراخوانی کند."
                  : "Select symptoms and risk factors so the central brain can route the request and invoke the relevant agents in parallel."}
              </p>
            </div>
          )}

          {result && (
            <div className="space-y-3">
              {result.emergency && (
                <EmergencyBanner
                  text={fa
                    ? "علامت هشدار اورژانسی شناسایی شد. همین حالا با اورژانس تماس بگیرید (۱۱۵ / ۱۱۲) یا به نزدیک‌ترین اورژانس بروید."
                    : "Emergency red flags detected. Call emergency services now (112 / 911) or go to the nearest emergency department."}
                />
              )}

              <div className="glass p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{fa ? "خروجی مغز مرکزی" : "Central brain output"}</p>
                    <p className="mt-0.5 font-display text-lg font-semibold text-white">
                      {topDifferential ? (fa ? topDifferential.name_fa : topDifferential.name_en) : fa ? "بدون فرضیه غالب" : "No leading hypothesis"}
                    </p>
                  </div>
                  <div className="w-40">
                    <ConfidenceBar value={result.confidence} label={fa ? "اطمینان کلی" : "Overall confidence"} />
                  </div>
                </div>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  <span className="chip border-accent/30 text-accent-soft">{result.engine}</span>
                  <span className="chip">{result.llm_used ? (fa ? "مدل زبانی: بله" : "LLM: yes") : (fa ? "مدل زبانی: خیر" : "LLM: no")}</span>
                  <span className="chip">{result.confidence_type}</span>
                  {result.routed_agents.map((a) => (
                    <span key={a} className="chip border-mint-400/20 bg-mint-400/[0.06] text-mint-300/90">{a}</span>
                  ))}
                </div>
              </div>

              {result.contradictions.length > 0 && (
                <div className="glass border-amberish-500/30 bg-amberish-500/[0.06] p-4">
                  <div className="flex items-center gap-2">
                    <IconAlert className="h-4 w-4 text-amberish-400" />
                    <h3 className="text-[13px] font-semibold text-amberish-400">{fa ? "ناهم‌خوانی عوامل" : "Agent disagreement"}</h3>
                  </div>
                  {result.contradictions.map((c) => (
                    <p key={c.type} className="mt-1.5 text-[12px] leading-relaxed text-slate-300">
                      {fa ? c.message_fa : c.message_en}
                    </p>
                  ))}
                </div>
              )}

              {result.agents.map((a) => (
                <article key={a.agent} className="glass p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {a.safety?.emergency_notice ? (
                        <IconAlert className="h-4 w-4 text-coral-400" />
                      ) : (
                        <IconCheck className="h-4 w-4 text-mint-400" />
                      )}
                      <h3 className="text-[13px] font-semibold text-fg-strong">{a.agent}</h3>
                      {/* Engine is shown per agent so a deterministic answer can
                          never be mistaken for an LLM one. */}
                      <span className="chip !py-0.5 !text-[10px]">{a.engine}</span>
                    </div>
                    <span className="text-[11px] tabular-nums text-fg-muted">{a.latency_ms} ms</span>
                  </div>
                  <p className="mt-2 text-[12.5px] leading-relaxed text-fg">
                    {fa ? a.content_fa : a.content_en}
                  </p>

                  <div className="mt-2 flex items-center justify-between gap-3">
                    <p className="text-[11px] text-fg-muted">
                      {fa ? "اطمینان" : "Confidence"} {(a.confidence * 100).toFixed(0)}% · {a.confidence_type}
                    </p>
                    <div className="w-24"><ConfidenceBar value={a.confidence} /></div>
                  </div>

                  {a.evidence.length > 0 && (
                    <details className="group mt-2.5 rounded-lg border border-white/10 bg-white/[0.03] p-2">
                      <summary className="cursor-pointer list-none text-[11px] font-medium text-accent-soft marker:hidden">
                        {fa
                          ? `${a.evidence.length} منبع استنادی — نمایش`
                          : `${a.evidence.length} cited source${a.evidence.length === 1 ? "" : "s"} — show`}
                      </summary>
                      <ul className="mt-1.5 space-y-1">
                        {a.evidence.map((ev, i) => (
                          <li key={`${ev.source}-${i}`} className="text-[11px] leading-relaxed text-fg-muted">
                            <span className="font-medium text-fg">{ev.source}</span>
                            {" — "}
                            {ev.detail}
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                </article>
              ))}

              {/* What actually ran. Listing agents that were *not* invoked is
                  the honest inverse of a fake "thinking" animation. */}
              <p className="px-1 text-[11px] leading-relaxed text-fg-muted">
                {fa
                  ? `اجرا شد: ${result.routed_agents.join("، ")}. موتور: ${result.engine}. ${
                      result.llm_used ? "یک مدل زبانی در این پاسخ دخالت داشته است." : "بدون مدل زبانی — خروجی کاملاً قطعی و قاعده‌محور است."
                    }`
                  : `Ran: ${result.routed_agents.join(", ")}. Engine: ${result.engine}. ${
                      result.llm_used ? "A language model contributed to this answer." : "No language model — the output is fully deterministic and rule-based."
                    }`}
              </p>

              <div className="glass p-4">
                <div className="flex items-center gap-2">
                  <IconShield className="h-4 w-4 text-slate-400" />
                  <h3 className="text-[13px] font-semibold text-white">{fa ? "محدودیت‌ها" : "Limitations"}</h3>
                </div>
                <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">
                  {fa ? result.limitations_fa : result.limitations_en}
                </p>
                <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
                  {fa ? result.disclaimer.fa : result.disclaimer.en}
                </p>
                {topDifferential && (
                  <Link href={`/diseases/${topDifferential.slug}`} className="link mt-2 inline-block text-[12px]">
                    {fa ? "مطالعه بیماری →" : "Read the disease page →"}
                  </Link>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}
