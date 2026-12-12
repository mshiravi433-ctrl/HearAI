"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Disclaimer, ErrorBox, PageHeader, Severity } from "@/components/ui";
import { EmptyState } from "@/components/design";
import { IconAlert, IconBrain, IconCheck, IconPulse, IconShield } from "@/components/Icons";
import { api } from "@/lib/api";

type Result = Awaited<ReturnType<typeof api.analyse>>;

const SYMPTOMS = [
  { key: "chest_pain", en: "Chest pain", fa: "درد قفسه سینه" },
  { key: "diaphoresis", en: "Sweating", fa: "تعریق" },
  { key: "dyspnoea", en: "Breathlessness", fa: "تنگی نفس" },
  { key: "palpitations", en: "Palpitations", fa: "تپش قلب" },
  { key: "syncope", en: "Fainting", fa: "غش" },
  { key: "orthopnoea", en: "Orthopnoea", fa: "ارتوپنه" },
  { key: "oedema", en: "Ankle swelling", fa: "ادم مچ پا" },
  { key: "fatigue", en: "Fatigue", fa: "خستگی" },
  { key: "radiating_pain", en: "Radiating pain", fa: "انتشار درد" },
  { key: "back_or_tearing_pain", en: "Tearing back pain", fa: "درد پاره‌شدنی پشت" },
  { key: "fever", en: "Fever", fa: "تب" },
  { key: "weight_gain", en: "Rapid weight gain", fa: "افزایش وزن سریع" },
];

const RISKS = [
  { key: "hypertension", en: "Hypertension", fa: "پرفشاری خون" },
  { key: "diabetes", en: "Diabetes", fa: "دیابت" },
  { key: "smoking", en: "Smoking", fa: "سیگار" },
  { key: "hyperlipidaemia", en: "High cholesterol", fa: "کلسترول بالا" },
  { key: "family_history_scd", en: "Family history of SCD", fa: "سابقه خانوادگی مرگ ناگهانی" },
  { key: "immobilisation", en: "Immobility", fa: "بی‌حرکتی" },
];

const LABS = [
  { key: "troponin_ng_l", en: "Troponin", fa: "تروپونین", unit: "ng/L" },
  { key: "potassium_mmol_l", en: "Potassium", fa: "پتاسیم", unit: "mmol/L" },
  { key: "sodium_mmol_l", en: "Sodium", fa: "سدیم", unit: "mmol/L" },
  { key: "creatinine_mg_dl", en: "Creatinine", fa: "کراتینین", unit: "mg/dL" },
  { key: "glucose_mg_dl", en: "Glucose", fa: "گلوکز", unit: "mg/dL" },
  { key: "haemoglobin_g_dl", en: "Haemoglobin", fa: "هموگلوبین", unit: "g/dL" },
  { key: "inr", en: "INR", fa: "INR", unit: "" },
];

const SEV_TONE: Record<string, string> = {
  critical: "text-coral-400",
  major: "text-amber-400",
  moderate: "text-amber-300",
  minor: "text-slate-400",
  info: "text-slate-500",
};

