"use client";

/**
 * Pharmacology analytics.
 *
 * Every number on this page is a count over `data/seed/drugs.json` and
 * `interactions.json` — the reviewed knowledge base. Nothing is estimated,
 * sampled or modelled. The page exists because a clinician picking a drug needs
 * to see the shape of the library (how many high-alert agents, which classes are
 * covered, where the interaction burden sits) before drilling in.
 */

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Disclaimer } from "@/components/ui";
import {
  BarChart,
  DonutChart,
  RiskGauge,
} from "@/components/charts";
import {
  EmptyState,
  GlassCard,
  LoadingSkeleton,
  MedicalMetricCard,
} from "@/components/design";
import { IconArrow, IconPill, IconShield, IconSwap } from "@/components/Icons";
import type { KnowledgeStats } from "@/lib/types";

const SEVERITY_TONE: Record<string, "critical" | "warn" | "info" | "good"> = {
  contraindicated: "critical",
  major: "warn",
  moderate: "info",
  minor: "good",
};

const PREGNANCY_TONE: Record<string, "critical" | "warn" | "info" | "good"> = {
  X: "critical",
  D: "warn",
  C: "info",
  B: "good",
};

const CATEGORY_FA: Record<string, string> = {
  "heart-failure": "نارسایی قلبی",
  "acute-coronary-syndrome": "سندرم کرونری حاد",
  "coronary-artery-disease": "بیماری شریان کرونر",
  arrhythmia: "آریتمی",
  bradyarrhythmia: "برادی‌آریتمی",
  cardiomyopathy: "کاردیومیوپاتی",
  "valvular-heart-disease": "بیماری دریچه‌ای",
  infection: "عفونت",
  "pericardial-disease": "بیماری پریکارد",
  "vascular-disease": "بیماری عروقی",
  channelopathy: "کانالوپاتی",
};

