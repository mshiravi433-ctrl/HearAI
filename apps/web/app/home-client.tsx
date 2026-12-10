"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import {
  IconActivity,
  IconArrow,
  IconBrain,
  IconBook,
  IconCalc,
  IconCube,
  IconHeart,
  IconPill,
  IconPulse,
  IconShield,
  IconSwap,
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

const modules = [
  { href: "/ai-doctor", Icon: IconBrain, en: "AI Doctor", fa: "دکتر هوشمند", dEn: "Multi-agent consult with evidence and confidence", dFa: "مشاوره چندعاملی با شواهد و سطح اطمینان" },
  { href: "/diseases", Icon: IconHeart, en: "Disease Atlas", fa: "اطلس بیماری‌ها", dEn: "Cardiology knowledge base with references", dFa: "پایگاه دانش قلب با ارجاع علمی" },
  { href: "/drugs", Icon: IconPill, en: "Drug Library", fa: "بانک دارو", dEn: "Mechanism, dosing, monitoring and toxicity", dFa: "مکانیسم، دوز، پایش و سمیت" },
  { href: "/interactions", Icon: IconSwap, en: "Drug Interactions", fa: "تداخل دارویی", dEn: "Curated high-risk pairs with management advice", dFa: "جفت‌های پرخطر با راهنمای مدیریت" },
  { href: "/calculators", Icon: IconCalc, en: "Risk Calculators", fa: "محاسبه‌گرهای ریسک", dEn: "Deterministic, auditable clinical scores", dFa: "امتیازهای بالینی قطعی و قابل ممیزی" },
  { href: "/analyser", Icon: IconPulse, en: "Unified Analyser", fa: "تحلیل‌گر یکپارچه", dEn: "Symptoms, labs, ECG and meds read together", dFa: "علائم، آزمایش، ECG و دارو در یک تصویر" },
  { href: "/procedures", Icon: IconCube, en: "Procedures", fa: "عمل‌ها", dEn: "Cardiac surgery and interventions, step by step", dFa: "جراحی و مداخلات قلبی، گام‌به‌گام" },
  { href: "/monographs", Icon: IconBook, en: "Monographs", fa: "جزوه‌ها", dEn: "Structured study guides with exam questions", dFa: "جزوه‌های ساختارمند با پرسش آزمون" },
  { href: "/prescription", Icon: IconShield, en: "Prescription", fa: "نسخه دقیق", dEn: "Safety-checked draft for clinician signature", dFa: "پیش‌نویس با بررسی ایمنی برای امضای پزشک" },
  { href: "/ecg", Icon: IconActivity, en: "ECG Analysis", fa: "تحلیل نوار قلب", dEn: "Interval rules with emergency escalation", dFa: "قواعد فاصله با ارجاع اورژانسی" },
  { href: "/anatomy", Icon: IconCube, en: "3D Heart Atlas", fa: "اطلس سه‌بعدی قلب", dEn: "Interactive anatomy (Phase 4 preview)", dFa: "آناتومی تعاملی (پیش‌نمایش فاز ۴)" },
  { href: "/patients", Icon: IconPulse, en: "Patient Records", fa: "پرونده بیماران", dEn: "Structured records with PDF reports", dFa: "پرونده ساختاریافته با گزارش PDF" },
];

