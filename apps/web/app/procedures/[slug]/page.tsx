"use client";

import Link from "next/link";
import { use, useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Disclaimer, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconCheck, IconShield } from "@/components/Icons";
import { api } from "@/lib/api";

type Detail = Awaited<ReturnType<typeof api.procedure>>;

export default function ProcedureDetail({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<Detail | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let alive = true;
    setData(null);
    setError(false);
    api
      .procedure(slug, lang)
      .then((r) => alive && setData(r))
      .catch(() => alive && setError(true));
    return () => {
      alive = false;
    };
  }, [slug, lang]);

  if (error) {
    return (
      <div className="animate-fade-up">
        <EmptyState
          title={fa ? "این پروسیجر یافت نشد." : "Procedure not found."}
          description={
            fa
              ? "این شناسه در فهرست عمل‌ها نیست."
              : "That identifier is not in the procedure list."
          }
          action={
            <Link href="/procedures" className="btn-ghost !py-1.5 !text-xs">
              <IconArrow className="h-3.5 w-3.5 flip-rtl" />
              {fa ? "بازگشت به عمل‌ها" : "Back to procedures"}
            </Link>
          }
        />
      </div>
    );
  }

  if (!data)
    return (
      <div className="space-y-3">
        <LoadingSkeleton rows={2} />
        <LoadingSkeleton rows={4} />
      </div>
    );

  const stats = [
    { label: fa ? "مدت" : "Duration", value: data.duration_min ? `${data.duration_min} ${fa ? "دقیقه" : "min"}` : "—" },
    {
      label: fa ? "بستری" : "Length of stay",
      value:
        data.hospital_days == null
          ? "—"
          : data.hospital_days === 0
            ? fa ? "سرپایی" : "Day case"
            : `${data.hospital_days} ${fa ? "روز" : "days"}`,
    },
    { label: fa ? "بیهوشی" : "Anaesthesia", value: data.anesthesia ?? "—" },
    { label: "ICD-9", value: data.icd9 ?? "—" },
    { label: "CPT", value: data.cpt ?? "—" },
  ];

  return (
    <div className="animate-fade-up">
      <Link href="/procedures" className="mb-3 inline-flex items-center gap-1.5 text-[11.5px] text-slate-500 transition hover:text-mint-300">
        <IconArrow className="h-3.5 w-3.5 rotate-180 flip-rtl" />
        {fa ? "همه پروسیجرها" : "All procedures"}
      </Link>

      <PageHeader
        eyebrow={data.category.replace(/-/g, " ")}
        title={data.name}
        description={data.summary}
        breadcrumb={[
          { label: fa ? "عمل‌ها" : "Procedures", href: "/procedures" },
          { label: data.name },
        ]}
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-8">
          <div className="glass grid grid-cols-2 gap-3 p-4 sm:grid-cols-5">
            {stats.map((s) => (
              <div key={s.label}>
                <p className="text-[10px] uppercase tracking-wider text-slate-500">{s.label}</p>
                <p className="mt-0.5 text-[12.5px] font-semibold text-slate-200">{s.value}</p>
              </div>
            ))}
          </div>

          <Section title={fa ? "اندیکاسیون‌ها" : "Indications"} items={data.indications} tone="mint" />
          <Section title={fa ? "منع مصرف" : "Contraindications"} items={data.contraindications} tone="coral" />

          <div className="glass p-5">
            <h2 className="text-[13px] font-semibold text-white">{fa ? "رویکرد" : "Approach"}</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-slate-300">{data.approach}</p>
          </div>

          <div className="glass p-5">
            <h2 className="text-[13px] font-semibold text-white">{fa ? "ریسک" : "Risk"}</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-slate-300">{data.risk}</p>
          </div>

          <Section title={fa ? "عوارض" : "Complications"} items={data.complications} tone="amber" />

          <div className="glass p-5">
            <h2 className="text-[13px] font-semibold text-white">{fa ? "پیگیری" : "Follow-up"}</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-slate-300">{data.followup}</p>
          </div>

          <div className="glass p-5">
            <h2 className="mb-2 flex items-center gap-1.5 text-[13px] font-semibold text-white">
              <IconShield className="h-4 w-4 text-mint-400" />
              {fa ? "نکات کلیدی" : "Key pearls"}
            </h2>
            <ul className="space-y-2">
              {data.pearls.map((p, i) => (
                <li key={i} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
                  <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-mint-400" />
                  {p}
                </li>
              ))}
            </ul>
          </div>
        </div>

        <aside className="space-y-3 lg:col-span-4">
          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "داروهای مرتبط" : "Related drugs"}</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {data.related_drugs.map((d) => (
                <Link
                  key={d.slug}
                  href={`/drugs/${d.slug}`}
                  className="rounded-md border border-white/10 bg-white/[0.02] px-2 py-1 text-[11px] text-slate-300 transition hover:border-mint-400/30 hover:text-mint-300"
                >
                  {d.name}
                </Link>
              ))}
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "بیماری‌های مرتبط" : "Related diseases"}</h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {data.related_diseases.map((d) => (
                <Link
                  key={d.slug}
                  href={`/diseases/${d.slug}`}
                  className="rounded-md border border-white/10 bg-white/[0.02] px-2 py-1 text-[11px] text-slate-300 transition hover:border-coral-400/30 hover:text-coral-300"
                >
                  {d.name}
                </Link>
              ))}
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[12px] font-semibold text-white">{fa ? "منابع" : "Guidelines"}</h3>
            <ul className="mt-2 space-y-1.5 text-[11.5px] text-slate-400">
              {data.guidelines.map((g, i) => (
                <li key={i}>
                  <span className="text-slate-300">{g.source}</span>
                  {g.year ? <span className="text-slate-600"> · {g.year}</span> : null}
                </li>
              ))}
            </ul>
          </div>
        </aside>
      </div>

      <div className="glass mt-4 flex items-start gap-3 p-4">
        <IconAlert className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
        <p className="text-[11.5px] leading-relaxed text-slate-400">{data.disclaimer}</p>
      </div>
      <Disclaimer />
    </div>
  );
}

function Section({ title, items, tone }: { title: string; items: string[]; tone: "mint" | "coral" | "amber" }) {
  if (!items?.length) return null;
  const dot = { mint: "bg-mint-400", coral: "bg-coral-400", amber: "bg-amber-400" }[tone];
  return (
    <div className="glass p-5">
      <h2 className="text-[13px] font-semibold text-white">{title}</h2>
      <ul className="mt-2 space-y-2">
        {items.map((it, i) => (
          <li key={i} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
            <span className={`mt-1.5 h-1 w-1 shrink-0 rounded-full ${dot}`} />
            {it}
          </li>
        ))}
      </ul>
    </div>
  );
}
