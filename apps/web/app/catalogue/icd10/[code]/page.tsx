"use client";

/**
 * One ICD-10 code.
 *
 * The page has one job beyond showing the code: it must not look like the disease
 * page. A code with a written record renders a link to that record; a code
 * without one renders the official title, the chapter and block it sits in, and
 * an explicit line saying this is an index entry with no advice attached.
 */

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api, ApiError } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { IcdCodeDetail } from "@/lib/types";
import { PageHeader, ErrorBox } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconBook } from "@/components/Icons";

export default function IcdCodePage() {
  const { code } = useParams<{ code: string }>();
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<IcdCodeDetail | null>(null);
  const [error, setError] = useState<"notfound" | "failed" | null>(null);

  useEffect(() => {
    if (!code) return;
    setData(null);
    setError(null);
    api
      .icd10Code(decodeURIComponent(code))
      .then(setData)
      .catch((e) => setError(e instanceof ApiError && e.status === 404 ? "notfound" : "failed"));
  }, [code]);

  if (error === "notfound")
    return (
      <EmptyState
        title={fa ? "این کد در نمایه نیست." : "That code is not in the index."}
        description={
          fa
            ? "نمایه کدهای WHO ICD-10 را دارد؛ زیربخش‌های ICD-10-CM آمریکایی ممکن است در آن نباشند."
            : "The index holds WHO ICD-10 codes. US ICD-10-CM subdivisions may not exist in it."
        }
        action={
          <Link href="/catalogue" className="btn-ghost !py-1.5 !text-xs">
            {fa ? "بازگشت به نمایه" : "Back to the catalogue"}
          </Link>
        }
      />
    );
  if (error === "failed") return <ErrorBox message={fa ? "بارگذاری نشد." : "Could not load the code."} />;
  if (!data) return <LoadingSkeleton rows={4} />;

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { href: "/catalogue", label: fa ? "نمایه" : "Catalogue" },
          { label: data.code },
        ]}
        eyebrow={`ICD-10 · ${data.code}`}
        title={fa ? data.title_fa ?? data.title : data.title}
        description={
          data.chapter
            ? `${data.chapter.roman} — ${data.chapter.title}${data.block ? ` · ${data.block.code}: ${data.block.title}` : ""}`
            : undefined
        }
      />

      {data.depth === "curated" && data.curated ? (
        <Link
          href={data.curated.href}
          className="glass group mb-4 flex items-center gap-3 border-mint-400/25 bg-mint-400/[0.05] p-4 transition hover:border-mint-400/40"
        >
          <IconBook className="h-5 w-5 shrink-0 text-mint-400" />
          <span className="min-w-0 flex-1">
            <span className="block text-[13px] font-semibold text-mint-300">
              {fa ? "این مورد پروندهٔ نوشته‌شده دارد" : "This condition has a written record"}
            </span>
            <span className="mt-0.5 block text-[12px] text-slate-400">
              {fa ? data.curated.name_fa : data.curated.name_en} —{" "}
              {fa ? "علائم، تشخیص، درمان" : "symptoms, diagnostics, treatment"}
            </span>
          </span>
          <IconArrow className="h-4 w-4 shrink-0 text-mint-400 transition group-hover:translate-x-0.5" />
        </Link>
      ) : (
        <div className="glass mb-4 border-amberish-400/25 bg-amberish-400/[0.05] p-4">
          <div className="flex items-center gap-2">
            <IconAlert className="h-4 w-4 text-amberish-400" />
            <h2 className="text-[13px] font-semibold text-amberish-300">
              {fa ? "فقط نمایه — بدون توصیهٔ بالینی" : "Index entry only — no clinical advice"}
            </h2>
          </div>
          <p className="mt-2 text-[12px] leading-relaxed text-slate-400">
            {fa
              ? "این ردیف از نمایهٔ رسمی ICD-10 آمده است: یک کد و عنوان. هیچ علامت، تشخیص یا درمانی اینجا نوشته نشده و باید از منبع بالینی معتبر خوانده شود."
              : "This row comes from the official ICD-10 index: a code and a title. No symptoms, diagnostics or treatment are written here, and they must be read from an authoritative clinical source."}
          </p>
        </div>
      )}

      <section className="glass p-4">
        <h2 className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-slate-400">
          {fa ? "عنوان رسمی" : "Official title"}
        </h2>
        <p className="text-[14px] leading-relaxed text-fg">{data.title}</p>
        {data.title_fa && (
          <p className="mt-1.5 text-[13px] text-slate-400" dir="rtl">
            {data.title_fa}
            {data.title_fa_source === "synonym" && (
              <span className="ms-1.5 rounded border border-amber-400/25 bg-amber-400/[0.07] px-1 py-0.5 text-[9.5px] text-amber-300/80">
                {fa ? "نام رایج، دست‌نویس" : "common name, hand-written"}
              </span>
            )}
          </p>
        )}
        {!data.title_fa && fa && (
          <p className="mt-1.5 text-[11px] text-slate-500">
            عنوان فارسی این کد در ویکی‌داده موجود نیست؛ عنوان رسمی انگلیسی نشان داده می‌شود.
          </p>
        )}
        {data.also_known_as_fa.length > 0 && (
          <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
            {fa ? "همچنین شناخته می‌شود به: " : "Also known as: "}
            <span dir="rtl">{data.also_known_as_fa.join(" · ")}</span>
          </p>
        )}
      </section>

      {data.block && (
        <section className="glass mt-3 p-4">
          <h2 className="mb-2 text-[12px] font-semibold uppercase tracking-wide text-slate-400">
            {fa ? "بلوک" : "Block"}
          </h2>
          <p className="text-[13px] text-fg">
            <code className="rounded border border-white/10 bg-white/5 px-1.5 py-0.5 font-mono text-[11.5px] text-accent-soft">
              {data.block.code}
            </code>{" "}
            {data.block.title}
          </p>
        </section>
      )}
    </div>
  );
}
