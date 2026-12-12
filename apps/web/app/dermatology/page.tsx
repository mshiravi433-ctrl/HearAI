"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconBook, IconPill, IconSearch, IconShield } from "@/components/Icons";
import { dermApi, type DermConditionSummary } from "@/lib/derm-api";
import { StatusPill } from "@/components/DermIntel";

/**
 * The dermatology home. Its job is to be honest about scope before the clinician
 * clicks anything: which conditions are covered, where the sourced content runs
 * out, and how many data sources actually answer.
 */

const MODULES = [
  {
    href: "/dermatology/diseases",
    en: { title: "Diseases", body: "Profiles, histopathology, tests and duration. Declared gaps stay visible." },
    fa: { title: "بیماری‌ها", body: "پروفایل، هیستوپاتولوژی، آزمون‌ها و سیر. شکاف‌های اعلام‌شده پنهان نمی‌شوند." },
    icon: IconBook,
  },
  {
    href: "/dermatology/treatment",
    en: { title: "Treatment", body: "Protocol rows by line of therapy, each with its own source. Uncovered lines are named." },
    fa: { title: "درمان", body: "ردیف‌های پروتکل بر حسب خط درمان، هر کدام با منبع خود. خطوط پوشش‌داده‌نشده نام برده می‌شوند." },
    icon: IconShield,
  },
  {
    href: "/dermatology/medications",
    en: { title: "Medications", body: "Dossier with the 13-row population matrix, administration and conflicts." },
    fa: { title: "داروها", body: "پرونده با ماتریس ۱۳ ردیفی جمعیت، نحوهٔ مصرف و تعارض‌ها." },
    icon: IconPill,
  },
  {
    href: "/dermatology/case-solver",
    en: { title: "Case solver", body: "Ranked differential with the reason for each rank. No probability is claimed." },
    fa: { title: "حل‌کنندهٔ مورد", body: "تشخیص افتراقی رتبه‌بندی‌شده با دلیل هر رتبه. هیچ احتمالی ادعا نمی‌شود." },
    icon: IconSearch,
  },
  {
    href: "/dermatology/research",
    en: { title: "Live research", body: "Europe PMC literature and registered trials, each labelled for what it is." },
    fa: { title: "پژوهش زنده", body: "متون Europe PMC و کارآزمایی‌های ثبت‌شده، هر کدام با برچسب ماهیت خود." },
    icon: IconSearch,
  },
  {
    href: "/dermatology/sources",
    en: { title: "Data sources", body: "All 25 registered sources and what each one actually provides." },
    fa: { title: "منابع داده", body: "همهٔ ۲۵ منبع ثبت‌شده و آنچه هر کدام واقعاً فراهم می‌کند." },
    icon: IconAlert,
  },
];

