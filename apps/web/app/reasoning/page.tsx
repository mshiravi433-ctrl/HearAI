"use client";

import { useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type Stage = {
  key: string;
  label: { en: string; fa: string };
  status: "complete" | "partial" | "missing" | "not_applicable";
  summary_en: string;
  summary_fa: string;
  items: Record<string, unknown>[];
  caveat_en: string;
  caveat_fa: string;
};

type Trace = {
  engine: string;
  intended_use: { en: string; fa: string };
  stages: Stage[];
  missing_information: string[];
  confidence: { type: string; note_en: string; note_fa: string };
  review_status: string;
};

const STATUS_STYLE: Record<string, { dot: string; text: string; border: string }> = {
  complete: { dot: "bg-emerald-400", text: "text-emerald-300", border: "border-emerald-400/25" },
  partial: { dot: "bg-amber-400", text: "text-amber-300", border: "border-amber-400/25" },
  missing: { dot: "bg-rose-400", text: "text-rose-300", border: "border-rose-400/25" },
  not_applicable: { dot: "bg-slate-500", text: "text-slate-400", border: "border-slate-400/20" },
};

const STATUS_LABEL = {
  complete: { en: "complete", fa: "کامل" },
  partial: { en: "partial", fa: "ناقص" },
  missing: { en: "missing", fa: "غایب" },
  not_applicable: { en: "n/a", fa: "نامرتبط" },
};

const QUICK_CASES: { id: string; label: { en: string; fa: string }; body: Record<string, unknown> }[] = [
  {
    id: "stemi",
    label: { en: "Acute chest pain, 62 M", fa: "درد حاد قفسه سینه، مرد ۶۲ ساله" },
    body: {
      symptoms: ["chest pain", "diaphoresis", "nausea"],
      age: 62,
      sex: "male",
      risk_factors: ["hypertension", "smoking"],
      duration_days: 0,
    },
  },
  {
    id: "hfpef",
    label: { en: "Progressive dyspnoea, 78 F", fa: "تنگی نفس پیشرونده، زن ۷۸ ساله" },
    body: {
      symptoms: ["dyspnoea", "oedema", "fatigue", "orthopnoea"],
      age: 78,
      sex: "female",
      risk_factors: ["hypertension", "diabetes"],
      duration_days: 45,
    },
  },
  {
    id: "sparse",
    label: { en: "Sparse input — palpitations only", fa: "ورودی ناقص — فقط تپش قلب" },
    body: { symptoms: ["palpitations"] },
  },
];

/* ------------------------------------------------------------ rendering */

function StageCard({ stage, index }: { stage: Stage; index: number }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [open, setOpen] = useState(index < 4);
  const style = STATUS_STYLE[stage.status] ?? STATUS_STYLE.missing;

  return (
    <GlassCard className={`!p-0 overflow-hidden border ${style.border}`}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-start gap-3 px-4 py-3 text-start transition hover:bg-white/[0.02]"
      >
        <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-white/[0.06] font-mono text-[10.5px] text-slate-400">
          {index + 1}
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-2">
            <span className="text-[13px] font-semibold text-white">
              {fa ? stage.label.fa : stage.label.en}
            </span>
            <span className={`inline-flex items-center gap-1 text-[10px] ${style.text}`}>
              <span className={`h-1.5 w-1.5 rounded-full ${style.dot}`} />
              {fa ? STATUS_LABEL[stage.status].fa : STATUS_LABEL[stage.status].en}
            </span>
          </span>
          <span className="mt-1 block text-[11.5px] leading-relaxed text-slate-400">
            {fa ? stage.summary_fa : stage.summary_en}
          </span>
        </span>
        <span className={`mt-1 shrink-0 text-slate-600 transition ${open ? "rotate-90" : ""}`}>›</span>
      </button>

      {open && (stage.items.length > 0 || stage.caveat_en) && (
        <div className="border-t px-4 py-3" style={{ borderColor: "var(--glass-border)" }}>
          {stage.items.length > 0 && (
            <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-lg bg-black/25 p-2.5 font-mono text-[10.5px] leading-relaxed text-slate-400">
              {JSON.stringify(stage.items, null, 1)}
            </pre>
          )}
          {stage.caveat_en && (
            <p
              className={`mt-2 border-l-2 pl-2.5 text-[11px] leading-relaxed ${
                stage.status === "complete"
                  ? "border-slate-500/40 text-slate-500"
                  : "border-amber-400/40 text-amber-200/75"
              }`}
            >
              {fa ? stage.caveat_fa : stage.caveat_en}
            </p>
          )}
        </div>
      )}
    </GlassCard>
  );
}

/* ----------------------------------------------------------------- page */

export default function ReasoningPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [symptoms, setSymptoms] = useState("chest pain, diaphoresis, nausea");
  const [age, setAge] = useState("62");
  const [sex, setSex] = useState<"" | "male" | "female">("male");
  const [riskFactors, setRiskFactors] = useState("hypertension, smoking");
  const [duration, setDuration] = useState("0");
  const [trace, setTrace] = useState<Trace | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (body?: Record<string, unknown>) => {
    setBusy(true);
    setError(null);
    try {
      const payload =
        body ??
        {
          symptoms: symptoms.split(",").map((s) => s.trim()).filter(Boolean),
          age: age.trim() ? Number(age) : null,
          sex: sex || null,
          risk_factors: riskFactors.split(",").map((s) => s.trim()).filter(Boolean),
          duration_days: duration.trim() ? Number(duration) : null,
        };
      const res = await api.reasoningTrace(payload);
      setTrace(res as unknown as Trace);
    } catch {
      setError(
        fa ? "اجرای خط لوله استدلال ناموفق بود." : "The reasoning pipeline could not be run.",
      );
    } finally {
      setBusy(false);
    }
  };

  const applyPreset = (body: Record<string, unknown>) => {
    const list = (body.symptoms as string[]) ?? [];
    setSymptoms(list.join(", "));
    setAge(body.age != null ? String(body.age) : "");
    setSex((body.sex as "" | "male" | "female") ?? "");
    setRiskFactors(((body.risk_factors as string[]) ?? []).join(", "));
    setDuration(body.duration_days != null ? String(body.duration_days) : "");
    run(body);
  };

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "استدلال بالینی" : "Clinical reasoning"}
        title={fa ? "خط لوله استدلال ساختاریافته" : "Structured reasoning pipeline"}
        description={
          fa
            ? "ده مرحله، از کیفیت داده تا پیگیری. هر مرحله آنچه را نمی‌داند اعلام می‌کند؛ داده غایب، طبیعی فرض نمی‌شود."
            : "Ten stages, from data quality to follow-up. Each stage states what it does not know; missing data is never assumed normal."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "استدلال" : "Reasoning" },
        ]}
      />

      {/* --------------------------------------------------------- input */}
      <GlassCard className="mb-5 !p-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="sm:col-span-2">
            <span className="mb-1 block text-[10.5px] font-medium uppercase tracking-wider text-slate-500">
              {fa ? "علائم (با کاما جدا کنید)" : "Symptoms (comma separated)"}
            </span>
            <textarea
              value={symptoms}
              onChange={(e) => setSymptoms(e.target.value)}
              rows={2}
              className="w-full rounded-lg border bg-black/25 px-2.5 py-2 text-[12px] text-slate-200 outline-none focus:border-brand-cyan/50"
              style={{ borderColor: "var(--glass-border)" }}
              placeholder={fa ? "درد قفسه سینه، تنگی نفس…" : "chest pain, dyspnoea…"}
            />
          </label>

          <label>
            <span className="mb-1 block text-[10.5px] font-medium uppercase tracking-wider text-slate-500">
              {fa ? "سن (خالی = نامعلوم)" : "Age (blank = unknown)"}
            </span>
            <input
              value={age}
              onChange={(e) => setAge(e.target.value)}
              inputMode="numeric"
              className="w-full rounded-lg border bg-black/25 px-2.5 py-2 text-[12px] text-slate-200 outline-none focus:border-brand-cyan/50"
              style={{ borderColor: "var(--glass-border)" }}
            />
          </label>

          <label>
            <span className="mb-1 block text-[10.5px] font-medium uppercase tracking-wider text-slate-500">
              {fa ? "جنسیت (خالی = نامعلوم)" : "Sex (blank = unknown)"}
            </span>
            <select
              value={sex}
              onChange={(e) => setSex(e.target.value as "" | "male" | "female")}
              className="w-full rounded-lg border bg-black/25 px-2.5 py-2 text-[12px] text-slate-200 outline-none focus:border-brand-cyan/50"
              style={{ borderColor: "var(--glass-border)" }}
            >
              <option value="">{fa ? "نامعلوم" : "unknown"}</option>
              <option value="male">{fa ? "مرد" : "male"}</option>
              <option value="female">{fa ? "زن" : "female"}</option>
            </select>
          </label>

          <label>
            <span className="mb-1 block text-[10.5px] font-medium uppercase tracking-wider text-slate-500">
              {fa ? "عوامل خطر" : "Risk factors"}
            </span>
            <input
              value={riskFactors}
              onChange={(e) => setRiskFactors(e.target.value)}
              className="w-full rounded-lg border bg-black/25 px-2.5 py-2 text-[12px] text-slate-200 outline-none focus:border-brand-cyan/50"
              style={{ borderColor: "var(--glass-border)" }}
            />
          </label>

          <label>
            <span className="mb-1 block text-[10.5px] font-medium uppercase tracking-wider text-slate-500">
              {fa ? "مدت (روز، خالی = نامعلوم)" : "Duration (days, blank = unknown)"}
            </span>
            <input
              value={duration}
              onChange={(e) => setDuration(e.target.value)}
              inputMode="numeric"
              className="w-full rounded-lg border bg-black/25 px-2.5 py-2 text-[12px] text-slate-200 outline-none focus:border-brand-cyan/50"
              style={{ borderColor: "var(--glass-border)" }}
            />
          </label>
        </div>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <button
            onClick={() => run()}
            disabled={busy || !symptoms.trim()}
            className="rounded-lg bg-brand-cyan/90 px-4 py-2 text-[12px] font-medium text-slate-900 transition hover:bg-brand-cyan disabled:opacity-40"
          >
            {busy ? (fa ? "در حال اجرا…" : "Running…") : fa ? "اجرای استدلال" : "Run reasoning"}
          </button>
          <span className="text-[10.5px] text-slate-600">
            {fa ? "یا یک نمونه را بارگذاری کنید:" : "or load an example:"}
          </span>
          {QUICK_CASES.map((c) => (
            <button
              key={c.id}
              onClick={() => applyPreset(c.body)}
              className="rounded-full border px-2.5 py-1 text-[10.5px] text-slate-400 transition hover:border-brand-cyan/40 hover:text-white"
              style={{ borderColor: "var(--glass-border)" }}
            >
              {fa ? c.label.fa : c.label.en}
            </button>
          ))}
        </div>
      </GlassCard>

      {error && <ErrorBox message={error} onRetry={() => run()} />}
      {busy && !trace && (
        <div className="grid h-32 place-items-center">
          <Spinner label={fa ? "در حال استدلال…" : "Reasoning…"} />
        </div>
      )}

      {trace && (
        <>
          {/* -------------------------------------------------- intended use */}
          <div className="mb-4 rounded-xl border border-amber-400/25 bg-amber-400/[0.05] px-3.5 py-2.5">
            <p className="text-[11.5px] leading-relaxed text-amber-200/85">
              {fa ? trace.intended_use.fa : trace.intended_use.en}
            </p>
          </div>

          {/* ------------------------------------------------------- stages */}
          <div className="space-y-2.5">
            {trace.stages.map((stage, index) => (
              <StageCard key={stage.key} stage={stage} index={index} />
            ))}
          </div>

          {/* -------------------------------------------- missing + confidence */}
          <div className="mt-4 grid gap-3 md:grid-cols-2">
            <GlassCard className="!p-3.5">
              <h3 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                {fa ? "اطلاعات غایب" : "Missing information"}
              </h3>
              {trace.missing_information.length === 0 ? (
                <p className="text-[11.5px] text-slate-500">
                  {fa ? "هیچ اطلاعات غایبی گزارش نشد." : "No missing information reported."}
                </p>
              ) : (
                <ul className="space-y-1">
                  {trace.missing_information.map((m) => (
                    <li key={m} className="text-[11.5px] text-slate-400">
                      • {m.replace(/_/g, " ")}
                    </li>
                  ))}
                </ul>
              )}
            </GlassCard>

            <GlassCard className="!p-3.5">
              <h3 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                {fa ? "سطح اطمینان" : "Confidence"}
              </h3>
              <p className="mb-2 inline-flex rounded-full border border-rose-400/30 bg-rose-400/[0.07] px-2 py-0.5 font-mono text-[10px] text-rose-300">
                {trace.confidence.type}
              </p>
              <p className="text-[11.5px] leading-relaxed text-slate-400">
                {fa ? trace.confidence.note_fa : trace.confidence.note_en}
              </p>
            </GlassCard>
          </div>

          <p className="mt-3 font-mono text-[10px] text-slate-600">{trace.review_status}</p>

          <div className="mt-3 flex flex-wrap gap-3 text-[11.5px]">
            <Link
              href="/graph"
              className="text-brand-cyan transition hover:underline"
            >
              {fa ? "دیدن این روابط در گراف دانش" : "See these relationships in the knowledge graph"} →
            </Link>
            <Link href="/brain" className="text-brand-cyan transition hover:underline">
              {fa ? "پرسش از دستیار دانش" : "Ask the knowledge assistant"} →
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
