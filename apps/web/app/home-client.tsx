"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import {
  ClinicalAlert,
  EmptyState,
  GlassCard,
  MedicalMetricCard,
  RiskIndicator,
} from "@/components/design";
import { BarChart, DonutChart } from "@/components/charts";
import { CALCULATORS } from "@/lib/calculators";
import { ATLAS_OUT_OF_SCOPE, ATLAS_STRUCTURE_IDS, DISEASE_ATLAS } from "@/lib/atlas";
import type { KnowledgeStats } from "@/lib/types";
import {
  IconActivity,
  IconArrow,
  IconBook,
  IconBrain,
  IconCalc,
  IconCube,
  IconFlask,
  IconHeart,
  IconPill,
  IconPulse,
  IconShield,
  IconSwap,
  IconTrend,
} from "@/components/Icons";

export type Stats = {
  diseases: number;
  drugs: number;
  interactions: number;
  calculators: number;
  procedures?: number;
  monographs?: number;
  herbal_drugs?: number;
};

/** Shape of `GET /api/v1/stats` as the dashboard charts consume it. */
export type Aggregates = KnowledgeStats;

/**
 * `/api/v1/stats` returns distributions as `{label, count}[]` (labels are raw
 * data values such as "major" or "X"). Charts need display names, so map them
 * through a bilingual dictionary and drop any label the API did not send.
 */
function dist(
  rows: { label: string; count: number }[],
  names: Record<string, string>,
  order: string[],
  tones: Record<string, "critical" | "warn" | "good" | "info" | "neutral">,
) {
  const byLabel = new Map(rows.map((r) => [r.label, r.count]));
  return order
    .filter((k) => byLabel.has(k))
    .map((k) => ({ label: names[k] ?? k, count: byLabel.get(k) ?? 0, tone: tones[k] }));
}

/** Dashboard sections the user can hide. Order matches the page. */
const WIDGETS = [
  { key: "hero", en: "Command hero", fa: "نمای فرمان" },
  { key: "metrics", en: "Metric cards", fa: "کارت‌های شاخص" },
  { key: "analytics", en: "Knowledge-base charts", fa: "نمودارهای پایگاه دانش" },
  { key: "modules", en: "Module grid", fa: "شبکهٔ ماژول‌ها" },
] as const;

type WidgetKey = (typeof WIDGETS)[number]["key"];

/** Nothing is hidden by default. */
const ALL_VISIBLE: Record<WidgetKey, boolean> = {
  hero: false,
  metrics: false,
  analytics: false,
  modules: false,
};

type AiStatus = {
  enabled: boolean;
  corpus: { passages: number; kinds: string[] };
  capabilities: Record<string, boolean>;
};

