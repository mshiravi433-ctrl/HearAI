"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { DiseaseDetail } from "@/lib/types";
import { Disclaimer, ErrorBox } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconBook, IconHeart, IconPill } from "@/components/Icons";
import { ATLAS_OUT_OF_SCOPE, atlasFor } from "@/lib/atlas";
import { Section } from "@/components/Section";
import { ConditionImages, ConditionDeepDive } from "@/components/DermDeep";
import { deepFor } from "@/lib/derm-deep";

export default function DiseaseDetailPage() {
  const { slug } = useParams<{ slug: string }>();
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<DiseaseDetail | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    if (!slug) return;
    setData(null);
    setError(false);
    api.disease(slug, lang).then(setData).catch(() => setError(true));
  }, [slug, lang]);

  if (error)
    return (
      <EmptyState
        title={fa ? "بیماری پیدا نشد." : "Disease not found."}
        description={
          fa
            ? "این شناسه در پایگاه دانش نیست. فهرست بیماری‌ها را ببینید."
            : "That identifier is not in the knowledge base. Browse the disease list instead."
        }
        action={
          <Link href="/diseases" className="btn-ghost !py-1.5 !text-xs">
            {fa ? "همهٔ بیماری‌ها" : "All diseases"}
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

  const binding = atlasFor(slug ?? "");
  const outOfScope = slug ? ATLAS_OUT_OF_SCOPE[slug] : undefined;
  const deep = slug ? deepFor(slug) : undefined;

  return (
    <div className="animate-fade-up">
      <nav aria-label="Breadcrumb" className="mb-3 flex flex-wrap items-center gap-1 text-[11px]">
        <Link href="/diseases" className="text-slate-500 transition hover:text-slate-300">
          {fa ? "اطلس بیماری‌ها" : "Disease atlas"}
        </Link>
        <span className="text-slate-600">/</span>
        <span className="text-slate-400">{data.name}</span>
      </nav>

      <header className="glass p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          <span className="chip" style={{ borderColor: "rgba(34,211,238,.28)", color: "var(--accent-cyan)" }}>
            {data.category.replaceAll("-", " ")}
          </span>
          {data.icd10 && <span className="chip font-mono">{data.icd10}</span>}
        </div>
        <h1 className="mt-3 font-display text-2xl font-semibold tracking-tight text-white">{data.name}</h1>
        <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-400">{data.summary}</p>
      </header>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          <Section title={fa ? "پاتوفیزیولوژی" : "Pathophysiology"}>
            <p className="muted">{data.pathophysiology}</p>
          </Section>

          <Section title={fa ? "علائم" : "Symptoms"}>
            <ul className="grid gap-2 sm:grid-cols-2">
              {data.symptoms.map((s, i) => (
                <li key={i} className="flex items-start gap-2 rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2">
                  <span className={`mt-1 h-1.5 w-1.5 rounded-full ${s.key ? "bg-coral-400" : "bg-slate-500"}`} />
                  <span className="text-[12.5px] leading-relaxed text-slate-300">{s[lang] ?? s.en}</span>
                </li>
              ))}
            </ul>
          </Section>

          <Section title={fa ? "تشخیص" : "Diagnostic work-up"}>
            <div className="space-y-2">
              {data.diagnostics.map((d, i) => (
                <div key={i} className="rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-[13px] font-semibold text-white">{d.test}</p>
                    {d.class && <span className="chip">{fa ? "کلاس" : "Class"} {d.class}</span>}
                  </div>
                  <p className="mt-1 text-[12px] leading-relaxed text-slate-400">{d.finding}</p>
                </div>
              ))}
            </div>
          </Section>

          <Section title={fa ? "درمان" : "Treatment"}>
            <div className="space-y-3">
              {data.treatment.map((t, i) => (
                <div key={i}>
                  <p className="text-[12px] font-semibold uppercase tracking-wider text-mint-400/90">{t.line}</p>
                  <ul className="mt-1.5 space-y-1">
                    {t.items.map((item) => (
                      <li key={item} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
                        <span className="text-slate-600">•</span>
                        {item}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}
            </div>
          </Section>

          {/* Dermatology deep dive — rendered only for the eight conditions that
              carry sourced content, so every other page is untouched. */}
          {deep && (
            <>
              <ConditionImages slug={slug ?? ""} />
              <ConditionDeepDive slug={slug ?? ""} />
            </>
          )}
        </div>

        <aside className="space-y-4">
          {binding && (
            <Link
              href={`/anatomy?disease=${slug}`}
              className="glass group block border-mint-400/20 bg-mint-400/[0.04] p-4 transition hover:border-mint-400/40 hover:bg-mint-400/[0.07]"
            >
              <div className="flex items-center gap-2">
                <IconHeart className="h-4 w-4 text-mint-400" />
                <h3 className="text-[13px] font-semibold text-mint-300">
                  {fa ? "دیدن روی قلب سه‌بعدی" : "See it on the 3D heart"}
                </h3>
                <IconArrow className="ms-auto h-3.5 w-3.5 text-mint-400/60 transition group-hover:translate-x-0.5" />
              </div>
              <p className="mt-2 text-[12px] leading-relaxed text-slate-400">
                {fa ? binding.rationale_fa : binding.rationale_en}
              </p>
              <div className="mt-2 flex flex-wrap gap-1">
                {binding.focus.map((f) => (
                  <span key={f} className="chip border-mint-400/20 text-[10px] text-mint-300/80">
                    {f}
                  </span>
                ))}
              </div>
            </Link>
          )}

          {outOfScope && (
            // Silence here reads as a bug. Say which model would be required.
            <div className="glass border-white/10 p-4">
              <div className="flex items-center gap-2">
                <IconHeart className="h-4 w-4 text-slate-500" />
                <h3 className="text-[13px] font-semibold text-slate-300">
                  {fa ? "خارج از محدودهٔ مدل قلب" : "Outside the heart model"}
                </h3>
              </div>
              <p className="mt-2 text-[12px] leading-relaxed text-slate-400">
                {fa ? outOfScope.reason_fa : outOfScope.reason_en}
              </p>
            </div>
          )}

          <div className="glass border-coral-500/20 bg-coral-500/[0.05] p-4">
            <div className="flex items-center gap-2">
              <IconAlert className="h-4 w-4 text-coral-400" />
              <h3 className="text-[13px] font-semibold text-coral-400">{fa ? "علائم هشدار" : "Red flags"}</h3>
            </div>
            <ul className="mt-2 space-y-1.5">
              {data.red_flags.map((r) => (
                <li key={r} className="text-[12px] leading-relaxed text-slate-300">{r}</li>
              ))}
            </ul>
          </div>

          {data.pearls.length > 0 && (
            <div className="glass p-4">
              <h3 className="text-[13px] font-semibold text-white">{fa ? "نکات بالینی" : "Clinical pearls"}</h3>
              <ul className="mt-2 space-y-1.5">
                {data.pearls.map((p) => (
                  <li key={p} className="text-[12px] leading-relaxed text-slate-400">{p}</li>
                ))}
              </ul>
            </div>
          )}

          <div className="glass p-4">
            <div className="flex items-center gap-2">
              <IconBook className="h-4 w-4 text-slate-400" />
              <h3 className="text-[13px] font-semibold text-white">{fa ? "گایدلاین‌ها" : "Guidelines"}</h3>
            </div>
            <ul className="mt-2 space-y-2">
              {data.guidelines.map((g) => (
                <li key={g.source} className="text-[12px] leading-relaxed text-slate-400">
                  <span className="font-medium text-slate-300">{g.source}</span> ({g.year})
                  <br />
                  {g.ref}
                </li>
              ))}
            </ul>
          </div>

          {data.related_drugs.length > 0 && (
            <div className="glass p-4">
              <div className="flex items-center gap-2">
                <IconPill className="h-4 w-4 text-slate-400" />
                <h3 className="text-[13px] font-semibold text-white">{fa ? "داروهای مرتبط" : "Related drugs"}</h3>
              </div>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {data.related_drugs.map((d) => (
                  <Link
                    key={d.slug}
                    href={`/drugs/${d.slug}`}
                    className="chip hover:border-mint-400/40 hover:text-mint-300"
                  >
                    {d.name}
                  </Link>
                ))}
              </div>
            </div>
          )}

          {data.prognosis && (
            <div className="glass p-4">
              <h3 className="text-[13px] font-semibold text-white">{fa ? "پیش‌آگهی" : "Prognosis"}</h3>
              <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">{data.prognosis}</p>
            </div>
          )}
        </aside>
      </div>
      <Disclaimer />
    </div>
  );
}
