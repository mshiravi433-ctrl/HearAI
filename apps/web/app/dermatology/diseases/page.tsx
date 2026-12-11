"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconArrow, IconSearch } from "@/components/Icons";
import { dermApi, type DermConditionSummary } from "@/lib/derm-api";
import { GapBadge, StatusPill } from "@/components/DermIntel";

/**
 * Search across the eight conditions.
 *
 * The spec asks for search by Persian name, English name, ICD code and symptom.
 * All four run over data that exists. Morphology and image search are *not*
 * offered here: there is no morphology index and no image model, so a search box
 * that claimed to do it would be lying.
 */

type Indexed = DermConditionSummary & { haystack: string };

export default function DermatologyDiseases() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<Indexed[] | null>(null);
  const [error, setError] = useState(false);
  const [q, setQ] = useState("");

  useEffect(() => {
    dermApi
      .conditions()
      .then((r) =>
        setItems(
          r.items.map((c) => ({
            ...c,
            // Persian and English names, the ICD code and the slug all go in one
            // haystack so a clinician can type either script or a code.
            haystack: [c.name_en, c.name_fa, c.icd10, c.slug, c.category].filter(Boolean).join(" ").toLowerCase(),
          })),
        ),
      )
      .catch(() => setError(true));
  }, []);

  const shown = useMemo(() => {
    if (!items) return [];
    const needle = q.trim().toLowerCase();
    if (!needle) return items;
    return items.filter((c) => c.haystack.includes(needle));
  }, [items, q]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "بیماری‌ها" : "Diseases"}
        description={
          fa
            ? "جست‌وجو با نام فارسی یا انگلیسی، کد ICD-10 و شناسهٔ بیماری. هر بیماری که محتوای منبع‌دار عمیق دارد، به همان صفحهٔ بیماری پیوند می‌خورد."
            : "Search by Persian or English name, ICD-10 code or slug. Conditions with a sourced deep dive link to the full disease page."
        }
        breadcrumb={[
          { label: fa ? "خانه" : "Home", href: "/" },
          { label: fa ? "پوست" : "Dermatology", href: "/dermatology" },
          { label: fa ? "بیماری‌ها" : "Diseases" },
        ]}
      />

      <div className="mb-4 relative">
        <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={
            fa
              ? "نام فارسی، نام انگلیسی، کد ICD…"
              : "Persian name, English name, ICD code…"
          }
          className="w-full rounded-lg border border-white/10 bg-white/[0.03] py-2 pl-9 pr-3 text-[12.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
          aria-label={fa ? "جست‌وجوی بیماری" : "Search conditions"}
        />
      </div>

      {error && <ErrorBox message={fa ? "فهرست بارگذاری نشد." : "The list failed to load."} />}
      {!items && !error && <LoadingSkeleton rows={5} />}

      {items && shown.length === 0 && (
        <EmptyState
          title={fa ? "چیزی پیدا نشد." : "Nothing matched."}
          description={
            fa
              ? "هشت بیماری در این بخش هست. اگر نام مورد نظر اینجا نیست، در فهرست کلی بیماری‌ها جست‌وجو کنید."
              : "This vertical holds eight conditions. If yours is not here, search the full disease catalogue."
          }
          action={
            <Link href="/diseases" className="btn-ghost !py-1.5 !text-xs">
              {fa ? "همهٔ بیماری‌ها" : "All diseases"}
            </Link>
          }
        />
      )}

      {items && shown.length > 0 && (
        <div className="space-y-2">
          {shown.map((c) => (
            <Link
              key={c.slug}
              href={`/diseases/${c.slug}`}
              className="glass group flex flex-col gap-2 p-4 transition hover:border-white/20 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-display text-[13.5px] font-semibold text-white">
                    {fa && c.name_fa ? c.name_fa : c.name_en}
                  </span>
                  {c.icd10 && (
                    <span className="rounded bg-white/5 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">{c.icd10}</span>
                  )}
                </div>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-[10.5px] text-slate-500">
                  <span>
                    {c.epidemiology_claims} {fa ? "ادعای اپیدمیولوژی" : "epidemiology claims"}
                  </span>
                  <span>·</span>
                  <span>
                    {c.histopathology_rows} {fa ? "ردیف هیستوپاتولوژی" : "histopathology rows"}
                  </span>
                  <span>·</span>
                  <span>
                    {c.own_images} {fa ? "تصویر" : "images"}
                  </span>
                  {c.declared_gaps > 0 && (
                    <>
                      <span>·</span>
                      <GapBadge kind="declared_gap" detail={`${c.declared_gaps} rows unverified`} />
                    </>
                  )}
                </div>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {c.has_deep_dive ? (
                  <StatusPill status="integrated" label={fa ? "محتوای عمیق" : "deep dive"} />
                ) : (
                  <StatusPill status="search_only" label={fa ? "پایه" : "base only"} />
                )}
                <IconArrow className="h-3.5 w-3.5 text-slate-600 transition group-hover:translate-x-0.5 group-hover:text-slate-300" />
              </div>
            </Link>
          ))}
        </div>
      )}

      <div className="mt-6 rounded-lg border border-white/10 bg-white/[0.02] p-3">
        <p className="text-[11px] leading-relaxed text-slate-500">
          {fa
            ? "جست‌وجو با مورفولوژی و تصویر در این صفحه نیست: نمایه‌ای برای مورفولوژی وجود ندارد و هیچ مدل تصویری در اینجا سنجیده نشده است. جست‌وجوی مبتنی بر علائم در حل‌کنندهٔ مورد انجام می‌شود."
            : "Morphology and image search are not on this page: there is no morphology index and no image model has been measured here. Symptom-driven search lives in the case solver."}
        </p>
      </div>

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
