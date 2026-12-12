"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { dermIntel, type Plant, type PlantSummary } from "@/lib/derm-intel-api";
import { GapBadge } from "@/components/DermIntel";

/**
 * Phytotherapy.
 *
 * The ordering in this file is the point of the page. Traditional use is rendered
 * in its own block, visually separated and labelled, from the evidence tiers.
 * Nothing merges the two. A plant with only a case report of harm and no trial
 * shows exactly that.
 */

const QUALITY_TONE: Record<string, string> = {
  systematic_review: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  human_trials: "border-teal-500/30 bg-teal-500/10 text-teal-300",
  review_without_trials: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  preclinical_only: "border-slate-500/30 bg-slate-500/10 text-slate-400",
  harm_primary: "border-rose-500/30 bg-rose-500/10 text-rose-300",
};

const QUALITY_LABEL: Record<string, { en: string; fa: string }> = {
  systematic_review: { en: "systematic review of trials", fa: "مرور نظام‌مند کارآزمایی" },
  human_trials: { en: "human trials", fa: "کارآزمایی انسانی" },
  review_without_trials: { en: "review, no trial rows", fa: "مرور بدون ردیف کارآزمایی" },
  preclinical_only: { en: "laboratory / animal only", fa: "فقط آزمایشگاهی/حیوانی" },
  harm_primary: { en: "harm signals primary", fa: "شواهد آسیب، اصلی" },
};