const MODULES = [
  { href: "/brain", Icon: IconBrain, en: "Medical Brain", fa: "مغز پزشکی", dEn: "Cited answers from the curated corpus", dFa: "پاسخ مستند از پایگاه دانش", accent: "cyan" },
  { href: "/diseases", Icon: IconHeart, en: "Disease Atlas", fa: "اطلس بیماری‌ها", dEn: `Every condition; ${Object.keys(DISEASE_ATLAS).length} have a 3D view`,
    dFa: `${Object.keys(DISEASE_ATLAS).length} مورد روی قلب سه‌بعدی`, accent: "coral" },
  { href: "/drugs", Icon: IconPill, en: "Drug Library", fa: "بانک دارو", dEn: "81 drugs incl. 10 herbal, pregnancy risk", dFa: "۸۱ دارو شامل ۱۰ گیاهی، ریسک بارداری", accent: "teal" },
  { href: "/interactions", Icon: IconSwap, en: "Interactions", fa: "تداخل دارویی", dEn: "111 curated pairs, 4 severities", dFa: "۱۱۱ جفت مدون، ۴ سطح شدت", accent: "amber" },
  { href: "/ecg", Icon: IconActivity, en: "ECG Reader", fa: "خوانش نوار قلب", dEn: "Rule engine + image quality gate", dFa: "موتور قواعد + بررسی کیفیت تصویر", accent: "violet" },
  { href: "/labs", Icon: IconFlask, en: "Lab Reader", fa: "خوانش آزمایش", dEn: "29 analytes, units, patterns", dFa: "۲۹ آنالیت، واحد، الگو", accent: "cyan" },
  { href: "/analyser", Icon: IconPulse, en: "Unified Analyser", fa: "تحلیل‌گر یکپارچه", dEn: "Symptoms, vitals, labs, ECG together", dFa: "علائم، حیاتی، آزمایش، ECG با هم", accent: "teal" },
  { href: "/prescription", Icon: IconShield, en: "Prescription", fa: "نسخه دقیق", dEn: "Renal, pregnancy and allergy checked", dFa: "بررسی کلیه، بارداری و حساسیت", accent: "amber" },
  { href: "/anatomy", Icon: IconCube, en: "3D Heart", fa: "قلب سه‌بعدی", dEn: `${ATLAS_STRUCTURE_IDS.length} structures, 8 pathology overlays`,
    dFa: `${ATLAS_STRUCTURE_IDS.length} ساختار، ۸ پوشش بیماری`, accent: "violet" },
  { href: "/procedures", Icon: IconCube, en: "Procedures", fa: "عمل‌ها", dEn: "16 interventions with ICD-9/CPT", dFa: "۱۶ اقدام با کد ICD-9/CPT", accent: "cyan" },
  {
    href: "/calculators",
    Icon: IconCalc,
    en: "Calculators",
    fa: "محاسبه‌گرها",
    // Derived, not typed. This said "11" for as long as the catalogue said 24 —
    // three numbers that disagreed with each other.
    dEn: `${CALCULATORS.length} deterministic scores, general medicine included`,
    dFa: `${CALCULATORS.length} امتیاز قطعی، شامل پزشکی عمومی`,
    accent: "teal",
  },
  { href: "/monographs", Icon: IconBook, en: "Monographs", fa: "جزوه‌ها", dEn: "11 study guides with exam Q&A", dFa: "۱۱ جزوه با پرسش آزمون", accent: "amber" },
];

const ACCENT: Record<string, string> = {
  cyan: "rgba(34,211,238,.16)",
  teal: "rgba(45,212,191,.16)",
  violet: "rgba(167,139,250,.16)",
  coral: "rgba(242,89,75,.14)",
  amber: "rgba(245,165,36,.14)",
};

const ACCENT_FG: Record<string, string> = {
  cyan: "#22d3ee",
  teal: "#2dd4bf",
  violet: "#a78bfa",
  coral: "#f2594b",
  amber: "#f5a524",
};

