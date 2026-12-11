"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { LoadingSkeleton } from "@/components/design";
import { dermIntel, type LabInterpretation, type LabSummary, type LabTest } from "@/lib/derm-intel-api";
import { GapBadge, ValueOrGap } from "@/components/DermIntel";

/**
 * Laboratory decision engine.
 *
 * The four result branches are equal-weight buttons, and negative is not styled
 * as "good". A green negative would imply exclusion, which is the exact error
 * the specification forbids. Every branch shows what it leaves open.
 */

const RESULTS = [
  { id: "positive", en: "Positive", fa: "مثبت", tone: "border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/10" },
  { id: "negative", en: "Negative", fa: "منفی", tone: "border-slate-400/30 text-slate-300 hover:bg-white/5" },
  { id: "equivocal", en: "Equivocal", fa: "مبهم", tone: "border-amber-500/30 text-amber-300 hover:bg-amber-500/10" },
  { id: "unsuccessful_sample", en: "Inadequate sample", fa: "نمونهٔ ناکافی", tone: "border-rose-500/30 text-rose-300 hover:bg-rose-500/10" },
] as const;

export default function LabsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [tests, setTests] = useState<LabSummary[] | null>(null);
  const [principle, setPrinciple] = useState("");
  const [slug, setSlug] = useState<string | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    dermIntel
      .labs()
      .then((r) => {
        setTests(r.items);
        setPrinciple(r.principle_en);
        if (r.items.length) setSlug(r.items[0].slug);
      })
      .catch(() => setError(true));
  }, []);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "آزمایشگاه و تشخیص" : "Laboratory & diagnostics"}
        title={fa ? "موتور تصمیم آزمایش" : "Laboratory decision engine"}
        description={
          fa
            ? "برای هر آزمون: اندیکاسیون، نمونه‌گیری، حساسیت و ویژگی، تفسیر و گام بعدی. نتیجهٔ منفی هرگز به‌تنهایی یک بیماری را رد نمی‌کند."
            : "For each test: indication, collection, sensitivity and specificity, interpretation, next step. A negative result never excludes a disease on its own."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "آزمایشگاه" : "Labs" }]}
      />

      {error && <ErrorBox message="Laboratory catalogue failed to load." />}
      {principle && (
        <div className="mb-4 rounded-lg border border-amber-500/20 bg-amber-500/[0.04] p-3">
          <p className="text-[10.5px] leading-relaxed text-amber-200/70">{principle}</p>
        </div>
      )}

      {!tests && !error && <LoadingSkeleton rows={4} />}

      {tests && slug && (
        <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
          <div className="space-y-1">
            {tests.map((t) => (
              <button
                key={t.slug}
                type="button"
                onClick={() => setSlug(t.slug)}
                className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
                  slug === t.slug ? "border-white/25 bg-white/[0.07]" : "border-white/5 bg-white/[0.015] hover:border-white/15"
                }`}
              >
                <div className="text-[11.5px] font-medium text-slate-100">{fa ? t.name_fa : t.name_en}</div>
                <div className="text-[9px] text-slate-600">
                  {t.category.replace(/_/g, " ")} · {t.turnaround}
                </div>
                {!t.performance_known && <div className="mt-0.5 text-[8.5px] text-amber-500">◐ {fa ? "بدون عملکرد منتشرشده" : "no published performance"}</div>}
              </button>
            ))}
          </div>
          <TestDetail slug={slug} />
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

function TestDetail({ slug }: { slug: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [t, setT] = useState<LabTest | null>(null);
  const [result, setResult] = useState<string | null>(null);
  const [interp, setInterp] = useState<LabInterpretation | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    setT(null);
    setResult(null);
    setInterp(null);
    setError(false);
    dermIntel.labTest(slug).then(setT).catch(() => setError(true));
  }, [slug]);

  useEffect(() => {
    if (!result) return;
    setInterp(null);
    dermIntel.interpretLab(slug, result).then(setInterp).catch(() => setInterp(null));
  }, [result, slug]);

  if (error) return <ErrorBox message="Test record failed to load." />;
  if (!t) return <LoadingSkeleton rows={4} />;

  return (
    <div className="min-w-0 space-y-2.5">
      <div className="glass p-4">
        <h2 className="font-display text-[15px] font-semibold text-white">{fa ? t.name_fa : t.name_en}</h2>
        <p className="mt-1 text-[11px] leading-relaxed text-slate-300">{fa ? t.indication_fa : t.indication_en}</p>
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          {[
            [fa ? "چه زمانی" : "When to order", fa ? t.when_to_order_fa : t.when_to_order_en],
            [fa ? "نمونه" : "Sample", fa ? t.sample_fa : t.sample_en],
            [fa ? "آماده‌سازی" : "Preparation", fa ? t.preparation_fa : t.preparation_en],
            [fa ? "زمان پاسخ" : "Turnaround", t.turnaround],
          ].map(([label, value]) => (
            <div key={String(label)}>
              <div className="text-[9px] uppercase tracking-wider text-slate-600">{label}</div>
              <p className="text-[10.5px] leading-relaxed text-slate-400">{String(value)}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Performance: declared unknown where it is unknown. */}
      <div className="glass p-4">
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          {fa ? "حساسیت و ویژگی" : "Sensitivity & specificity"}
        </h3>
        {t.performance_known ? (
          <p className="text-[11px] text-slate-300">{JSON.stringify(t.performance)}</p>
        ) : (
          <>
            <GapBadge kind="declared_gap" />
            <p className="mt-1.5 text-[10.5px] leading-relaxed text-slate-400">{fa ? t.performance_note_fa : t.performance_note_en}</p>
          </>
        )}
      </div>

      {/* Branches */}
      <div className="glass p-4">
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          {fa ? "شاخهٔ نتیجه" : "Result branch"}
        </h3>
        <div className="mb-2 flex flex-wrap gap-1.5">
          {RESULTS.map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => setResult(r.id)}
              className={`rounded-md border px-2.5 py-1 text-[11px] transition ${r.tone} ${
                result === r.id ? "ring-1 ring-white/30" : ""
              }`}
            >
              {fa ? r.fa : r.en}
            </button>
          ))}
        </div>

        {interp && (
          <div className="space-y-2">
            <div className="rounded-md border border-white/5 bg-white/[0.015] p-2.5">
              <p className="text-[11.5px] leading-relaxed text-slate-200">{fa ? interp.reading_fa : interp.reading_en}</p>
              {interp.weakened_by.length > 0 && (
                <p className="mt-1 text-[10px] text-slate-500">
                  {fa ? "ضعیف‌شده توسط:" : "weakened by:"} {interp.weakened_by.join(", ")}
                </p>
              )}
            </div>
            {interp.does_not_exclude.length > 0 && (
              <div className="rounded-md border border-amber-500/25 bg-amber-500/[0.05] p-2.5">
                <div className="mb-1 text-[9.5px] uppercase tracking-wider text-amber-300/80">
                  {fa ? "این نتیجه به‌تنهایی رد نمی‌کند" : "This result does not exclude"}
                </div>
                {interp.does_not_exclude.map((d, i) => (
                  <p key={i} className="text-[10.5px] leading-relaxed text-amber-200/70">
                    {fa ? d.fa : d.en}
                  </p>
                ))}
              </div>
            )}
            <div className="rounded-md border border-white/5 bg-white/[0.015] p-2.5">
              <div className="mb-1 text-[9.5px] uppercase tracking-wider text-slate-600">
                {fa ? "گام بعدی" : "Next step"}
              </div>
              <p className="text-[11px] leading-relaxed text-slate-300">{fa ? interp.next_step.next_fa : interp.next_step.next_en}</p>
              {interp.next_step.because_en && (
                <p className="mt-1 text-[9.5px] italic text-slate-600">
                  {fa ? interp.next_step.because_fa : interp.next_step.because_en}
                </p>
              )}
            </div>
          </div>
        )}
        {!interp && result && <LoadingSkeleton rows={2} />}
        {!result && (
          <p className="text-[10.5px] text-slate-500">
            {fa ? "یک شاخه را انتخاب کنید تا مسیر بعدی نمایش داده شود." : "Choose a branch to see where it leads."}
          </p>
        )}
      </div>

      <div className="glass p-3">
        <h3 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
          {fa ? "محدودیت‌های نتیجه" : "Result limitations"}
        </h3>
        <div className="grid gap-1.5 sm:grid-cols-2">
          {[
            [fa ? "مثبت کاذب" : "False positive", t.false_positive_en],
            [fa ? "منفی کاذب" : "False negative", t.false_negative_en],
            [fa ? "نمونهٔ نامعتبر" : "Invalid sample", t.invalid_sample_en],
          ].map(([label, value]) => (
            <div key={String(label)}>
              <div className="text-[9px] uppercase tracking-wider text-slate-600">{label}</div>
              <p className="text-[10.5px] leading-relaxed text-slate-400">{String(value)}</p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