export default function DermatologyHub() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<DermConditionSummary[] | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    dermApi
      .conditions()
      .then((r) => setItems(r.items))
      .catch(() => setError(true));
  }, []);

  const withDeep = items?.filter((i) => i.has_deep_dive).length ?? 0;
  const gaps = items?.reduce((n, i) => n + i.declared_gaps, 0) ?? 0;

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست ۲۰۲۶" : "Dermatology intelligence 2026"}
        title={fa ? "پوست" : "Dermatology"}
        description={
          fa
            ? "پروفایل بیماری، پروتکل درمان، پروندهٔ دارو با ماتریس جمعیت، و حل‌کنندهٔ مورد — همه با منبع، و همه با شکاف‌های اعلام‌شده."
            : "Disease profiles, treatment protocols, drug dossiers with the population matrix, and a case solver — every claim sourced, every gap declared."
        }
        breadcrumb={[{ label: fa ? "خانه" : "Home", href: "/" }, { label: fa ? "پوست" : "Dermatology" }]}
      />

      {error && <ErrorBox message={fa ? "فهرست بیماری‌ها بارگذاری نشد." : "The condition list failed to load."} />}

      {!items && !error && (
        <div className="space-y-3">
          <LoadingSkeleton rows={2} />
          <LoadingSkeleton rows={4} />
        </div>
      )}

      {items && (
        <>
          <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[
              { v: String(items.length), en: "conditions", fa: "بیماری" },
              { v: String(withDeep), en: "with sourced deep dive", fa: "با محتوای عمیق منبع‌دار" },
              { v: String(gaps), en: "declared gaps", fa: "شکاف اعلام‌شده" },
              { v: "25", en: "registered sources", fa: "منبع ثبت‌شده" },
            ].map((s) => (
              <div key={s.en} className="glass p-3">
                <div className="font-display text-xl font-semibold text-white">{s.v}</div>
                <div className="mt-0.5 text-[11px] leading-tight text-slate-500">{fa ? s.fa : s.en}</div>
              </div>
            ))}
          </div>

          <div className="mb-2 flex items-baseline justify-between">
            <h2 className="font-display text-base font-semibold text-white">{fa ? "ماژول‌ها" : "Modules"}</h2>
            <span className="text-[10.5px] text-slate-600">
              {fa ? "هر ماژول از دادهٔ موجود سرو می‌شود" : "every module serves data that exists"}
            </span>
          </div>
          <div className="mb-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {MODULES.map((m) => {
              const Icon = m.icon;
              const copy = fa ? m.fa : m.en;
              return (
                <Link key={m.href} href={m.href} className="glass group flex flex-col p-4 transition hover:border-white/20">
                  <div className="mb-2 flex items-center justify-between">
                    <Icon className="h-4 w-4 text-slate-400 transition group-hover:text-white" />
                    <IconArrow className="h-3.5 w-3.5 text-slate-600 transition group-hover:translate-x-0.5 group-hover:text-slate-300" />
                  </div>
                  <div className="font-display text-[13.5px] font-semibold text-white">{copy.title}</div>
                  <p className="mt-1 text-[11.5px] leading-relaxed text-slate-500">{copy.body}</p>
                </Link>
              );
            })}
          </div>

          <div className="mb-3 flex items-baseline justify-between">
            <h2 className="font-display text-base font-semibold text-white">{fa ? "بیماری‌های پوشش‌داده‌شده" : "Covered conditions"}</h2>
            <Link href="/dermatology/diseases" className="text-[11px] text-slate-400 hover:text-white">
              {fa ? "همه با جزئیات" : "All with detail"} →
            </Link>
          </div>
          <div className="grid gap-2 sm:grid-cols-2">
            {items.map((c) => (
              <Link
                key={c.slug}
                href={`/diseases/${c.slug}`}
                className="glass flex items-start justify-between gap-3 p-3 transition hover:border-white/20"
              >
                <div className="min-w-0">
                  <div className="truncate text-[12.5px] font-medium text-slate-100">
                    {fa && c.name_fa ? c.name_fa : c.name_en}
                  </div>
                  <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-[10.5px] text-slate-500">
                    {c.icd10 && <span className="font-mono">{c.icd10}</span>}
                    <span>·</span>
                    <span>
                      {c.histopathology_rows} {fa ? "ردیف هیستو" : "histo rows"}
                    </span>
                    {c.declared_gaps > 0 && (
                      <>
                        <span>·</span>
                        <span className="text-amber-400/80">
                          {c.declared_gaps} {fa ? "شکاف" : "gaps"}
                        </span>
                      </>
                    )}
                  </div>
                </div>
                {c.has_deep_dive ? (
                  <StatusPill status="integrated" label={fa ? "عمیق" : "deep"} />
                ) : (
                  <StatusPill status="search_only" label={fa ? "پایه" : "base"} />
                )}
              </Link>
            ))}
          </div>
        </>
      )}

      <div className="mt-8">
        <Disclaimer />
      </div>
    </div>
  );
}