export default function PhytotherapyPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [list, setList] = useState<PlantSummary[] | null>(null);
  const [separation, setSeparation] = useState("");
  const [slug, setSlug] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    dermIntel
      .phytotherapy()
      .then((r) => {
        setList(r.items);
        setSeparation(r.separation_en);
        if (r.items.length) setSlug(r.items[0].slug);
      })
      .catch(() => setError(true));
  }, []);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "گیاه‌درمانی" : "Phytotherapy"}
        title={fa ? "داروهای گیاهی و شواهد" : "Herbal medicines & evidence"}
        description={
          fa
            ? "کاربرد سنتی، کارآزمایی، مرور نظام‌مند و گزارش آسیب هر یک در جای خود. کاربرد سنتی به‌عنوان اثربخشی اثبات‌شده ارائه نمی‌شود."
            : "Traditional use, trials, systematic reviews and harm reports each in their own place. Traditional use is never presented as proven efficacy."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "گیاه‌درمانی" : "Phytotherapy" }]}
      />

      {error && <ErrorBox message="Phytotherapy database failed to load." />}
      {separation && (
        <div className="mb-4 rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <p className="text-[10.5px] leading-relaxed text-slate-400">{separation}</p>
        </div>
      )}

      {!list && !error && <LoadingSkeleton rows={4} />}
      {list && list.length === 0 && (
        <EmptyState title={fa ? "پایگاه خالی است." : "The database is empty."} description="" />
      )}

      {list && list.length > 0 && (
        <div className="grid gap-4 lg:grid-cols-[240px_1fr]">
          <div className="space-y-1">
            {list.map((p) => (
              <button
                key={p.slug}
                type="button"
                onClick={() => setSlug(p.slug)}
                className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
                  slug === p.slug ? "border-white/25 bg-white/[0.07]" : "border-white/5 bg-white/[0.015] hover:border-white/15"
                }`}
              >
                <div className="truncate text-[11.5px] font-medium text-slate-100">
                  {fa && p.name_fa ? p.name_fa : p.name_en}
                </div>
                <div className="truncate text-[9.5px] italic text-slate-600">{p.name_latin}</div>
                <div className="mt-1 flex items-center gap-1">
                  <span className={`rounded border px-1 py-0.5 text-[8.5px] ${QUALITY_TONE[p.quality] ?? "border-white/10 text-slate-500"}`}>
                    {fa ? QUALITY_LABEL[p.quality]?.fa : QUALITY_LABEL[p.quality]?.en}
                  </span>
                </div>
                <div className="mt-0.5 text-[9px] text-slate-600">
                  {p.systematic_reviews} {fa ? "مرور" : "SR"} · {p.human_trials} {fa ? "کارآزمایی" : "trials"}
                  {p.acd_documented && <span className="text-rose-400"> · ACD</span>}
                </div>
              </button>
            ))}
          </div>
          {slug && <PlantDetail slug={slug} />}
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

function PlantDetail({ slug }: { slug: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [p, setP] = useState<Plant | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    setP(null);
    setError(false);
    dermIntel.plant(slug).then(setP).catch(() => setError(true));
  }, [slug]);

  if (error) return <ErrorBox message="Plant record failed to load." />;
  if (!p) return <LoadingSkeleton rows={4} />;

  return (
    <div className="min-w-0 space-y-2.5">
      <div className="glass p-4">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <div>
            <h2 className="font-display text-[16px] font-semibold text-white">{fa ? p.name_fa : p.name_en}</h2>
            <p className="text-[10.5px] italic text-slate-500">
              {p.name_latin} · {p.family}
            </p>
          </div>
          <span className={`rounded border px-2 py-0.5 text-[9.5px] ${QUALITY_TONE[p.quality] ?? "border-white/10 text-slate-400"}`}>
            {fa ? QUALITY_LABEL[p.quality]?.fa : QUALITY_LABEL[p.quality]?.en}
          </span>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-1.5">
          <span className="text-[9px] uppercase tracking-wider text-slate-600">
            {fa ? "مبنای شواهد انسانی" : "human evidence basis"}
          </span>
          <span
            className={`rounded border px-1.5 py-0.5 text-[9.5px] ${
              p.human_evidence_basis === "individual_trials"
                ? "border-emerald-500/30 text-emerald-300"
                : p.human_evidence_basis === "pooled_analysis_of_trials"
                  ? "border-teal-500/30 text-teal-300"
                  : "border-slate-500/30 text-slate-400"
            }`}
          >
            {p.human_evidence_basis === "individual_trials"
              ? fa ? "کارآزمایی‌های منفرد" : "individual trials"
              : p.human_evidence_basis === "pooled_analysis_of_trials"
                ? fa ? "فراتحلیل کارآزمایی‌ها" : "pooled analysis of trials"
                : fa ? "هیچ" : "none"}
          </span>
        </div>
        <p className="mt-2 rounded-md border border-white/5 bg-white/[0.015] p-2 text-[10.5px] leading-relaxed text-slate-400">
          {fa ? p.quality_reason_fa : p.quality_reason_en}
        </p>
      </div>

      {/* Traditional use, explicitly separated. */}
      <div className="rounded-lg border border-white/10 bg-white/[0.015] p-3">
        <div className="mb-1 flex items-center gap-1.5">
          <span className="text-[9px] uppercase tracking-wider text-slate-500">{fa ? "کاربرد سنتی" : "Traditional use"}</span>
          <span className="rounded border border-slate-600/40 px-1 py-0.5 text-[8.5px] text-slate-500">
            {fa ? "اثربخشی اثبات‌شده نیست" : "not proven efficacy"}
          </span>
        </div>
        <p className="text-[11px] leading-relaxed text-slate-400">{fa ? p.traditional_use_fa : p.traditional_use_en}</p>
      </div>

      {/* Evidence, tier by tier. */}
      <div className="glass p-4">
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          {fa ? "شواهد بر پایهٔ سطح" : "Evidence by tier"}
        </h3>
        <div className="space-y-2">
          {Object.entries(p.evidence_by_level).map(([level, bucket]) => (
            <div key={level}>
              <div className="mb-1 flex items-center gap-2">
                <span className="text-[10px] font-medium text-slate-400">
                  {fa ? bucket.label_fa : bucket.label_en}
                </span>
                <span className={`rounded px-1 py-0.5 text-[8.5px] ${bucket.present ? "bg-emerald-500/15 text-emerald-300" : "bg-white/5 text-slate-600"}`}>
                  {bucket.count}
                </span>
              </div>
              {bucket.items.map((it, i) => (
                <div key={i} className="mb-1 rounded-md border border-white/5 bg-white/[0.015] p-2">
                  <p className="text-[11px] leading-relaxed text-slate-300">{fa ? it.claim_fa : it.claim_en}</p>
                  <p className="mt-0.5 font-mono text-[9px] text-slate-600">
                    {it.year ? `${it.year} · ` : ""}
                    {it.citation}
                    {it.pmid ? ` · PMID ${it.pmid}` : ""}
                  </p>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>

      {p.human_evidence_absent && (
        <div className="rounded-lg border border-amber-500/25 bg-amber-500/[0.05] p-3">
          <GapBadge kind="not_covered" />
          <p className="mt-1 text-[10.5px] leading-relaxed text-amber-200/70">
            {fa
              ? "هیچ کارآزمایی انسانی برای این گیاه در پایگاه نیست. شواهد آزمایشگاهی و حیوانی، اثربخشی بالینی را اثبات نمی‌کنند."
              : "No human trial is recorded for this plant. Laboratory and animal findings do not establish clinical efficacy."}
          </p>
        </div>
      )}

      {/* Safety and harm */}
      <div className="glass p-4">
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          {fa ? "ایمنی و آسیب" : "Safety & harm"}
        </h3>
        <div className="space-y-2">
          {[
            ["adverse_effects", fa ? "عوارض" : "Adverse effects"],
            ["acd_risk", fa ? "خطر حساسیت تماسی" : "Contact allergy risk"],
            ["pregnancy", fa ? "بارداری" : "Pregnancy"],
            ["breastfeeding", fa ? "شیردهی" : "Breastfeeding"],
            ["contraindications", fa ? "موارد منع" : "Contraindications"],
          ].map(([key, label]) => {
            const en = p[`${key === "contraindications" ? "contradictions" : key}_en` as keyof Plant] as string | undefined;
            const faText = p[`${key === "contraindications" ? "contradictions" : key}_fa` as keyof Plant] as string | undefined;
            if (!en && !faText) return null;
            return (
              <div key={key}>
                <div className="text-[9.5px] uppercase tracking-wider text-slate-600">{label}</div>
                <p className="text-[11px] leading-relaxed text-slate-300">{fa ? faText : en}</p>
              </div>
            );
          })}
        </div>
        {p.case_reports_of_harm.length > 0 && (
          <div className="mt-3 rounded-md border border-rose-500/25 bg-rose-500/[0.06] p-2">
            <div className="mb-1 text-[9.5px] uppercase tracking-wider text-rose-300/80">
              {fa ? "گزارش‌های آسیب" : "Harm reports"} ({p.case_reports_of_harm.length})
            </div>
            {p.case_reports_of_harm.map((h, i) => (
              <p key={i} className="text-[10px] leading-relaxed text-rose-200/70">
                {String(fa ? h.text_fa : h.text_en)}
              </p>
            ))}
          </div>
        )}
      </div>

      <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
        <p className="text-[10.5px] leading-relaxed text-slate-500">{fa ? p.standing_fa : p.standing_en}</p>
      </div>
    </div>
  );
}