export function HomeClient({ initialStats }: { initialStats: Stats | null }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [stats, setStats] = useState<Stats | null>(initialStats);
  const [apiState, setApiState] = useState<"loading" | "up" | "down">(
    initialStats ? "up" : "loading",
  );

  useEffect(() => {
    api
      .health()
      .then((r) => {
        setStats(r.knowledge_base as unknown as Stats);
        setApiState("up");
      })
      .catch(() => setApiState("down"));
  }, []);

  return (
    <div className="animate-fade-up">
      <section className="relative overflow-hidden rounded-3xl border border-white/[0.07] bg-gradient-to-br from-ink-800/80 via-ink-900/60 to-ink-950 p-6 sm:p-10">
        <div className="pointer-events-none absolute -end-24 -top-24 h-72 w-72 rounded-full bg-mint-500/10 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 -start-16 h-56 w-56 rounded-full bg-coral-500/10 blur-3xl" />
        <div className="relative max-w-2xl">
          <span className="chip border-mint-400/30 bg-mint-400/10 text-mint-300">
            {fa ? "پیش‌نمایش نسخه اول (MVP)" : "MVP preview"}
          </span>
          <h1 className="mt-4 font-display text-3xl font-semibold leading-tight tracking-tight text-white sm:text-4xl">
            {fa ? (
              <>
                یک محیط واحد برای <span className="text-mint-300">هوش قلب</span>
              </>
            ) : (
              <>
                One platform for <span className="text-mint-300">cardiac intelligence</span>
              </>
            )}
          </h1>
          <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-slate-400">
            {fa
              ? "از اطلس سه‌بعدی تا تحلیل نوار قلب، بررسی دارو و تصمیم‌یار بالینی — همه بر پایه یک پایگاه دانش مشترک، با شفافیت در شواهد و ایمنی بیمار."
              : "From the 3D atlas to ECG analysis, pharmacology and clinical decision support — all on one shared knowledge base, with transparent evidence and patient safety."}
          </p>
          <div className="mt-6 flex flex-wrap gap-2.5">
            <Link href="/ai-doctor" className="btn-primary">
              <IconBrain className="h-[18px] w-[18px]" />
              {fa ? "مشاوره با دکتر هوشمند" : "Consult AI Doctor"}
            </Link>
            <Link href="/diseases" className="btn-ghost">
              {fa ? "مرور اطلس بیماری‌ها" : "Explore diseases"}
              <IconArrow className="h-4 w-4 flip-rtl" />
            </Link>
          </div>
        </div>
      </section>

      <section className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatCard label={fa ? "بیماری" : "Diseases"} value={stats?.diseases} state={apiState} />
        <StatCard label={fa ? "دارو" : "Drugs"} value={stats?.drugs} state={apiState} />
        <StatCard label={fa ? "تداخل دارویی" : "Interactions"} value={stats?.interactions} state={apiState} />
        <StatCard label={fa ? "محاسبه‌گر" : "Calculators"} value={stats?.calculators} state={apiState} />
        <StatCard label={fa ? "عمل جراحی" : "Procedures"} value={stats?.procedures} state={apiState} />
        <StatCard label={fa ? "جزوه" : "Monographs"} value={stats?.monographs} state={apiState} />
      </section>

      <section className="mt-8">
        <div className="mb-3 flex items-center justify-between">
          <h2 className="section-title">{fa ? "ماژول‌ها" : "Modules"}</h2>
          {apiState === "down" && (
            <span className="chip border-coral-500/30 bg-coral-500/10 text-coral-400">
              {fa ? "API در دسترس نیست" : "API offline"}
            </span>
          )}
        </div>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {modules.map(({ href, Icon, en, fa: faName, dEn, dFa }) => (
            <Link key={href} href={href} className="card card-hover group p-4">
              <span className="grid h-10 w-10 place-items-center rounded-xl bg-white/[0.04] ring-1 ring-white/[0.06] transition group-hover:bg-mint-500/10 group-hover:ring-mint-400/30">
                <Icon className="h-5 w-5 text-slate-300 transition group-hover:text-mint-300" />
              </span>
              <h3 className="mt-3 text-sm font-semibold text-white">{fa ? faName : en}</h3>
              <p className="mt-1 text-[12px] leading-relaxed text-slate-500">{fa ? dFa : dEn}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="mt-8 grid gap-3 lg:grid-cols-3">
        <div className="card p-5 lg:col-span-2">
          <h2 className="section-title">{fa ? "اصول طراحی ایمنی" : "Safety-by-design"}</h2>
          <ul className="mt-3 grid gap-2.5 sm:grid-cols-2">
            {[
              [fa ? "محاسبه‌گرهای قطعی هستند؛ مدل زبانی امتیاز بالینی محاسبه نمی‌کند." : "Calculators are deterministic — no LLM computes a clinical score.", IconCalc],
              [fa ? "هر پاسخ شامل شواهد، اطمینان و محدودیت‌ها است." : "Every answer carries evidence, confidence and limitations.", IconHeart],
              [fa ? "تریاژ فقط می‌تواند به اورژانس ارجاع دهد، هرگز اطمینان کاذب نمی‌دهد." : "Triage can only escalate to emergency — it never gives false reassurance.", IconActivity],
              [fa ? "پاسخ‌ها برای ممیزی ثبت می‌شوند." : "Responses are audited for traceability.", IconBrain],
            ].map(([text, I], i) => {
              const Icon = I as typeof IconCalc;
              return (
                <li key={i} className="flex items-start gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3">
                  <Icon className="mt-0.5 h-4 w-4 shrink-0 text-mint-400" />
                  <span className="text-[12px] leading-relaxed text-slate-400">{text as string}</span>
                </li>
              );
            })}
          </ul>
        </div>
        <div className="card flex flex-col justify-between p-5">
          <div>
            <h2 className="section-title">{fa ? "سه داشبورد" : "Three dashboards"}</h2>
            <div className="mt-3 space-y-2">
              {(fa
                ? [["پزشک", "تشخیص افتراقی، تحلیل ECG، تداخل دارو"], ["دانشجو", "کیس، flashcards، آزمون"], ["بیمار", "علائم، داروها، روند شاخص‌ها"]]
                : [["Clinician", "Differential, ECG, interactions"], ["Student", "Cases, flashcards, quizzes"], ["Patient", "Symptoms, meds, trends"]]
              ).map(([title, desc]) => (
                <div key={title} className="rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                  <p className="text-[12px] font-semibold text-white">{title}</p>
                  <p className="text-[11px] text-slate-500">{desc}</p>
                </div>
              ))}
            </div>
          </div>
          <p className="mt-4 text-[11px] leading-relaxed text-slate-500">
            {fa ? "در نسخه نمایشی، دسترسی‌ها یکسان است؛ نقش‌ها در فاز ۱ فعال می‌شوند." : "Demo build uses a single role; role-based access lands in Phase 1."}
          </p>
        </div>
      </section>
    </div>
  );
}

function StatCard({ label, value, state }: { label: string; value?: number; state: string }) {
  return (
    <div className="card p-4">
      <div className="font-display text-2xl font-semibold tabular-nums text-mint-300">
        {state === "loading" ? "—" : value ?? 0}
      </div>
      <div className="mt-0.5 text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</div>
    </div>
  );
}
