"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { DrugDetail } from "@/lib/types";
import { Disclaimer, Severity } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconSwap } from "@/components/Icons";

export default function DrugDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<DrugDetail | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!slug) return;
    setData(null);
    setError(false);
    api.drug(slug, lang).then(setData).catch(() => setError(true));
  }, [slug, lang]);

  if (error)
    return (
      <EmptyState
        title={fa ? "دارو پیدا نشد." : "Drug not found."}
        description={
          fa
            ? "این شناسه در بانک دارو نیست. فهرست داروها را ببینید."
            : "That identifier is not in the drug library. Browse the drug list instead."
        }
        action={
          <Link href="/drugs" className="btn-ghost !py-1.5 !text-xs">
            {fa ? "همهٔ داروها" : "All drugs"}
          </Link>
        }
      />
    );
  if (!data)
    return (
      <div className="space-y-3">
        <LoadingSkeleton rows={2} />
        <LoadingSkeleton rows={4} />
      </div>
    );

  return (
    <div className="animate-fade-up">
      <nav aria-label="Breadcrumb" className="mb-3 flex flex-wrap items-center gap-1 text-[11px]">
        <Link href="/drugs" className="text-slate-500 transition hover:text-slate-300">
          {fa ? "بانک دارو" : "Drug library"}
        </Link>
        <span className="text-slate-600">/</span>
        <span className="text-slate-400">{data.name}</span>
      </nav>

      <header className="glass p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          <span className="chip">{data.drug_class}</span>
          {(data.origin === "herbal" || data.origin === "supplement") && (
            <span className="chip border-emerald-500/30 bg-emerald-500/10 text-emerald-300">
              {data.origin === "herbal" ? (fa ? "گیاهی" : "Herbal") : fa ? "مکمل" : "Supplement"}
            </span>
          )}
          {data.pregnancy_risk && (
            <span className={`chip ${data.pregnancy_risk === "X" || data.pregnancy_risk === "D" ? "border-coral-500/30 bg-coral-500/10 text-coral-400" : ""}`}>
              {fa ? "طبقه بارداری" : "Pregnancy"} {data.pregnancy_risk}
            </span>
          )}
          {data.high_alert && (
            <span className="chip border-coral-500/30 bg-coral-500/10 text-coral-400">
              <IconAlert className="h-3 w-3" />
              {fa ? "داروی پرخطر" : "High-alert medication"}
            </span>
          )}
        </div>
        <h1 className="mt-3 font-display text-2xl font-semibold text-white">{data.name}</h1>
        {data.herbal_name && (
          <p className="mt-1 text-[12px] text-emerald-300/80">
            {fa ? "نام رایج" : "Common name"}: {data.herbal_name}
          </p>
        )}
        {data.brand_names.length > 0 && (
          <p className="mt-1 text-[12px] text-slate-500">
            {fa ? "نام‌های تجاری" : "Brand names"}: {data.brand_names.join(" · ")}
          </p>
        )}
        <p className="mt-3 max-w-3xl text-sm leading-relaxed text-slate-300">{data.mechanism}</p>
      </header>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Card title={fa ? "اندیکاسیون‌ها" : "Indications"} items={data.indications} tone="mint" />
          <Card title={fa ? "موارد منع مصرف" : "Contraindications"} items={data.contraindications} tone="coral" />

          <div className="glass p-5">
            <h2 className="mb-3 font-display text-base font-semibold text-white">{fa ? "دوزینگ" : "Dosing"}</h2>
            <dl className="space-y-2.5">
              {[
                [fa ? "بزرگسال" : "Adult", data.adult_dosage],
                [fa ? "کودک" : "Pediatric", data.pediatric_dosage],
                [fa ? "تنظیم کلیوی" : "Renal adjustment", data.renal_adjustment],
                [fa ? "تنظیم کبدی" : "Hepatic adjustment", data.hepatic_adjustment],
              ]
                .filter(([, v]) => v)
                .map(([k, v]) => (
                  <div key={k} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
                    <dt className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">{k}</dt>
                    <dd className="mt-0.5 text-[12.5px] leading-relaxed text-slate-300">{v}</dd>
                  </div>
                ))}
            </dl>
          </div>

          <Card title={fa ? "عوارض جانبی" : "Adverse effects"} items={data.adverse_effects} />

          <div className="glass p-5">
            <h2 className="mb-2 font-display text-base font-semibold text-white">
              {fa ? "تداخل‌های دارویی" : "Drug interactions"}
            </h2>
            {data.interactions.length === 0 ? (
              <p className="muted">{fa ? "تداخلی در داده ثبت نشده است." : "No recorded interactions in this dataset."}</p>
            ) : (
              <ul className="space-y-2">
                {data.interactions.map((i) => (
                  <li key={i.interaction_id} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link href={`/drugs/${i.slug}`} className="text-[13px] font-semibold text-mint-300 hover:underline">
                        {i.name}
                      </Link>
                      <Severity severity={i.severity} />
                    </div>
                    <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">
                      {lang === "fa" ? i.summary_fa : i.summary_en}
                    </p>
                    <p className="mt-1 text-[12px] leading-relaxed text-amberish-400/90">
                      <span className="font-semibold">{fa ? "مدیریت: " : "Management: "}</span>
                      {lang === "fa" ? i.management_fa : i.management_en}
                    </p>
                  </li>
                ))}
              </ul>
            )}
            <Link href="/interactions" className="btn-ghost mt-3 !py-2 !text-xs">
              <IconSwap className="h-4 w-4" />
              {fa ? "بررسی تداخل چند دارو" : "Check a medication list"}
            </Link>
          </div>
        </div>

        <aside className="space-y-4">
          <Card title={fa ? "پایش" : "Monitoring"} items={data.monitoring} />
          <div className="glass p-4">
            <h3 className="text-[13px] font-semibold text-white">{fa ? "سمیت و مصرف بیش از حد" : "Toxicity & overdose"}</h3>
            <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">{data.toxicity}</p>
            <p className="mt-2 text-[12px] leading-relaxed text-slate-400">{data.overdose}</p>
          </div>
          <div className="glass p-4">
            <h3 className="text-[13px] font-semibold text-white">{fa ? "بارداری" : "Pregnancy"}</h3>
            <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">{data.pregnancy}</p>
          </div>
        </aside>
      </div>
      <Disclaimer />
    </div>
  );
}

function Card({ title, items, tone }: { title: string; items: string[]; tone?: "mint" | "coral" }) {
  if (!items?.length) return null;
  return (
    <div className="glass p-5">
      <h2 className="mb-2.5 font-display text-base font-semibold text-white">{title}</h2>
      <ul className="space-y-1.5">
        {items.map((i) => (
          <li key={i} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
            <span className={tone === "coral" ? "text-coral-400" : "text-mint-400"}>•</span>
            {i}
          </li>
        ))}
      </ul>
    </div>
  );
}
