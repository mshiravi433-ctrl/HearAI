"use client";

/**
 * One ATC substance.
 *
 * Same rule as the ICD page: this is an index row unless a written drug record
 * exists, and it says which. The DDD shown here is a statistical unit for
 * utilisation research, never a dose recommendation, and the API sends that
 * caveat with the number rather than leaving the UI to remember it.
 */

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { AtcDrugDetail } from "@/lib/types";
import { PageHeader, ErrorBox } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconPill } from "@/components/Icons";

export default function AtcDrugPage() {
  const { code } = useParams<{ code: string }>();
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<AtcDrugDetail | null>(null);
  const [error, setError] = useState<"notfound" | "failed" | null>(null);

  useEffect(() => {
    if (!code) return;
    setData(null);
    setError(null);
    api
      .atcDrug(decodeURIComponent(code))
      .then(setData)
      .catch((e) => setError(e instanceof ApiError && e.status === 404 ? "notfound" : "failed"));
  }, [code]);

  if (error === "notfound")
    return (
      <EmptyState
        title={fa ? "این کد ATC در نمایه نیست." : "That ATC code is not in the index."}
        description={fa ? "کد پنج‌حرفی ATC را امتحان کنید، مثل C09AA05." : "Try a five-character ATC code, e.g. C09AA05."}
        action={
          <Link href="/catalogue" className="btn-ghost !py-1.5 !text-xs">
            {fa ? "بازگشت به نمایه" : "Back to the catalogue"}
          </Link>
        }
      />
    );
  if (error === "failed") return <ErrorBox message={fa ? "بارگذاری نشد." : "Could not load the substance."} />;
  if (!data) return <LoadingSkeleton rows={4} />;

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { href: "/catalogue", label: fa ? "نمایه" : "Catalogue" },
          { label: data.atc5 },
        ]}
        eyebrow={`ATC · ${data.atc5}`}
        title={
          fa && data.name_fa
            ? data.name_fa
            : data.names.map((n) => n[0]?.toUpperCase() + n.slice(1)).join(", ")
        }
        description={data.atc4_name ? `${data.atc4} — ${data.atc4_name}` : undefined}
      />

      {data.depth === "curated" && data.curated ? (
        <Link
          href={data.curated.href}
          className="glass group mb-4 flex items-center gap-3 border-mint-400/25 bg-mint-400/[0.05] p-4 transition hover:border-mint-400/40"
        >
          <IconPill className="h-5 w-5 shrink-0 text-mint-400" />
          <span className="min-w-0 flex-1">
            <span className="block text-[13px] font-semibold text-mint-300">
              {fa ? "این دارو پروندهٔ نوشته‌شده دارد" : "This drug has a written record"}
            </span>
            <span className="mt-0.5 block text-[12px] text-slate-400">
              {fa ? data.curated.name_fa : "dose, interactions, contraindications"}
            </span>
          </span>
          <IconArrow className="h-4 w-4 shrink-0 text-mint-400 transition group-hover:translate-x-0.5" />
        </Link>
      ) : (
        <div className="glass mb-4 border-amberish-400/25 bg-amberish-400/[0.05] p-4">
          <div className="flex items-center gap-2">
            <IconAlert className="h-4 w-4 text-amberish-400" />
            <h2 className="text-[13px] font-semibold text-amberish-300">
              {fa ? "فقط نمایه — بدون دوز یا تداخل" : "Index entry only — no dose or interaction"}
            </h2>
          </div>
          <p className="mt-2 text-[12px] leading-relaxed text-slate-400">
            {fa
              ? "این ردیف از طبقه‌بندی ATC آمده است: ماده و طبقهٔ درمانی. دوز، تداخل و منع مصرف اینجا نوشته نشده و باید از برگهٔ محصول یا مرجع دارویی خوانده شود."
              : "This row comes from the ATC classification: a substance and its therapeutic class. Dose, interactions and contraindications are not written here and must be read from the product label or a drug reference."}
          </p>
        </div>
      )}

      <section className="glass p-4">
        <h2 className="mb-1 text-[12px] font-semibold uppercase tracking-wide text-slate-400">
          {fa ? "نام‌های تجاری در ایران" : "Iranian trade names"}
        </h2>
        {data.iran_brands.length === 0 ? (
          <p className="mt-2 text-[12px] text-slate-500">
            {fa
              ? "هیچ نام تجاری ایرانی برای این ماده در فهرست واردشده نیست."
              : "No Iranian trade name for this substance is in the imported list."}
          </p>
        ) : (
          <>
            <p className="mb-2 text-[11px] leading-relaxed text-slate-500">
              {fa ? data.iran_brands_note_fa : data.iran_brands_note_en}
            </p>
            <ul className="flex flex-wrap gap-1.5">
              {data.iran_brands.map((b) => (
                <li
                  key={b.brand_fa}
                  className="rounded-lg border border-teal-400/25 bg-teal-400/[0.07] px-2.5 py-1 text-[12.5px] text-teal-200"
                  title={`${b.generic.join(", ")}${b.companies.length ? ` · ${b.companies[0]}` : ""}`}
                >
                  {b.brand_fa}
                  {b.products > 1 && (
                    <span className="ms-1 text-[10px] text-teal-400/60">×{b.products}</span>
                  )}
                </li>
              ))}
            </ul>
          </>
        )}
      </section>

      <section className="glass mt-3 p-4">
        <h2 className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-slate-400">
          {fa ? "طبقه‌بندی" : "Classification"}
        </h2>
        <dl className="grid gap-2 text-[13px] sm:grid-cols-2">
          <div>
            <dt className="text-[10.5px] uppercase tracking-wide text-slate-500">ATC4</dt>
            <dd className="text-fg">{data.atc4} {data.atc4_name}</dd>
          </div>
          <div>
            <dt className="text-[10.5px] uppercase tracking-wide text-slate-500">
              {fa ? "محصولات ثبت‌شده" : "Listed products"}
            </dt>
            <dd className="text-fg">{data.products.toLocaleString()}</dd>
          </div>
          {data.ddd && (
            <div className="sm:col-span-2">
              <dt className="text-[10.5px] uppercase tracking-wide text-slate-500">
                {fa ? "دوز روزانهٔ تعریف‌شده" : "Defined daily dose"}
              </dt>
              <dd className="text-fg">
                {data.ddd} {data.ddd_unit} {data.route ? `(${data.route})` : ""}
                <p className="mt-1 text-[11px] leading-relaxed text-amberish-200/80">
                  {fa ? data.ddd_note_fa : data.ddd_note_en}
                </p>
              </dd>
            </div>
          )}
        </dl>
      </section>
    </div>
  );
}
