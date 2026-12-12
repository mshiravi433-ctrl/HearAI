"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type ModelRecord = {
  id: string;
  name_en: string;
  name_fa: string;
  purpose_en: string;
  purpose_fa: string;
  outcome: { en: string; fa: string };
  population: { en: string; fa: string; note_en?: string; note_fa?: string };
  version: string;
  inputs: string[];
  discrimination: {
    c_statistic: number | null;
    cohort_en: string;
    cohort_fa: string;
    reported: boolean;
  };
  calibration: { reported: boolean; note_en?: string; note_fa?: string };
  validation: {
    status: string;
    label: { en: string; fa: string; meaning: { en: string; fa: string } };
    note_en: string;
    note_fa: string;
  };
  source_documents: string[];
  implemented_in_platform: boolean;
  platform_implementation_status: string;
  platform_caveat_en: string;
  platform_caveat_fa: string;
  review_status: string;
};

type Payload = {
  summary: {
    total: number;
    implemented_in_platform: number;
    documented_only: number;
    without_confirmed_c_statistic: string[];
    platform_unvalidated_implementations: string[];
    note_en: string;
    note_fa: string;
  };
  models: ModelRecord[];
  validation_levels: Record<string, { en: string; fa: string; meaning: { en: string; fa: string } }>;
};

const VALIDATION_STYLE: Record<string, string> = {
  multiple_external: "border-emerald-400/30 bg-emerald-400/[0.07] text-emerald-300",
  external: "border-sky-400/30 bg-sky-400/[0.07] text-sky-300",
  derivation_only: "border-amber-400/30 bg-amber-400/[0.07] text-amber-300",
  none: "border-slate-400/20 bg-slate-400/[0.05] text-slate-400",
};

function ModelCard({ model }: { model: ModelRecord }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [open, setOpen] = useState(false);
  const validationStyle = VALIDATION_STYLE[model.validation.status] ?? VALIDATION_STYLE.none;
  const unvalidated = model.platform_implementation_status === "demo-unvalidated";

  return (
    <GlassCard className={`!p-0 overflow-hidden ${unvalidated ? "border-amber-400/25" : ""}`}>
      <button
        onClick={() => setOpen((v) => !v)}
        className="w-full px-4 py-3 text-start transition hover:bg-white/[0.02]"
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0">
            <h3 className="text-[13.5px] font-semibold text-white">
              {fa ? model.name_fa : model.name_en}
            </h3>
            <p className="mt-0.5 text-[11px] leading-relaxed text-slate-500">
              {fa ? model.purpose_fa : model.purpose_en}
            </p>
          </div>
          <div className="flex shrink-0 flex-col items-end gap-1">
            <span className={`rounded-full border px-2 py-0.5 text-[10px] ${validationStyle}`}>
              {fa ? model.validation.label.fa : model.validation.label.en}
            </span>
            {!model.implemented_in_platform && (
              <span className="rounded-full border border-white/10 px-2 py-0.5 text-[9.5px] text-slate-500">
                {fa ? "فقط مستند" : "documented only"}
              </span>
            )}
          </div>
        </div>
      </button>

      {open && (
        <div className="border-t px-4 py-3" style={{ borderColor: "var(--glass-border)" }}>
          {unvalidated && (
            <p className="mb-3 rounded-lg border border-amber-400/30 bg-amber-400/[0.07] px-2.5 py-1.5 text-[10.5px] leading-relaxed text-amber-200/85">
              {fa ? model.platform_caveat_fa : model.platform_caveat_en}
            </p>
          )}

          <dl className="grid gap-x-4 gap-y-2 text-[11px] sm:grid-cols-2">
            <div>
              <dt className="text-[9.5px] uppercase tracking-wider text-slate-600">
                {fa ? "جمعیت" : "Population"}
              </dt>
              <dd className="text-slate-300">{fa ? model.population.fa : model.population.en}</dd>
            </div>
            <div>
              <dt className="text-[9.5px] uppercase tracking-wider text-slate-600">
                {fa ? "پیامد" : "Outcome"}
              </dt>
              <dd className="text-slate-300">{fa ? model.outcome.fa : model.outcome.en}</dd>
            </div>
            <div>
              <dt className="text-[9.5px] uppercase tracking-wider text-slate-600">
                {fa ? "نسخه" : "Version"}
              </dt>
              <dd className="font-mono text-slate-400">{model.version}</dd>
            </div>
            <div>
              <dt className="text-[9.5px] uppercase tracking-wider text-slate-600">
                {fa ? "کالیبراسیون" : "Calibration"}
              </dt>
              <dd className={model.calibration.reported ? "text-slate-300" : "text-amber-300/80"}>
                {model.calibration.reported
                  ? fa
                    ? "ارزیابی شده"
                    : "assessed"
                  : fa
                    ? "ارزیابی رسمی ثبت نشده"
                    : "no formal assessment recorded"}
              </dd>
            </div>
          </dl>

          {/* discrimination — the number is never shown without its cohort */}
          <div className="mt-3 rounded-lg border p-2.5" style={{ borderColor: "var(--glass-border)" }}>
            <div className="mb-1 flex items-baseline gap-2">
              <span className="text-[9.5px] uppercase tracking-wider text-slate-600">
                {fa ? "تمایز (c-statistic)" : "Discrimination (c-statistic)"}
              </span>
              {model.discrimination.reported ? (
                <span className="font-mono text-[13px] text-white">
                  {model.discrimination.c_statistic}
                </span>
              ) : (
                <span className="rounded bg-slate-600/30 px-1.5 py-0.5 font-mono text-[9px] text-slate-400">
                  {fa ? "تأیید نشده" : "not confirmed"}
                </span>
              )}
            </div>
            <p className="text-[10.5px] leading-relaxed text-slate-500">
              {fa ? model.discrimination.cohort_fa : model.discrimination.cohort_en}
            </p>
          </div>

          <p className="mt-2 text-[10.5px] leading-relaxed text-slate-500">
            {fa ? model.validation.note_fa : model.validation.note_en}
          </p>

          {model.inputs.length > 0 && (
            <div className="mt-2 flex flex-wrap gap-1">
              {model.inputs.map((input) => (
                <span
                  key={input}
                  className="rounded border border-white/10 px-1.5 py-0.5 font-mono text-[9.5px] text-slate-500"
                >
                  {input.replace(/_/g, " ")}
                </span>
              ))}
            </div>
          )}

          {model.source_documents.length > 0 && (
            <p className="mt-2 font-mono text-[9.5px] text-slate-600">
              {fa ? "منابع:" : "sources:"} {model.source_documents.join(", ")}
            </p>
          )}
        </div>
      )}
    </GlassCard>
  );
}

