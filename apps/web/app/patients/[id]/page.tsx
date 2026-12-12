"use client";

import { use, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";
import type { Observation, Patient, PrecisionView, Trend } from "@/lib/types";

const POSITION_STYLE: Record<string, { bg: string; text: string; border: string }> = {
  critical_high: { bg: "bg-rose-500/15", text: "text-rose-300", border: "border-rose-400/40" },
  critical_low: { bg: "bg-rose-500/15", text: "text-rose-300", border: "border-rose-400/40" },
  above: { bg: "bg-amber-400/10", text: "text-amber-300", border: "border-amber-400/30" },
  below: { bg: "bg-sky-400/10", text: "text-sky-300", border: "border-sky-400/30" },
  within: { bg: "bg-emerald-400/10", text: "text-emerald-300", border: "border-emerald-400/25" },
  not_recorded: { bg: "bg-slate-500/10", text: "text-slate-400", border: "border-slate-400/25" },
  no_reference: { bg: "bg-violet-400/10", text: "text-violet-300", border: "border-violet-400/25" },
};

const TREND_ICON: Record<string, string> = {
  rising: "↑",
  falling: "↓",
  stable: "→",
  insufficient: "·",
};

const TREND_COLOR: Record<string, string> = {
  rising: "text-amber-300",
  falling: "text-sky-300",
  stable: "text-slate-400",
  insufficient: "text-slate-600",
};

/* ------------------------------------------------------------ components */

function ObservationRow({ obs }: { obs: Observation }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const style = POSITION_STYLE[obs.interpretation.position] ?? POSITION_STYLE.not_recorded;
  const hasValue = obs.value !== null && obs.value !== "";

  return (
    <div className={`flex items-start gap-2.5 rounded-lg border px-2.5 py-2 ${style.border} ${style.bg}`}>
      <div className="min-w-0 flex-1">
        <div className="flex flex-wrap items-baseline gap-x-2">
          <span className="text-[12px] font-medium text-slate-200">
            {obs.label.replace(/_/g, " ")}
          </span>
          {hasValue ? (
            <span className="font-mono text-[12px] text-white">
              {obs.value}
              {obs.unit && <span className="ms-0.5 text-[10px] text-slate-500">{obs.unit}</span>}
            </span>
          ) : (
            <span className="rounded bg-slate-600/30 px-1.5 py-0.5 font-mono text-[9.5px] text-slate-400">
              {fa ? "ثبت‌نشده" : "not recorded"}
            </span>
          )}
          {obs.reference_low !== null && obs.reference_high !== null && (
            <span className="font-mono text-[10px] text-slate-600">
              [{obs.reference_low}–{obs.reference_high}]
              {obs.reference_source === "illustrative-default" && " *"}
            </span>
          )}
        </div>
        <p className={`mt-0.5 text-[10.5px] leading-relaxed ${style.text}`}>
          {fa ? obs.interpretation.fa : obs.interpretation.en}
        </p>
        {obs.note && <p className="mt-0.5 text-[10px] text-slate-600">{obs.note}</p>}
      </div>
      <div className="shrink-0 text-end">
        <span className="block font-mono text-[9.5px] text-slate-600">{obs.kind}</span>
        <span className="block font-mono text-[9px] text-slate-700">{obs.source}</span>
      </div>
    </div>
  );
}

function TrendCard({ label, trend }: { label: string; trend: Trend }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const color = TREND_COLOR[trend.direction] ?? TREND_COLOR.insufficient;

  return (
    <div className="rounded-lg border px-2.5 py-2" style={{ borderColor: "var(--glass-border)" }}>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11.5px] text-slate-300">{label.replace(/_/g, " ")}</span>
        <span className={`inline-flex items-center gap-1 font-mono text-[10.5px] ${color}`}>
          {TREND_ICON[trend.direction]} {fa ? trend.label.fa : trend.label.en}
        </span>
      </div>

      {trend.n > 0 && trend.first && trend.last ? (
        <div className="mt-1 flex items-center gap-1.5 font-mono text-[10.5px] text-slate-500">
          <span className="text-slate-400">{trend.first.value}</span>
          <span className="text-slate-700">→</span>
          <span className="text-slate-200">{trend.last.value}</span>
          {trend.unit && <span className="text-slate-600">{trend.unit}</span>}
          {trend.percent_change !== undefined && (
            <span className={color}>
              ({trend.percent_change > 0 ? "+" : ""}
              {trend.percent_change}%)
            </span>
          )}
          <span className="ms-auto text-[9.5px] text-slate-700">n={trend.n}</span>
        </div>
      ) : (
        <p className="mt-1 text-[10px] leading-relaxed text-slate-500">
          {fa ? trend.reason_fa ?? "" : trend.reason_en ?? ""}
        </p>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ page */

export default function PatientLongitudinalPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = use(params);
  const { lang } = useLang();
  const fa = lang === "fa";

  const [patient, setPatient] = useState<Patient | null>(null);
  const [view, setView] = useState<PrecisionView | null>(null);
  const [expected, setExpected] = useState("nt_probnp, creatinine, potassium, egfr");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const expectedList = expected.split(",").map((s) => s.trim()).filter(Boolean);

  const load = useCallback(() => {
    setBusy(true);
    setError(null);
    Promise.all([api.patient(id), api.precisionView(id, expectedList)])
      .then(([p, v]) => {
        setPatient(p);
        setView(v);
      })
      .catch(() => setError(fa ? "بارگذاری پرونده ناموفق بود." : "Could not load the record."))
      .finally(() => setBusy(false));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, fa]);

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [id, fa]);

  const rule = view?.rule;

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "پرونده طولی" : "Longitudinal record"}
        title={patient ? patient.name : fa ? "در حال بارگذاری…" : "Loading…"}
        description={
          patient
            ? `${patient.age} · ${patient.sex}${patient.conditions.length ? ` · ${patient.conditions.join(", ")}` : ""}`
            : undefined
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "بیماران" : "Patients", href: "/patients" },
          { label: fa ? "طول از زمان" : "Longitudinal" },
        ]}
      />

      {error && <ErrorBox message={error} onRetry={load} />}
      {busy && !view && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {view && (
        <>
          {/* --------------------------------------------------- the rule */}
          <div className="mb-4 rounded-xl border border-brand-cyan/25 bg-brand-cyan/[0.05] px-3.5 py-2.5">
            <p className="text-[11.5px] leading-relaxed text-brand-cyan/85">
              {fa ? rule?.fa : rule?.en}
            </p>
          </div>

          {/* ----------------------------------------------- critical values */}
          {view.critical_values.length > 0 && (
            <GlassCard className="mb-4 !border-rose-400/30 !p-3.5">
              <h2 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-rose-300">
                {fa ? "مقادیر بحرانی ثبت‌شده" : "Recorded critical values"}
              </h2>
              <div className="space-y-1.5">
                {view.critical_values.map((obs) => (
                  <ObservationRow key={obs.id} obs={obs} />
                ))}
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-rose-200/60">
                {fa
                  ? "این سیستم اقدام بالینی انجام نمی‌دهد و هشدار بالینی ارسال نمی‌کند. این‌ها فقط برای بازبینی انسانی نمایش داده می‌شوند."
                  : "This system takes no clinical action and sends no alert. These are shown for human review only."}
              </p>
            </GlassCard>
          )}

          {/* ------------------------------------------------------ coverage */}
          {view.coverage && (
            <GlassCard className="mb-4 !p-3.5">
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                  {fa ? "پوشش اندازه‌گیری‌ها" : "Measurement coverage"}
                </h2>
                <span className="font-mono text-[11px] text-slate-400">
                  {view.coverage.recorded}/{view.coverage.expected}
                </span>
              </div>
              <div className="mb-2 flex h-1.5 overflow-hidden rounded-full bg-white/[0.06]">
                <div
                  className="bg-emerald-400/80"
                  style={{
                    width: `${(view.coverage.recorded / Math.max(1, view.coverage.expected)) * 100}%`,
                  }}
                />
              </div>
              <p className="text-[11.5px] leading-relaxed text-slate-400">
                {fa ? view.coverage.statement_fa : view.coverage.statement_en}
              </p>
              {view.coverage.absent_labels.length > 0 && (
                <div className="mt-2 flex flex-wrap gap-1.5">
                  {view.coverage.absent_labels.map((label) => (
                    <span
                      key={label}
                      className="rounded border border-dashed border-slate-500/40 px-1.5 py-0.5 font-mono text-[10px] text-slate-500"
                    >
                      {label.replace(/_/g, " ")} {fa ? "ثبت‌نشده" : "not recorded"}
                    </span>
                  ))}
                </div>
              )}
            </GlassCard>
          )}

          <div className="grid gap-4 lg:grid-cols-[1.35fr_1fr]">
            {/* ------------------------------------------------- timeline */}
            <div>
              <h2 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                {fa ? "خط زمانی" : "Timeline"}
              </h2>
              {view.timeline.length === 0 ? (
                <GlassCard className="!p-4">
                  <p className="text-[11.5px] leading-relaxed text-slate-500">
                    {fa
                      ? "هیچ مشاهده‌ای ثبت نشده است. این یعنی «هیچ چیز اندازه‌گیری نشده»، نه «همه چیز طبیعی است»."
                      : "No observations recorded. This means nothing has been measured — not that everything is normal."}
                  </p>
                </GlassCard>
              ) : (
                <div className="space-y-3">
                  {view.timeline.map((day) => (
                    <div key={day.date}>
                      <div className="mb-1.5 flex items-center gap-2">
                        <span className="font-mono text-[10.5px] text-slate-400">{day.date}</span>
                        <span className="h-px flex-1 bg-white/[0.06]" />
                        <span className="font-mono text-[9.5px] text-slate-600">
                          {day.count} {fa ? "مورد" : "items"}
                        </span>
                      </div>
                      <div className="space-y-1.5">
                        {day.observations.map((obs) => (
                          <ObservationRow key={obs.id} obs={obs} />
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* --------------------------------------------------- trends */}
            <div>
              <h2 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-500">
                {fa ? "روندها" : "Trends"}
              </h2>
              <div className="space-y-1.5">
                {Object.entries(view.trends).map(([label, trend]) => (
                  <TrendCard key={label} label={label} trend={trend} />
                ))}
              </div>

              <div className="mt-3">
                <label className="block">
                  <span className="mb-1 block text-[10px] uppercase tracking-wider text-slate-600">
                    {fa ? "اندازه‌گیری‌های مورد انتظار" : "Expected measurements"}
                  </span>
                  <input
                    value={expected}
                    onChange={(e) => setExpected(e.target.value)}
                    className="w-full rounded-lg border bg-black/25 px-2 py-1.5 text-[11px] text-slate-300 outline-none focus:border-brand-cyan/50"
                    style={{ borderColor: "var(--glass-border)" }}
                  />
                </label>
                <button
                  onClick={load}
                  className="mt-1.5 w-full rounded-lg border border-brand-cyan/30 bg-brand-cyan/[0.07] px-2 py-1.5 text-[11px] text-brand-cyan transition hover:bg-brand-cyan/15"
                >
                  {fa ? "به‌روزرسانی نمای پوشش" : "Refresh coverage view"}
                </button>
              </div>

              <p className="mt-2 text-[10px] leading-relaxed text-slate-600">
                {fa ? view.limits.fa : view.limits.en}
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-3 text-[11.5px]">
            <Link href="/patients" className="text-brand-cyan transition hover:underline">
              ← {fa ? "همه بیماران" : "All patients"}
            </Link>
            <Link href="/reasoning" className="text-brand-cyan transition hover:underline">
              {fa ? "اجرای استدلال برای این بیمار" : "Run reasoning"} →
            </Link>
            <Link href="/labs" className="text-brand-cyan transition hover:underline">
              {fa ? "خوانش آزمایشگاه" : "Lab reader"} →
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