export default function AnalyserPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [symptoms, setSymptoms] = useState<string[]>([]);
  const [risks, setRisks] = useState<string[]>([]);
  const [age, setAge] = useState("");
  const [sex, setSex] = useState<"" | "male" | "female">("");
  const [vitals, setVitals] = useState({ sbp: "", dbp: "", heart_rate: "", spo2: "", temperature_c: "" });
  const [labs, setLabs] = useState<Record<string, string>>({});
  const [ecg, setEcg] = useState({ heart_rate: "", pr_ms: "", qrs_ms: "", qtc_ms: "" });
  const [drugs, setDrugs] = useState<string[]>([]);
  const [drugList, setDrugList] = useState<{ slug: string; name: string; drug_class: string; origin?: string }[]>([]);
  const [drugQuery, setDrugQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api
      .drugs(lang)
      .then((r) => setDrugList(r.items.map((d) => ({ ...d, origin: (d as { origin?: string }).origin }))))
      .catch(() => undefined);
  }, [lang]);

  const toggle = (arr: string[], set: (v: string[]) => void, key: string) =>
    set(arr.includes(key) ? arr.filter((k) => k !== key) : [...arr, key]);

  const num = (v: string): number | undefined => (v.trim() === "" ? undefined : Number(v));

  const submit = async () => {
    setBusy(true);
    setError(false);
    try {
      const payload: Record<string, unknown> = { symptoms, risk_factors: risks, drugs };
      if (age.trim()) payload.age = Number(age);
      if (sex) payload.sex = sex;

      const vit: Record<string, number> = {};
      for (const [k, v] of Object.entries(vitals)) {
        const n = num(v);
        if (n !== undefined && !Number.isNaN(n)) vit[k] = n;
      }
      if (Object.keys(vit).length) payload.vitals = vit;

      const lab: Record<string, number> = {};
      for (const [k, v] of Object.entries(labs)) {
        const n = num(v);
        if (n !== undefined && !Number.isNaN(n)) lab[k] = n;
      }
      if (Object.keys(lab).length) payload.labs = lab;

      const ec: Record<string, number> = {};
      for (const [k, v] of Object.entries(ecg)) {
        const n = num(v);
        if (n !== undefined && !Number.isNaN(n)) ec[k] = n;
      }
      if (Object.keys(ec).length) payload.ecg = ec;

      const r = await api.analyse(payload);
      setResult(r);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  const reset = () => {
    setSymptoms([]);
    setRisks([]);
    setAge("");
    setSex("");
    setVitals({ sbp: "", dbp: "", heart_rate: "", spo2: "", temperature_c: "" });
    setLabs({});
    setEcg({ heart_rate: "", pr_ms: "", qrs_ms: "", qtc_ms: "" });
    setDrugs([]);
    setResult(null);
    setError(false);
  };

  const filteredDrugs = useMemo(() => {
    const n = drugQuery.trim().toLowerCase();
    if (!n) return drugList.slice(0, 10);
    return drugList.filter((d) => d.name.toLowerCase().includes(n) || d.slug.includes(n)).slice(0, 10);
  }, [drugList, drugQuery]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "تحلیل‌گر" : "Analyser" },
        ]}
        eyebrow={fa ? "موتور تحلیل‌گر" : "Analyser engine"}
        title={fa ? "تحلیل یکپارچه بیمار" : "Unified Patient Analyser"}
        description={
          fa
            ? "علائم، علائم حیاتی، آزمایش‌ها، ECG و داروها را با هم می‌خواند و یافته‌ها، هشدارهای متقاطع و تداخل‌ها را در یک تصویر بالینی یکپارچه می‌دهد."
            : "Reads symptoms, vitals, labs, ECG and medications together and returns findings, cross-domain signals and interaction risk in one clinical picture."
        }
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-5">
          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "علائم" : "Symptoms"}</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {SYMPTOMS.map((s) => (
                <Chip key={s.key} active={symptoms.includes(s.key)} onClick={() => toggle(symptoms, setSymptoms, s.key)}>
                  {fa ? s.fa : s.en}
                </Chip>
              ))}
            </div>
            <div className="mt-3 flex flex-wrap gap-1.5">
              {RISKS.map((s) => (
                <Chip key={s.key} active={risks.includes(s.key)} onClick={() => toggle(risks, setRisks, s.key)} tone="indigo">
                  {fa ? s.fa : s.en}
                </Chip>
              ))}
            </div>
            <div className="mt-3 flex gap-2">
              <input
                value={age}
                onChange={(e) => setAge(e.target.value)}
                inputMode="numeric"
                placeholder={fa ? "سن" : "Age"}
                className="w-20 rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-[12px] text-slate-200 outline-none focus:border-mint-400/40"
              />
              <div className="flex gap-1">
                {(["male", "female"] as const).map((s) => (
                  <Chip key={s} active={sex === s} onClick={() => setSex(sex === s ? "" : s)}>
                    {fa ? (s === "male" ? "مرد" : "زن") : s}
                  </Chip>
                ))}
              </div>
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "علائم حیاتی" : "Vitals"}</h3>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <Field label="SBP" unit="mmHg" value={vitals.sbp} onChange={(v) => setVitals({ ...vitals, sbp: v })} />
              <Field label="DBP" unit="mmHg" value={vitals.dbp} onChange={(v) => setVitals({ ...vitals, dbp: v })} />
              <Field label={fa ? "ضربان" : "HR"} unit="bpm" value={vitals.heart_rate} onChange={(v) => setVitals({ ...vitals, heart_rate: v })} />
              <Field label="SpO₂" unit="%" value={vitals.spo2} onChange={(v) => setVitals({ ...vitals, spo2: v })} />
              <Field label={fa ? "دما" : "Temp"} unit="°C" value={vitals.temperature_c} onChange={(v) => setVitals({ ...vitals, temperature_c: v })} />
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "آزمایش‌ها" : "Labs"}</h3>
            <div className="mt-2 grid grid-cols-2 gap-2">
              {LABS.map((l) => (
                <Field
                  key={l.key}
                  label={fa ? l.fa : l.en}
                  unit={l.unit}
                  value={labs[l.key] ?? ""}
                  onChange={(v) => setLabs({ ...labs, [l.key]: v })}
                />
              ))}
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "اندازه‌گیری‌های ECG" : "ECG measurements"}</h3>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <Field label="HR" unit="bpm" value={ecg.heart_rate} onChange={(v) => setEcg({ ...ecg, heart_rate: v })} />
              <Field label="PR" unit="ms" value={ecg.pr_ms} onChange={(v) => setEcg({ ...ecg, pr_ms: v })} />
              <Field label="QRS" unit="ms" value={ecg.qrs_ms} onChange={(v) => setEcg({ ...ecg, qrs_ms: v })} />
              <Field label="QTc" unit="ms" value={ecg.qtc_ms} onChange={(v) => setEcg({ ...ecg, qtc_ms: v })} />
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "داروها" : "Medications"}</h3>
            {drugs.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-1.5">
                {drugs.map((s) => (
                  <button
                    key={s}
                    onClick={() => setDrugs(drugs.filter((d) => d !== s))}
                    className="inline-flex items-center gap-1 rounded-md bg-mint-500/15 px-2 py-1 text-[11px] text-mint-300 ring-1 ring-mint-400/30"
                  >
                    {drugList.find((d) => d.slug === s)?.name ?? s}
                    <span className="text-mint-400/70">×</span>
                  </button>
                ))}
              </div>
            )}
            <input
              value={drugQuery}
              onChange={(e) => setDrugQuery(e.target.value)}
              placeholder={fa ? "جستجوی دارو…" : "Search drug…"}
              className="mt-2 w-full rounded-lg border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-[12px] text-slate-200 outline-none focus:border-mint-400/40"
            />
            <div className="mt-1.5 max-h-36 space-y-0.5 overflow-y-auto">
              {filteredDrugs.map((d) => (
                <button
                  key={d.slug}
                  onClick={() => !drugs.includes(d.slug) && setDrugs([...drugs, d.slug])}
                  disabled={drugs.includes(d.slug)}
                  className="flex w-full items-center justify-between rounded px-2 py-1 text-start text-[11.5px] text-slate-400 transition hover:bg-white/[0.04] hover:text-slate-200 disabled:opacity-40"
                >
                  <span>{d.name}</span>
                  <span className="text-[10px] text-slate-600">
                    {d.origin === "herbal" ? (fa ? "گیاهی" : "herbal") : d.drug_class.split(" ")[0]}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="flex gap-2">
            <button onClick={submit} disabled={busy} className="btn-primary flex-1 !py-2.5">
              <IconBrain className="h-4 w-4" />
              {busy ? (fa ? "در حال تحلیل…" : "Analysing…") : fa ? "تحلیل" : "Analyse"}
            </button>
            <button onClick={reset} className="btn-ghost !py-2.5">{fa ? "پاک کردن" : "Reset"}</button>
          </div>
        </div>

        <div className="space-y-3 lg:col-span-7">
          {error && (
            <EmptyState
              title={fa ? "تحلیل ناموفق بود." : "Analysis failed."}
              description={
                fa
                  ? "اتصال به API برقرار نشد. داده‌های واردشده حفظ شده‌اند."
                  : "The API could not be reached. Your inputs are preserved."
              }
              action={
                <button onClick={submit} className="btn-ghost !py-1.5 !text-xs">
                  {fa ? "تلاش دوباره" : "Try again"}
                </button>
              }
            />
          )}

          {!result && !error && (
            <div className="glass flex flex-col items-center justify-center p-10 text-center">
              <div className="grid h-14 w-14 place-items-center rounded-2xl bg-mint-500/10 ring-1 ring-mint-400/25">
                <IconPulse className="h-7 w-7 text-mint-400" />
              </div>
              <p className="mt-3 max-w-sm text-[12.5px] leading-relaxed text-slate-400">
                {fa
                  ? "هرچه داده بیشتری وارد کنید، تحلیل دقیق‌تر می‌شود. با فقط یک علامت هم کار می‌کند، اما یافته‌ها وقتی بیشتر می‌شوند که آزمایش و ECG هم بدهید."
                  : "The more you provide, the sharper the picture. It works with a single symptom, but findings multiply when labs and ECG are included."}
              </p>
            </div>
          )}

          {result?.status === "insufficient_input" && (
            <ErrorBox message={fa ? (result.message_fa ?? "") : (result.message_en ?? "")} />
          )}

          {result?.status === "ok" && (
            <>
              <div
                className={`card border-s-4 p-4 ${
                  result.overall_severity === "critical"
                    ? "border-s-coral-500"
                    : result.overall_severity === "major"
                      ? "border-s-amber-400"
                      : "border-s-mint-400"
                }`}
              >
                <div className="flex items-center justify-between">
                  <h3 className="text-[12px] font-semibold uppercase tracking-wider text-slate-400">
                    {fa ? "شدت کلی" : "Overall severity"}
                  </h3>
                  <Severity severity={result.overall_severity ?? "info"} />
                </div>
                <div className="mt-2 space-y-1.5">
                  {result.urgencies?.map((u, i) => (
                    <p key={i} className="text-[12.5px] leading-relaxed text-slate-300">
                      <span className="me-1.5 rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] uppercase text-slate-400">
                        {u.source}
                      </span>
                      {fa ? u.explanation_fa : u.explanation_en}
                    </p>
                  ))}
                </div>
              </div>

              {result.findings && result.findings.length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-2 flex items-center gap-1.5 text-[12px] font-semibold text-white">
                    <IconAlert className="h-4 w-4 text-amber-400" />
                    {fa ? `یافته‌ها (${result.findings.length})` : `Findings (${result.findings.length})`}
                  </h3>
                  <div className="space-y-2">
                    {result.findings.map((f) => (
                      <div key={f.rule_id} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
                        <div className="flex items-start justify-between gap-2">
                          <p className={`text-[12.5px] font-semibold ${SEV_TONE[f.severity] ?? ""}`}>
                            {fa ? f.title_fa : f.title_en}
                          </p>
                          <span className="shrink-0 text-[9.5px] uppercase tracking-wide text-slate-600">{f.domain}</span>
                        </div>
                        <p className="mt-1 text-[11.5px] leading-relaxed text-slate-400">{fa ? f.detail_fa : f.detail_en}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {result.cross_signals && result.cross_signals.length > 0 && (
                <div className="glass border-coral-500/25 bg-coral-500/[0.04] p-4">
                  <h3 className="mb-2 flex items-center gap-1.5 text-[12px] font-semibold text-coral-200">
                    <IconShield className="h-4 w-4" />
                    {fa ? "هشدارهای متقاطع" : "Cross-domain signals"}
                  </h3>
                  <div className="space-y-2">
                    {result.cross_signals.map((c) => (
                      <div key={c.rule_id}>
                        <p className="text-[12.5px] font-semibold text-coral-100">{fa ? c.title_fa : c.title_en}</p>
                        <p className="mt-0.5 text-[11.5px] leading-relaxed text-slate-300">{fa ? c.detail_fa : c.detail_en}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {result.medication_issues?.ddi && result.medication_issues.ddi.interactions.length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-2 text-[12px] font-semibold text-white">{fa ? "تداخل دارویی" : "Drug interactions"}</h3>
                  <div className="space-y-2">
                    {result.medication_issues.ddi.interactions.map((i) => (
                      <div key={i.id} className="rounded-lg border border-white/[0.06] p-2.5">
                        <div className="flex items-center gap-2">
                          <Severity severity={i.severity} />
                          <span className="text-[11.5px] font-medium text-slate-300">
                            {i.drug_a} + {i.drug_b}
                          </span>
                        </div>
                        <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
                          {fa ? i.management_fa : i.management_en}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {result.differential?.differential?.length ? (
                <div className="glass p-4">
                  <h3 className="mb-2 text-[12px] font-semibold text-white">
                    {fa ? "تشخیص‌های افتراقی (فرضیه)" : "Differential hypotheses"}
                  </h3>
                  <div className="space-y-1.5">
                    {result.differential.differential.slice(0, 5).map((d) => (
                      <Link
                        key={d.slug}
                        href={`/diseases/${d.slug}`}
                        className="flex items-center gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2 transition hover:border-mint-400/30"
                      >
                        <span className="grid h-5 w-5 place-items-center rounded bg-white/[0.06] text-[10px] text-slate-400 tabular-nums">
                          {d.rank}
                        </span>
                        <span className="flex-1 text-[12px] text-slate-300">{fa ? d.name_fa : d.name_en}</span>
                        <span className="text-[10.5px] text-slate-500 tabular-nums">
                          {d.heuristic_confidence}%
                        </span>
                      </Link>
                    ))}
                  </div>
                </div>
              ) : null}

              {result.data_gaps && result.data_gaps.length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-1.5 text-[12px] font-semibold text-white">{fa ? "داده‌های غایب" : "Missing data"}</h3>
                  <ul className="space-y-1">
                    {result.data_gaps.map((g) => (
                      <li key={g} className="text-[11.5px] text-slate-400">• {g}</li>
                    ))}
                  </ul>
                </div>
              )}

              {result.next_steps_en && (
                <div className="glass p-4">
                  <h3 className="mb-1.5 text-[12px] font-semibold text-white">{fa ? "قدم‌های بعدی" : "Next steps"}</h3>
                  <ul className="space-y-1">
                    {(fa ? result.next_steps_fa : result.next_steps_en)?.map((s, i) => (
                      <li key={i} className="flex gap-2 text-[11.5px] leading-relaxed text-slate-400">
                        <IconCheck className="mt-0.5 h-3 w-3 shrink-0 text-mint-400" />
                        {s}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <p className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-[11px] leading-relaxed text-slate-500">
                {fa ? result.limitations_fa : result.limitations_en}
              </p>
            </>
          )}
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}

function Chip({
  active,
  onClick,
  children,
  tone = "mint",
}: {
  active: boolean;
  onClick: () => void;
  children: React.ReactNode;
  tone?: "mint" | "indigo";
}) {
  const on =
    tone === "mint"
      ? "bg-mint-500/15 text-mint-300 ring-mint-400/30"
      : "bg-indigo-500/15 text-indigo-300 ring-indigo-400/30";
  return (
    <button
      onClick={onClick}
      className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium ring-1 transition ${
        active ? on : "text-slate-400 ring-transparent hover:bg-white/[0.04] hover:text-slate-200"
      }`}
    >
      {children}
    </button>
  );
}

function Field({
  label,
  unit,
  value,
  onChange,
}: {
  label: string;
  unit: string;
  value: string;
  onChange: (v: string) => void;
}) {
  return (
    <label className="block">
      <span className="text-[10px] uppercase tracking-wider text-slate-500">
        {label} {unit && <span className="text-slate-600">{unit}</span>}
      </span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        inputMode="decimal"
        className="mt-0.5 w-full rounded-lg border border-white/10 bg-white/[0.03] px-2 py-1.5 text-[12px] text-slate-200 outline-none focus:border-mint-400/40"
      />
    </label>
  );
}