export default function PharmacologyPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [stats, setStats] = useState<KnowledgeStats | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api
      .stats()
      .then(setStats)
      .catch(() => setError(true));
  }, []);

  const sevTotal = stats?.interaction_severity.reduce((s, d) => s + d.count, 0) ?? 0;
  const contraindicated = stats?.interaction_severity.find((d) => d.label === "contraindicated")?.count ?? 0;
  const highAlertPct = stats ? Math.round((stats.high_alert_drugs / stats.totals.drugs) * 100) : 0;

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "فارماکولوژی" : "Pharmacology" },
        ]}
        eyebrow={fa ? "فارماکولوژی" : "Pharmacology"}
        title={fa ? "نمای کلی بانک دارو" : "Drug library analytics"}
        description={
          fa
            ? "شکل بانک دارو در یک نگاه: پوشش کلاس‌ها، بار تداخل‌ها و توزیع ریسک بارداری. همه اعداد شمارش مستقیم پایگاه دانش مدون‌اند."
            : "The shape of the drug library at a glance: class coverage, interaction burden and pregnancy-risk distribution. Every figure is a direct count over the curated knowledge base."
        }
      />

      {error && (
        <EmptyState
          title={fa ? "داده در دسترس نیست" : "Data unavailable"}
          description={fa ? "آمار پایگاه دانش خوانده نشد." : "Could not read knowledge-base statistics."}
        />
      )}

      {!stats && !error && <LoadingSkeleton rows={4} />}

      {stats && (
        <>
          <section className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <MedicalMetricCard
              label={fa ? "دارو" : "Drugs"}
              value={stats.totals.drugs}
              icon={<IconPill className="h-4 w-4" />}
              hint={
                fa
                  ? `${stats.drug_classes_all} کلاس، ${stats.herbal} گیاهی`
                  : `${stats.drug_classes_all} classes, ${stats.herbal} herbal`
              }
            />
            <MedicalMetricCard
              label={fa ? "داروی پرخطر" : "High-alert drugs"}
              value={stats.high_alert_drugs}
              tone="warn"
              icon={<IconShield className="h-4 w-4" />}
              hint={fa ? `${highAlertPct}٪ از بانک` : `${highAlertPct}% of the library`}
            />
            <MedicalMetricCard
              label={fa ? "تداخل" : "Interactions"}
              value={sevTotal}
              icon={<IconSwap className="h-4 w-4" />}
              hint={fa ? `${contraindicated} منع مصرف` : `${contraindicated} contraindicated`}
            />
            <MedicalMetricCard
              label={fa ? "OTC" : "Over the counter"}
              value={stats.otc_drugs}
              tone="good"
              hint={fa ? "بدون نسخه در بیشتر بازارها" : "no prescription in most markets"}
            />
          </section>

          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            {/* --- interaction severity --- */}
            <GlassCard className="p-5 lg:col-span-1">
              <h2 className="mb-1 text-[13px] font-semibold">
                {fa ? "شدت تداخل‌ها" : "Interaction severity"}
              </h2>
              <p className="mb-3 text-[11px] text-slate-500">
                {fa ? `${sevTotal} جفت مدون` : `${sevTotal} curated pairs`}
              </p>
              <DonutChart
                label={fa ? "شدت تداخل‌ها" : "Interaction severity"}
                centerLabel={fa ? "جفت" : "pairs"}
                data={stats.interaction_severity.map((d) => ({
                  label: fa ? ({ contraindicated: "منع مصرف", major: "شدید", moderate: "متوسط", minor: "خفیف" } as Record<string, string>)[d.label] ?? d.label : d.label,
                  count: d.count,
                  tone: SEVERITY_TONE[d.label] ?? "info",
                }))}
              />
              <Link href="/interactions" className="link mt-3 inline-flex items-center gap-1 text-[11.5px]">
                {fa ? "بررسی تداخل" : "Check interactions"}
                <IconArrow className="h-3 w-3 flip-rtl" />
              </Link>
            </GlassCard>

            {/* --- pregnancy risk --- */}
            <GlassCard className="p-5">
              <h2 className="mb-1 text-[13px] font-semibold">
                {fa ? "دسته‌بندی بارداری" : "Pregnancy category"}
              </h2>
              <p className="mb-3 text-[11px] text-slate-500">
                {fa ? "FDA — همه ۸۱ دارو مقدار دارند" : "FDA — all 81 drugs assigned"}
              </p>
              <DonutChart
                label={fa ? "دسته‌بندی بارداری" : "Pregnancy category"}
                centerLabel={fa ? "دارو" : "drugs"}
                data={stats.pregnancy_risk
                  .slice()
                  .sort((a, b) => "XDCB".indexOf(a.label) - "XDCB".indexOf(b.label))
                  .map((d) => ({
                    label: d.label === "X" ? "X (contraindicated)" : d.label === "D" ? "D (evidence of risk)" : d.label,
                    count: d.count,
                    tone: PREGNANCY_TONE[d.label] ?? "info",
                  }))}
              />
            </GlassCard>

            {/* --- class coverage --- */}
            <GlassCard className="p-5">
              <h2 className="mb-1 text-[13px] font-semibold">
                {fa ? "پوشش کلاس‌های دارویی" : "Class coverage"}
              </h2>
              <p className="mb-3 text-[11px] text-slate-500">
                {fa
                  ? `۱۲ کلاس پرتعداد از ${stats.drug_classes_all}`
                  : `top 12 of ${stats.drug_classes_all} classes`}
              </p>
              <BarChart
                label={fa ? "کلاس‌های دارویی" : "Drug classes"}
                data={stats.drug_classes.map((d) => ({ label: d.label, count: d.count }))}
                maxBars={12}
                tone="info"
              />
            </GlassCard>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-2">
            {/* --- disease coverage --- */}
            <GlassCard className="p-5">
              <h2 className="mb-1 text-[13px] font-semibold">
                {fa ? "پوشش دسته‌های بیماری" : "Disease category coverage"}
              </h2>
              <p className="mb-3 text-[11px] text-slate-500">
                {fa ? `${stats.totals.diseases} بیماری در ${stats.disease_categories.length} دسته` : `${stats.totals.diseases} conditions across ${stats.disease_categories.length} categories`}
              </p>
              <BarChart
                label={fa ? "دسته‌های بیماری" : "Disease categories"}
                data={stats.disease_categories.map((d) => ({
                  label: fa ? CATEGORY_FA[d.label] ?? d.label : d.label.replaceAll("-", " "),
                  count: d.count,
                }))}
                tone="neutral"
              />
            </GlassCard>

            {/* --- library composition gauges --- */}
            <GlassCard className="p-5">
              <h2 className="mb-3 text-[13px] font-semibold">
                {fa ? "ترکیب بانک" : "Library composition"}
              </h2>
              <div className="grid grid-cols-2 gap-4">
                <RiskGauge
                  label={fa ? "پرخطر" : "High-alert"}
                  value={stats.high_alert_drugs}
                  bands={[
                    { upTo: 20, tone: "good", name: fa ? "کم" : "low" },
                    { upTo: 60, tone: "warn", name: fa ? "متوسط" : "moderate" },
                    { upTo: 81, tone: "critical", name: fa ? "بالا" : "high" },
                  ]}
                />
                <RiskGauge
                  label={fa ? "گیاهی" : "Herbal"}
                  value={stats.herbal}
                  bands={[
                    { upTo: 5, tone: "good", name: fa ? "محدود" : "limited" },
                    { upTo: 15, tone: "info", name: fa ? "پوشش خوب" : "good cover" },
                    { upTo: 81, tone: "good", name: fa ? "گسترده" : "broad" },
                  ]}
                />
              </div>
              <p className="mt-3 text-[10.5px] leading-relaxed text-slate-500">
                {fa
                  ? "دسته پرخطر شامل داروهایی است که خطای دوز در آن‌ها آسیب جدی می‌زند (ضدانعقادها، آمیودارون، دیگوکسین، انسولین…)."
                  : "High-alert covers drugs where a dosing error causes serious harm — anticoagulants, amiodarone, digoxin, insulin and similar."}
              </p>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {stats.disease_categories.slice(0, 4).map((d) => (
                  <Link key={d.label} href={`/diseases?category=${d.label}`} className="chip hover:border-brand-cyan/40">
                    {fa ? CATEGORY_FA[d.label] ?? d.label : d.label.replaceAll("-", " ")}
                  </Link>
                ))}
              </div>
            </GlassCard>
          </div>

          <p className="mt-4 text-[11px] leading-relaxed text-slate-600">{stats.source_note}</p>
        </>
      )}

      <Disclaimer />
    </div>
  );
}
