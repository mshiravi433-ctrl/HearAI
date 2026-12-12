"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

type Statement = {
  id: string;
  kind: "structural" | "procedural" | "not_established";
  en: string;
  fa: string;
};

type Rule = { id: string; en: string; fa: string };

type Report = {
  summary: {
    structural: number;
    procedural: number;
    not_established: number;
    headline_en: string;
    headline_fa: string;
  };
  data_governance: Statement[];
  regulatory: Statement[];
  safety_rules: Rule[];
  kind_definitions: Record<string, { en: string; fa: string }>;
  no_approval_claim: { en: string; fa: string };
};

const KIND_STYLE: Record<string, { border: string; bg: string; text: string; label: { en: string; fa: string } }> = {
  structural: {
    border: "border-emerald-400/25",
    bg: "bg-emerald-400/[0.04]",
    text: "text-emerald-300",
    label: { en: "structural fact", fa: "واقعیت ساختاری" },
  },
  procedural: {
    border: "border-sky-400/25",
    bg: "bg-sky-400/[0.04]",
    text: "text-sky-300",
    label: { en: "operator obligation", fa: "تعهد گرداننده" },
  },
  not_established: {
    border: "border-rose-400/30",
    bg: "bg-rose-500/[0.05]",
    text: "text-rose-300",
    label: { en: "not established", fa: "احراز نشده" },
  },
};

function StatementCard({ statement, fa }: { statement: Statement; fa: boolean }) {
  const style = KIND_STYLE[statement.kind] ?? KIND_STYLE.not_established;
  return (
    <div className={`rounded-xl border px-3 py-2.5 ${style.border} ${style.bg}`}>
      <div className="mb-1 flex flex-wrap items-center gap-2">
        <span className={`rounded px-1.5 py-px font-mono text-[9px] uppercase tracking-wider ${style.text}`}>
          {fa ? style.label.fa : style.label.en}
        </span>
        <span className="font-mono text-[9px] text-slate-600">{statement.id}</span>
      </div>
      <p className="text-[11.5px] leading-relaxed text-slate-300">
        {fa ? statement.fa : statement.en}
      </p>
    </div>
  );
}

export default function GovernancePage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .governanceReport()
      .then((r) => setReport(r as unknown as Report))
      .catch(() => setError(fa ? "بارگذاری گزارش ناموفق بود." : "Could not load the governance report."));
  }, [fa]);

  return (
    <div className="mx-auto max-w-[1050px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "حاکمیت و مقررات" : "Governance & regulatory"}
        title={fa ? "چه چیزی ساختاری است، چه چیزی تعهد، و چه چیزی وجود ندارد" : "What is structural, what is an obligation, and what does not exist"}
        description={
          fa
            ? "هر گزاره نوع خود را اعلام می‌کند. گروه سوم — آنچه این پلتفرم ندارد — را اول بخوانید."
            : "Every statement declares its own kind. Read the third group — what this platform does not hold — first."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "حاکمیت" : "Governance" },
        ]}
      />

      {error && <ErrorBox message={error} onRetry={() => window.location.reload()} />}
      {!report && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {report && (
        <>
          {/* the categorical negative, first */}
          <div className="mb-4 rounded-xl border border-rose-400/30 bg-rose-500/[0.06] px-3.5 py-3">
            <h2 className="mb-1 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-rose-300">
              {fa ? "هیچ ادعای تأیید نظارتی وجود ندارد" : "No regulatory approval is claimed"}
            </h2>
            <p className="text-[11.5px] leading-relaxed text-rose-100/85">
              {fa ? report.no_approval_claim.fa : report.no_approval_claim.en}
            </p>
          </div>

          <GlassCard className="mb-4 !p-3.5">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <p className="max-w-2xl text-[11.5px] leading-relaxed text-slate-400">
                {fa ? report.summary.headline_fa : report.summary.headline_en}
              </p>
              <div className="flex gap-3 text-center">
                {(["structural", "procedural", "not_established"] as const).map((kind) => (
                  <div key={kind}>
                    <div className={`font-display text-[20px] font-semibold leading-none ${KIND_STYLE[kind].text}`}>
                      {report.summary[kind]}
                    </div>
                    <div className="mt-0.5 text-[8.5px] uppercase tracking-wider text-slate-600">
                      {fa ? KIND_STYLE[kind].label.fa : KIND_STYLE[kind].label.en}
                    </div>
                  </div>
                ))}
              </div>
            </div>
            <div className="mt-2.5 grid gap-1.5 sm:grid-cols-3">
              {Object.entries(report.kind_definitions).map(([kind, definition]) => (
                <p key={kind} className="text-[10px] leading-relaxed text-slate-600">
                  <span className={`font-semibold ${KIND_STYLE[kind]?.text ?? ""}`}>
                    {KIND_STYLE[kind] ? (fa ? KIND_STYLE[kind].label.fa : KIND_STYLE[kind].label.en) : kind}:
                  </span>{" "}
                  {fa ? definition.fa : definition.en}
                </p>
              ))}
            </div>
          </GlassCard>

          {/* regulatory first among the groups, since it is the refusal group */}
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-rose-300/90">
            {fa ? "وضعیت مقرراتی" : "Regulatory position"}
          </h2>
          <div className="mb-5 space-y-2">
            {report.regulatory.map((statement) => (
              <StatementCard key={statement.id} statement={statement} fa={fa} />
            ))}
          </div>

          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {fa ? "حاکمیت داده" : "Data governance"}
          </h2>
          <div className="mb-5 space-y-2">
            {report.data_governance.map((statement) => (
              <StatementCard key={statement.id} statement={statement} fa={fa} />
            ))}
          </div>

          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-emerald-300/90">
            {fa ? "قواعد ایمنی" : "Safety rules"}
          </h2>
          <div className="grid gap-2 sm:grid-cols-2">
            {report.safety_rules.map((rule) => (
              <div
                key={rule.id}
                className="rounded-xl border px-3 py-2.5"
                style={{ borderColor: "var(--glass-border)" }}
              >
                <div className="mb-1 font-mono text-[9px] uppercase tracking-wider text-slate-600">
                  {rule.id}
                </div>
                <p className="text-[11px] leading-relaxed text-slate-400">
                  {fa ? rule.fa : rule.en}
                </p>
              </div>
            ))}
          </div>

          <div className="mt-4 flex flex-wrap gap-3 text-[11.5px]">
            <Link href="/validation" className="text-brand-cyan transition hover:underline">
              {fa ? "مرکز اعتبارسنجی" : "Validation centre"} →
            </Link>
            <Link href="/interop" className="text-brand-cyan transition hover:underline">
              {fa ? "هم‌کنش‌پذیری" : "Interoperability"} →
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