/* ----------------------------------------------------------------- page */

export default function ModelsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<Payload | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api
      .prognosisModels()
      .then((r) => setData(r as unknown as Payload))
      .catch(() => setError(fa ? "بارگذاری مدل‌ها ناموفق بود." : "Could not load the models."));
  }, [fa]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="mx-auto max-w-[1000px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "مدل‌های پیش‌آگهی" : "Prognostic models"}
        title={fa ? "ثبت مدل‌های خطر" : "Risk model registry"}
        description={
          fa
            ? "هر مدل با جمعیت، ورودی‌ها، تمایز، کالیبراسیون و وضعیت اعتبارسنجی. c-statistic هرگز بدون کوهورت منبع نمایش داده نمی‌شود."
            : "Every model with its population, inputs, discrimination, calibration and validation status. A c-statistic is never shown without the cohort it came from."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "مدل‌ها" : "Models" },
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
          <GlassCard className="mb-4 !p-3.5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <p className="max-w-2xl text-[11.5px] leading-relaxed text-slate-400">
                {fa ? data.summary.note_fa : data.summary.note_en}
              </p>
              <div className="flex gap-4 text-center">
                <div>
                  <div className="font-display text-[22px] font-semibold leading-none text-white">
                    {data.summary.implemented_in_platform}
                  </div>
                  <div className="mt-0.5 text-[9.5px] uppercase tracking-wider text-slate-600">
                    {fa ? "پیاده‌سازی‌شده" : "implemented"}
                  </div>
                </div>
                <div>
                  <div className="font-display text-[22px] font-semibold leading-none text-slate-500">
                    {data.summary.documented_only}
                  </div>
                  <div className="mt-0.5 text-[9.5px] uppercase tracking-wider text-slate-600">
                    {fa ? "فقط مستند" : "documented"}
                  </div>
                </div>
              </div>
            </div>

            {data.summary.platform_unvalidated_implementations.length > 0 && (
              <p className="mt-2 rounded border border-amber-400/25 bg-amber-400/[0.05] px-2.5 py-1.5 text-[10.5px] leading-relaxed text-amber-200/80">
                {fa
                  ? `پیاده‌سازی این پلتفرم برای ${data.summary.platform_unvalidated_implementations.join(
                      " و ",
                    )} اعتبارسنجی نشده است، هرچند مدل منتشرشده معتبر است.`
                  : `This platform's implementation is unvalidated for ${data.summary.platform_unvalidated_implementations.join(
                      " and ",
                    )}, even though the published models are validated.`}
              </p>
            )}
          </GlassCard>

          {/* validation-level legend */}
          <div className="mb-4 flex flex-wrap gap-1.5">
            {Object.entries(data.validation_levels).map(([key, level]) => (
              <span
                key={key}
                title={fa ? level.meaning.fa : level.meaning.en}
                className={`rounded-full border px-2 py-0.5 text-[10px] ${
                  VALIDATION_STYLE[key] ?? VALIDATION_STYLE.none
                }`}
              >
                {fa ? level.fa : level.en}
              </span>
            ))}
          </div>

          <div className="space-y-2">
            {data.models.map((model) => (
              <ModelCard key={model.id} model={model} />
            ))}
          </div>

          <div className="mt-4 flex flex-wrap gap-3 text-[11.5px]">
            <Link href="/calculators" className="text-brand-cyan transition hover:underline">
              {fa ? "ماشین‌حساب‌ها" : "Calculators"} →
            </Link>
            <Link href="/validation" className="text-brand-cyan transition hover:underline">
              {fa ? "مرکز اعتبارسنجی" : "Validation centre"} →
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