export function HomeClient({
  initialStats,
  initialAggregates = null,
}: {
  initialStats: Stats | null;
  initialAggregates?: Aggregates | null;
}) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [stats, setStats] = useState<Stats | null>(initialStats);
  const [aggregates, setAggregates] = useState<Aggregates | null>(initialAggregates);
  const [apiState, setApiState] = useState<"loading" | "up" | "down">(initialStats ? "up" : "loading");
  const [ai, setAi] = useState<AiStatus | null>(null);

  // Widget visibility, persisted with the other cardioai.* preferences.
  const [hidden, setHidden] = useState<Record<WidgetKey, boolean>>(ALL_VISIBLE);
  const [showPanel, setShowPanel] = useState(false);

  useEffect(() => {
    try {
      const raw = window.localStorage.getItem("cardioai.widgets");
      if (!raw) return;
      const parsed = JSON.parse(raw) as Partial<Record<WidgetKey, boolean>>;
      setHidden((prev) => {
        const next = { ...prev };
        for (const k of Object.keys(next) as WidgetKey[]) {
          if (typeof parsed[k] === "boolean") next[k] = parsed[k] as boolean;
        }
        return next;
      });
    } catch {
      /* a corrupt preference must never break the dashboard */
    }
  }, []);

  const toggleWidget = (k: WidgetKey) =>
    setHidden((prev) => {
      const next = { ...prev, [k]: !prev[k] };
      try {
        window.localStorage.setItem("cardioai.widgets", JSON.stringify(next));
      } catch {
        /* private mode: still works for this session */
      }
      return next;
    });

  useEffect(() => {
    api
      .health()
      .then((r) => {
        setStats(r.knowledge_base as unknown as Stats);
        setApiState("up");
      })
      .catch(() => setApiState("down"));
    api.aiStatus().then((s) => setAi(s as AiStatus)).catch(() => setAi(null));
    if (!initialAggregates) {
      api.stats().then(setAggregates).catch(() => setAggregates(null));
    }
  }, [initialAggregates]);

  const kbTotal = useMemo(
    () =>
      stats
        ? stats.diseases + stats.drugs + stats.interactions + (stats.procedures ?? 0) + (stats.monographs ?? 0)
        : 0,
    [stats],
  );

  return (
    <div className="animate-fade-up">
      {/* ------------------------------------------------------------ hero */}

      {!hidden.hero && (
      <section className="relative overflow-hidden rounded-3xl border p-6 sm:p-9"
        style={{
          borderColor: "var(--glass-border)",
          background:
            "radial-gradient(60rem 30rem at 108% -20%, rgba(34,211,238,.16), transparent 58%), radial-gradient(42rem 24rem at -10% 0%, rgba(167,139,250,.14), transparent 55%), var(--glass-fill)",
          backdropFilter: "blur(20px) saturate(150%)",
        }}>
        <div className="pointer-events-none absolute -end-16 -top-20 h-72 w-72 animate-breathe rounded-full blur-3xl"
          style={{ background: "radial-gradient(circle, rgba(34,211,238,.22), transparent 70%)" }} />

        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div className="flex flex-wrap items-center gap-2">
              <span className="chip" style={{ borderColor: "rgba(34,211,238,.32)", color: "#22d3ee" }}>
                <span className="h-1.5 w-1.5 animate-breathe rounded-full bg-brand-cyan" />
                {fa ? "دستیار پزشکی گفتگومحور" : "Chat-first medical assistant"}
              </span>
              {ai && (
                <span className="chip">
                  {ai.enabled
                    ? fa ? "موتور: مدل زبانی" : "Engine: LLM"
                    : fa ? "موتور: بازیابی استنادی" : "Engine: evidence retrieval"}
                </span>
              )}
            </div>

            <h1 className="mt-4 font-display text-[28px] font-semibold leading-[1.2] tracking-tight sm:text-[38px]">
              {fa ? (
                <>
                  تصمیم‌یاری بالینی، <span className="gradient-text">با شواهد قابل بررسی</span>
                </>
              ) : (
                <>
                  Clinical decision support, <span className="gradient-text">with checkable evidence</span>
                </>
              )}
            </h1>

            <p className="mt-3 max-w-xl text-[13.5px] leading-relaxed text-slate-400">
              {fa
                ? "از یک سؤال ساده تا اطلس سه‌بعدی، نوار قلب، آزمایش و نسخه — همه روی یک پایگاه دانش مشترک که در Git بازبینی می‌شود. هر پاسخ منبع دارد و هر بار که چیزی نمی‌دانیم، می‌گوییم."
                : "From a plain question to the 3D atlas, ECG, laboratory and prescription analysis — all on one shared knowledge base reviewed in Git. Every answer cites its source, and when something is not known, we say so."}
            </p>

            <div className="mt-6 flex flex-wrap gap-2.5">
              <Link href="/chat" className="btn-primary">
                <IconBrain className="h-[18px] w-[18px]" />
                {fa ? "شروع گفتگو با دستیار" : "Start with the assistant"}
              </Link>
              <Link href="/analyser" className="btn-ghost">
                <IconPulse className="h-[17px] w-[17px]" />
                {fa ? "تحلیل‌گر یکپارچه" : "Unified analyser"}
              </Link>
              <Link href="/anatomy" className="btn-ghost">
                <IconCube className="h-[17px] w-[17px]" />
                {fa ? "قلب سه‌بعدی" : "3D heart"}
              </Link>
            </div>
          </div>

          {/* live corpus readout — real numbers, or an honest dash */}
          <div className="shrink-0 lg:w-64">
            <GlassCard className="p-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? "پایگاه دانش" : "Knowledge base"}
              </p>
              <p className="mt-1 font-display text-3xl font-semibold tabular-nums gradient-text">
                {apiState === "loading" ? "—" : kbTotal}
              </p>
              <p className="text-[11px] text-slate-500">
                {fa ? "مدخل بازبینی‌شده" : "reviewed entries"}
              </p>
              <div className="mt-3 space-y-2">
                <RiskIndicator
                  value={stats?.diseases ?? 0}
                  max={Math.max(stats?.diseases ?? 0, 1)}
                  label={fa ? "بیماری" : "Diseases"}
                  bands={[{ upTo: 999, label: "", tone: "good" }]}
                />
                <RiskIndicator
                  value={stats?.drugs ?? 0}
                  max={Math.max(stats?.drugs ?? 0, 1)}
                  label={fa ? "دارو" : "Drugs"}
                  bands={[{ upTo: 999, label: "", tone: "good" }]}
                />
                <RiskIndicator
                  value={stats?.interactions ?? 0}
                  max={Math.max(stats?.interactions ?? 0, 1)}
                  label={fa ? "تداخل" : "Interactions"}
                  bands={[{ upTo: 999, label: "", tone: "good" }]}
                />
              </div>
            </GlassCard>
          </div>
        </div>
      </section>
      )}


      {/* -------------------------------------------------- status / alerts */}
      {apiState === "down" && (
        <div className="mt-4">
          <ClinicalAlert level="warning" title={fa ? "API در دسترس نیست" : "API unreachable"}>
            {fa
              ? "داده‌های زنده بارگذاری نشد. اعداد نمایش‌داده‌شده ممکن است قدیمی باشند."
              : "Live data could not be loaded. Numbers shown may be stale."}
          </ClinicalAlert>
        </div>
      )}

      {/* ---- widget customiser: every switch controls a real section ---- */}
      <div className="mt-4 flex justify-end">
        <button
          type="button"
          onClick={() => setShowPanel((v) => !v)}
          aria-expanded={showPanel}
          aria-controls="widget-panel"
          className="chip hover:border-accent/40 hover:text-accent-soft"
        >
          {fa ? "چیدمان داشبورد" : "Dashboard layout"}
        </button>
      </div>

      {showPanel && (
        <section id="widget-panel" className="glass mt-2 p-3" aria-label={fa ? "چیدمان داشبورد" : "Dashboard layout"}>
          <p className="mb-2 text-[11px] text-fg-muted">
            {fa
              ? "هر بخش را می‌توانید پنهان کنید. انتخاب شما در همین مرورگر ذخیره می‌شود."
              : "Hide any section. Your choice is saved in this browser."}
          </p>
          <div className="flex flex-wrap gap-2">
            {WIDGETS.map((w) => {
              const visible = !hidden[w.key];
              return (
                <button
                  key={w.key}
                  type="button"
                  onClick={() => toggleWidget(w.key)}
                  aria-pressed={visible}
                  className={`chip ${visible ? "border-accent/40 bg-accent/10 text-accent-soft" : "opacity-55"}`}
                >
                  <span aria-hidden className="me-1">{visible ? "◉" : "○"}</span>
                  {fa ? w.fa : w.en}
                </button>
              );
            })}
          </div>
          {Object.values(hidden).every(Boolean) && (
            <p role="alert" className="mt-2 text-[11px] text-amberish-400">
              {fa
                ? "همهٔ بخش‌ها پنهان شده‌اند. برای بازگرداندن، یکی را روشن کنید."
                : "Every section is hidden. Turn one on to see the dashboard again."}
            </p>
          )}
        </section>
      )}

      {/* ------------------------------------------------------ metric row */}


      {!hidden.metrics && (
      <section className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MedicalMetricCard
          label={fa ? "بیماری" : "Diseases"}
          value={apiState === "loading" ? "—" : (stats?.diseases ?? 0)}
          tone="default"
          icon={<IconHeart className="h-4 w-4" />}
          hint={
            // The other count is the honest one: the model is a heart, so a
            // condition of the uterus or the hip has no view, and says so on
            // its own page rather than quietly missing a button.
            fa
              ? `${Object.keys(DISEASE_ATLAS).length} با اطلس سه‌بعدی، ${Object.keys(ATLAS_OUT_OF_SCOPE).length} بدون`
              : `${Object.keys(DISEASE_ATLAS).length} with a 3D view, ${Object.keys(ATLAS_OUT_OF_SCOPE).length} without`
          }
        />
        <MedicalMetricCard
          label={fa ? "دارو" : "Drugs"}
          value={apiState === "loading" ? "—" : (stats?.drugs ?? 0)}
          tone="good"
          icon={<IconPill className="h-4 w-4" />}
          hint={
            stats?.herbal_drugs
              ? fa ? `${stats.herbal_drugs} گیاهی` : `${stats.herbal_drugs} herbal`
              : undefined
          }
        />
        <MedicalMetricCard
          label={fa ? "تداخل دارویی" : "Interactions"}
          value={apiState === "loading" ? "—" : (stats?.interactions ?? 0)}
          tone="warn"
          icon={<IconSwap className="h-4 w-4" />}
          hint={fa ? "۴ سطح شدت" : "4 severity levels"}
        />
        <MedicalMetricCard
          label={fa ? "پروسیجر" : "Procedures"}
          value={apiState === "loading" ? "—" : (stats?.procedures ?? 0)}
          tone="default"
          icon={<IconCube className="h-4 w-4" />}
          hint={fa ? "با کد ICD-9/CPT" : "with ICD-9/CPT codes"}
        />
      </section>
      )}


      {/* ------------------------------------------------------ analytics */}



      {/* Real aggregates from /api/v1/stats. Nothing here is extrapolated:
          if the API is down the band renders an honest empty state. */}
      {!hidden.analytics && (
      <section className="mt-7" aria-labelledby="kb-analytics">
        <div className="mb-3 flex items-end justify-between gap-3">
          <div>
            <h2 id="kb-analytics" className="section-title">
              {fa ? "تحلیل پایگاه دانش" : "Knowledge-base analytics"}
            </h2>
            <p className="mt-0.5 text-[12px] text-slate-500">
              {fa
                ? "شمارش واقعی مدخل‌ها — بدون برون‌یابی"
                : "Real entry counts — nothing extrapolated"}
            </p>
          </div>
          <Link href="/pharmacology" className="btn-ghost !py-1.5 !text-xs">
            {fa ? "تحلیل کامل دارویی" : "Full drug analytics"}
            <IconArrow className="h-3.5 w-3.5" />
          </Link>
        </div>

        {!aggregates ? (
          <GlassCard className="p-5">
            <EmptyState
              title={fa ? "داده‌های تحلیلی در دسترس نیست" : "Analytics unavailable"}
              description={
                fa
                  ? "شمارش‌های پایگاه دانش بارگذاری نشد. این بخش پس از اتصال به API پر می‌شود."
                  : "Knowledge-base counts could not be loaded. This band fills in once the API responds."
              }
            />
          </GlassCard>
        ) : (
          <div className="grid gap-3 lg:grid-cols-3">
            <GlassCard className="p-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? "شدت تداخل دارویی" : "Interaction severity"}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                {fa
                  ? `${aggregates.totals.interactions} جفت مدون`
                  : `${aggregates.totals.interactions} curated pairs`}
              </p>
              <div className="mt-2">
                <DonutChart
                  label={fa ? "شدت تداخل دارویی" : "Interaction severity"}
                  centerLabel={fa ? "جفت" : "pairs"}
                  centerValue={aggregates.totals.interactions}
                  data={dist(
                    aggregates.interaction_severity,
                    {
                      contraindicated: fa ? "ممنوع" : "Contraindicated",
                      major: fa ? "شدید" : "Major",
                      moderate: fa ? "متوسط" : "Moderate",
                      minor: fa ? "خفیف" : "Minor",
                    },
                    ["contraindicated", "major", "moderate", "minor"],
                    { contraindicated: "critical", major: "warn", moderate: "info", minor: "good" },
                  )}
                />
              </div>
            </GlassCard>

            <GlassCard className="p-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? "دسته‌های دارویی" : "Drug classes"}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                {fa
                  ? `${aggregates.drug_classes.length} دسته، پرتکرارترین‌ها`
                  : `${aggregates.drug_classes.length} classes, most common first`}
              </p>
              <div className="mt-2">
                <BarChart
                  label={fa ? "تعداد دارو در هر دسته" : "Drugs per class"}
                  unit={fa ? "دارو" : "drugs"}
                  tone="neutral"
                  maxBars={6}
                  data={aggregates.drug_classes.map((c) => ({ label: c.label, count: c.count }))}
                />
              </div>
            </GlassCard>

            <GlassCard className="p-4">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {fa ? "ریسک بارداری" : "Pregnancy risk"}
              </p>
              <p className="mt-0.5 text-[11px] text-slate-500">
                {fa ? "طبقه‌بندی FDA برای داروهای دارای برچسب" : "FDA category where labelled"}
              </p>
              <div className="mt-2">
                <BarChart
                  label={fa ? "تعداد دارو به تفکیک طبقهٔ بارداری" : "Drugs by pregnancy category"}
                  unit={fa ? "دارو" : "drugs"}
                  maxBars={4}
                  data={dist(
                    aggregates.pregnancy_risk,
                    { B: "B", C: "C", D: "D", X: "X" },
                    ["B", "C", "D", "X"],
                    { B: "good", C: "info", D: "warn", X: "critical" },
                  )}
                />
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
                {fa
                  ? "طبقه X منع مصرف در بارداری است؛ تجویز نباید صرفاً به این برچسب تکیه کند."
                  : "Category X means contraindicated in pregnancy; prescribing must not rest on this label alone."}
              </p>
            </GlassCard>
          </div>
        )}
      </section>
      )}


      {/* -------------------------------------------------------- modules */}



      {!hidden.modules && (
      <section className="mt-7">
        <div className="mb-3 flex items-end justify-between">
          <div>
            <h2 className="section-title">{fa ? "ماژول‌ها" : "Modules"}</h2>
            <p className="mt-0.5 text-[12px] text-slate-500">
              {fa ? "هر ماژول یک موتور واقعی است، نه پیش‌نمایش" : "Every module is a real engine, not a preview"}
            </p>
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {MODULES.map(({ href, Icon, en, fa: faName, dEn, dFa, accent }) => (
            <Link key={href} href={href} className="glass card-hover group p-3.5">
              <div className="flex items-start gap-3">
                <span
                  className="grid h-9 w-9 shrink-0 place-items-center rounded-xl ring-1 transition group-hover:scale-105"
                  style={{
                    background: ACCENT[accent],
                    borderColor: "var(--glass-border)",
                    // @ts-expect-error ring colour via style is fine
                    "--tw-ring-color": ACCENT[accent],
                  }}
                >
                  <Icon className="h-[18px] w-[18px]" />
                </span>
                <div className="min-w-0 flex-1">
                  <h3 className="flex items-center gap-1 text-[13px] font-semibold text-slate-100">
                    {fa ? faName : en}
                    <IconArrow className="h-3 w-3 shrink-0 text-slate-600 opacity-0 transition group-hover:translate-x-0.5 group-hover:opacity-100 flip-rtl" />
                  </h3>
                  <p className="mt-0.5 text-[11.5px] leading-relaxed text-slate-500">
                    {fa ? dFa : dEn}
                  </p>
                </div>
              </div>
            </Link>
          ))}
        </div>
      </section>
      )}


      {/* -------------------------------------------------------- safety */}
      <section className="mt-7 grid gap-3 lg:grid-cols-3">
        <GlassCard className="p-5 lg:col-span-2">
          <div className="mb-3 flex items-center gap-2">
            <IconShield className="h-4 w-4 text-mint-400" />
            <h2 className="section-title !text-lg">{fa ? "ایمنی به‌صورت طراحی‌شده" : "Safety by design"}</h2>
          </div>
          <ul className="grid gap-2 sm:grid-cols-2">
            {[
              [
                fa
                  ? "محاسبه‌گرها قطعی‌اند — هیچ مدل زبانی امتیاز بالینی حساب نمی‌کند."
                  : "Calculators are deterministic — no language model computes a clinical score.",
                IconCalc,
              ],
              [
                fa
                  ? "هر پاسخ شواهد، سطح اطمینان و محدودیت‌ها را همراه دارد."
                  : "Every answer carries evidence, confidence and limitations.",
                IconHeart,
              ],
              [
                fa
                  ? "تریاژ فقط می‌تواند به اورژانس ارجاع دهد، هرگز اطمینان کاذب نمی‌دهد."
                  : "Triage can only escalate to emergency — it never gives false reassurance.",
                IconActivity,
              ],
              [
                fa
                  ? "وقتی منبعی نباشد، سیستم «نمی‌دانم» می‌گوید، نه حدس."
                  : "When no source exists, the system says so instead of guessing.",
                IconBrain,
              ],
            ].map(([text, I], i) => {
              const Icon = I as typeof IconCalc;
              return (
                <li key={i} className="flex items-start gap-2.5 rounded-xl border p-3"
                  style={{ borderColor: "var(--glass-border)", background: "var(--glass-fill)" }}>
                  <Icon className="mt-0.5 h-4 w-4 shrink-0 text-mint-400" />
                  <span className="text-[11.5px] leading-relaxed text-slate-400">{text as string}</span>
                </li>
              );
            })}
          </ul>
        </GlassCard>

        <GlassCard className="flex flex-col justify-between p-5">
          <div>
            <div className="mb-3 flex items-center gap-2">
              <IconTrend className="h-4 w-4 text-brand-cyan" />
              <h2 className="section-title !text-lg">{fa ? "وضعیت موتور" : "Engine status"}</h2>
            </div>
            {ai ? (
              <dl className="space-y-2">
                {[
                  [fa ? "پاسخ‌گویی" : "Question answering", ai.capabilities.clinical_question_answering],
                  [fa ? "استناد به منبع" : "Source citation", ai.capabilities.source_citations],
                  [fa ? "تریاژ اورژانس" : "Emergency triage", ai.capabilities.emergency_triage],
                  [fa ? "تفسیر آزمایش" : "Lab interpretation", ai.capabilities.lab_interpretation],
                  [fa ? "تشخیص از تصویر ECG" : "ECG image diagnosis", ai.capabilities.ecg_image_diagnosis],
                ].map(([label, on]) => (
                  <div key={String(label)} className="flex items-center justify-between gap-2">
                    <dt className="text-[11.5px] text-slate-400">{String(label)}</dt>
                    <dd
                      className="text-[10px] font-semibold uppercase tracking-wide"
                      style={{ color: on ? "#12b886" : "#7c8ba3" }}
                    >
                      {on ? (fa ? "بله" : "Yes") : fa ? "خیر" : "No"}
                    </dd>
                  </div>
                ))}
              </dl>
            ) : (
              <EmptyState title={fa ? "در دسترس نیست" : "Unavailable"} description={fa ? "وضعیت موتور خوانده نشد." : "Could not read engine status."} />
            )}
          </div>
          <Link href="/status" className="link mt-4 inline-flex items-center gap-1 text-[11.5px]">
            {fa ? "جزئیات کامل" : "Full details"}
            <IconArrow className="h-3 w-3 flip-rtl" />
          </Link>
        </GlassCard>
      </section>
    </div>
  );
}
