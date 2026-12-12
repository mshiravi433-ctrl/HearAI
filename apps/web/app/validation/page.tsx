"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type Check = {
  id: string;
  label: { en: string; fa: string };
  passed: boolean;
  detail_en: string;
  detail_fa: string;
  numerator: number | null;
  denominator: number | null;
  severity: "information" | "warning" | "blocker";
  ratio: number | null;
};

type Absence = {
  id: string;
  claim: { en: string; fa: string };
  status: string;
  status_label: { en: string; fa: string };
  why_en: string;
  why_fa: string;
};

type Report = {
  summary: {
    checks_total: number;
    checks_passed: number;
    checks_failed: number;
    blockers_open: string[];
    headline_en: string;
    headline_fa: string;
  };
  checks: Check[];
  not_established: Absence[];
  interpretation: { en: string; fa: string };
  review_status: string | null;
};

const SEVERITY_STYLE = {
  blocker: { text: "text-rose-300", chip: "border-rose-400/30 bg-rose-400/[0.07]" },
  warning: { text: "text-amber-300", chip: "border-amber-400/30 bg-amber-400/[0.07]" },
  information: { text: "text-slate-400", chip: "border-slate-400/20 bg-slate-400/[0.05]" },
};

/* ----------------------------------------------------------------- page */

export default function ValidationPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    setError(null);
    api
      .validationReport()
      .then((r) => setReport(r as unknown as Report))
      .catch(() =>
        setError(fa ? "بارگذاری گزارش اعتبارسنجی ناموفق بود." : "Could not load the validation report."),
      );
  }, [fa]);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "اعتبارسنجی" : "Validation"}
        title={fa ? "مرکز اعتبارسنجی" : "Validation centre"}
        description={
          fa
            ? "آنچه اندازه‌گیری می‌شود، و آنچه نمی‌تواند ادعا شود. این دو با هم منتشر می‌شوند."
            : "What is measured, and what cannot be claimed. The two are published together."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "اعتبارسنجی" : "Validation" },
        ]}
      />

      {error && <ErrorBox message={error} onRetry={load} />}
      {!report && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بررسی…" : "Checking…"} />
        </div>
      )}

      {report && (
        <>
          {/* ------------------------------------------------- headline */}
          <GlassCard className="mb-4 !p-4">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <p className="max-w-2xl text-[12px] leading-relaxed text-slate-300">
                {fa ? report.summary.headline_fa : report.summary.headline_en}
              </p>
              <div className="flex items-baseline gap-1.5">
                <span className="font-display text-[30px] font-semibold leading-none text-emerald-300">
                  {report.summary.checks_passed}
                </span>
                <span className="text-[13px] text-slate-500">/ {report.summary.checks_total}</span>
              </div>
            </div>
            {report.summary.blockers_open.length > 0 && (
              <p className="mt-2 rounded border border-rose-400/30 bg-rose-400/[0.07] px-2.5 py-1.5 text-[11px] text-rose-300">
                {fa ? "بازدارنده‌های باز:" : "Open blockers:"}{" "}
                {report.summary.blockers_open.join(", ")}
              </p>
            )}
          </GlassCard>

          {/* --------------------------------------------- the absences */}
          <div className="mb-5">
            <div className="mb-2 flex items-center gap-2">
              <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-rose-300/90">
                {fa ? "آنچه ادعا نمی‌شود" : "What is not claimed"}
              </h2>
              <span className="h-px flex-1 bg-rose-400/20" />
            </div>
            <p className="mb-3 max-w-3xl text-[11.5px] leading-relaxed text-slate-400">
              {fa ? report.interpretation.fa : report.interpretation.en}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              {report.not_established.map((absence) => (
                <div
                  key={absence.id}
                  className="rounded-xl border border-rose-400/20 bg-rose-500/[0.04] p-3"
                >
                  <div className="mb-1.5 flex items-start justify-between gap-2">
                    <h3 className="text-[12px] font-semibold leading-snug text-slate-200">
                      {fa ? absence.claim.fa : absence.claim.en}
                    </h3>
                    <span className="shrink-0 rounded border border-rose-400/40 bg-rose-400/10 px-1.5 py-0.5 font-mono text-[9px] uppercase tracking-wider text-rose-300">
                      {fa ? absence.status_label.fa : absence.status_label.en}
                    </span>
                  </div>
                  <p className="text-[10.5px] leading-relaxed text-slate-400">
                    {fa ? absence.why_fa : absence.why_en}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* ---------------------------------------------- the checks */}
          <div className="mb-2 flex items-center gap-2">
            <h2 className="text-[11px] font-semibold uppercase tracking-[0.14em] text-emerald-300/90">
              {fa ? "آنچه بررسی می‌شود" : "What is checked"}
            </h2>
            <span className="h-px flex-1 bg-emerald-400/20" />
          </div>
          <p className="mb-3 max-w-3xl text-[11px] leading-relaxed text-slate-500">
            {fa
              ? "این بررسی‌ها خودِ ساخته را می‌سنجند: کامل بودن، برچسب‌گذاری و یکپارچگی. درباره درستی بالینی چیزی نمی‌گویند."
              : "These checks measure the artefact: completeness, labelling and integrity. They say nothing about clinical correctness."}
          </p>

          <div className="space-y-1.5">
            {report.checks.map((check) => {
              const style = SEVERITY_STYLE[check.severity];
              return (
                <div
                  key={check.id}
                  className="flex items-start gap-3 rounded-xl border px-3 py-2.5"
                  style={{ borderColor: "var(--glass-border)" }}
                >
                  <span
                    className={`mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full text-[10px] font-semibold ${
                      check.passed
                        ? "bg-emerald-400/15 text-emerald-300"
                        : check.severity === "blocker"
                          ? "bg-rose-400/15 text-rose-300"
                          : "bg-amber-400/15 text-amber-300"
                    }`}
                  >
                    {check.passed ? "✓" : "!"}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-[12px] font-medium text-slate-200">
                        {fa ? check.label.fa : check.label.en}
                      </span>
                      {check.numerator !== null && check.denominator !== null && (
                        <span className="font-mono text-[10px] text-slate-500">
                          {check.numerator}/{check.denominator}
                        </span>
                      )}
                      <span className={`rounded px-1 py-px font-mono text-[9px] uppercase ${style.text} ${style.chip}`}>
                        {check.severity}
                      </span>
                    </div>
                    <p className="mt-0.5 text-[10.5px] leading-relaxed text-slate-500">
                      {fa ? check.detail_fa : check.detail_en}
                    </p>
                  </div>
                </div>
              );
            })}
          </div>

          {report.review_status && (
            <p className="mt-3 font-mono text-[10px] text-slate-600">
              {fa ? "وضعیت بازبینی:" : "Review status:"} {report.review_status}
            </p>
          )}

          <div className="mt-4 flex flex-wrap gap-3 text-[11.5px]">
            <Link href="/evidence" className="text-brand-cyan transition hover:underline">
              {fa ? "ثبت شواهد" : "Evidence registry"} →
            </Link>
            <Link href="/status" className="text-brand-cyan transition hover:underline">
              {fa ? "وضعیت سامانه" : "System status"} →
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
