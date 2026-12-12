"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { dermApi, type DermConditionSummary, type DermTreatment, type SourcedRow } from "@/lib/derm-api";
import { GapBadge, ValueOrGap } from "@/components/DermIntel";

/**
 * Treatment protocols by line of therapy.
 *
 * A group with zero rows is rendered as a named gap. That matters: an empty
 * "surgical" heading reads as "no surgery is used", when the truth is "no
 * surgical protocol has been sourced for this build".
 */

const GROUP_LABEL: Record<string, { en: string; fa: string; hint_en: string; hint_fa: string }> = {
  topical: { en: "Topical", fa: "موضعی", hint_en: "First-line for most eczemas", hint_fa: "خط اول بیشتر اگزماها" },
  systemic: { en: "Systemic", fa: "سیستمیک", hint_en: "After topical failure", hint_fa: "پس از شکست درمان موضعی" },
  biologic: { en: "Biologic", fa: "بیولوژیک", hint_en: "Targeted, moderate-to-severe", hint_fa: "هدفمند، متوسط تا شدید" },
  phototherapy: { en: "Phototherapy", fa: "نوردرمانی", hint_en: "UV-based", hint_fa: "بر پایهٔ UV" },
  surgical: { en: "Surgical", fa: "جراحی", hint_en: "Where a procedure applies", hint_fa: "جایی که اقدام جراحی کاربرد دارد" },
  non_pharmacological: {
    en: "Non-pharmacological",
    fa: "غیردارویی",
    hint_en: "Home care, emollients, avoidance",
    hint_fa: "مراقبت خانگی، امولینت، پرهیز",
  },
  other: { en: "Other", fa: "سایر", hint_en: "Unclassified by line", hint_fa: "طبقه‌بندی‌نشده بر حسب خط" },
};

export default function DermatologyTreatment() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [conditions, setConditions] = useState<DermConditionSummary[] | null>(null);
  const [active, setActive] = useState<string>("atopic-dermatitis");
  const [data, setData] = useState<DermTreatment | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    dermApi.conditions().then((r) => setConditions(r.items)).catch(() => setError(true));
  }, []);

  useEffect(() => {
    setData(null);
    dermApi
      .treatment(active)
      .then(setData)
      .catch(() => setError(true));
  }, [active]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "پروتکل درمان" : "Treatment protocols"}
        description={
          fa
            ? "ردیف‌ها بر حسب خط درمان گروه‌بندی شده‌اند و هر ردیف منبع و سال خود را نگه می‌دارد. خطی که در این نسخه منبع ندارد، به‌صورت شکاف نام‌برده می‌شود، نه حذف."
            : "Rows are grouped by line of therapy and each keeps its own source and year. A line with no sourced content in this build is named as a gap, not omitted."
        }
        breadcrumb={[
          { label: fa ? "خانه" : "Home", href: "/" },
          { label: fa ? "پوست" : "Dermatology", href: "/dermatology" },
          { label: fa ? "درمان" : "Treatment" },
        ]}
      />

      {error && <ErrorBox message={fa ? "بارگذاری درمان ناموفق بود." : "Treatment data failed to load."} />}

      <div className="mb-4 flex flex-wrap gap-1.5">
        {(conditions ?? []).map((c) => (
          <button
            key={c.slug}
            type="button"
            onClick={() => setActive(c.slug)}
            className={`rounded-md border px-2.5 py-1 text-[11.5px] transition ${
              active === c.slug
                ? "border-white/25 bg-white/10 text-white"
                : "border-white/10 text-slate-400 hover:border-white/20 hover:text-slate-200"
            }`}
          >
            {fa && c.name_fa ? c.name_fa : c.name_en}
          </button>
        ))}
      </div>

      {!data && !error && <LoadingSkeleton rows={4} />}

      {data && (
        <div className="space-y-3">
          {data.duration && (
            <div className="glass p-4">
              <div className="mb-1 text-[10.5px] font-semibold uppercase tracking-wider text-slate-500">
                {fa ? "سیر و مدت" : "Duration & course"}
              </div>
              <p className="text-[12.5px] leading-relaxed text-slate-300">
                {fa ? data.duration.text_fa : data.duration.text_en}
              </p>
              <p className="mt-1 font-mono text-[10px] text-slate-600">{data.duration.source}</p>
            </div>
          )}

          {Object.entries(data.groups).map(([key, rows]) => {
            const meta = GROUP_LABEL[key] ?? { en: key, fa: key, hint_en: "", hint_fa: "" };
            const empty = rows.length === 0;
            return (
              <div key={key} className={`glass p-4 ${empty ? "opacity-70" : ""}`}>
                <div className="mb-2 flex flex-wrap items-baseline justify-between gap-1">
                  <h3 className="font-display text-[13px] font-semibold text-white">
                    {fa ? meta.fa : meta.en}
                    <span className="ml-2 text-[10.5px] font-normal text-slate-600">{rows.length}</span>
                  </h3>
                  <span className="text-[10px] text-slate-600">{fa ? meta.hint_fa : meta.hint_en}</span>
                </div>

                {empty ? (
                  <GapBadge kind="not_covered" detail={`no sourced ${key} rows for ${active}`} />
                ) : (
                  <div className="space-y-2.5">
                    {rows.map((row, i) => (
                      <TreatmentRow key={`${key}-${i}`} row={row} />
                    ))}
                  </div>
                )}
              </div>
            );
          })}

          <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
            <p className="text-[11px] leading-relaxed text-slate-500">
              {fa ? data.evidence_policy_fa : data.evidence_policy_en}
            </p>
          </div>
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

function TreatmentRow({ row }: { row: SourcedRow }) {
  const { lang } = useLang();
  const fa = lang === "fa";

  // A row explicitly marked unverified is a declared gap, not a statement.
  if (row.verified === false) {
    return (
      <div className="rounded-md border border-white/5 bg-white/[0.015] p-2.5">
        <div className="mb-1 flex items-center gap-2">
          <span className="text-[12px] font-medium text-slate-300">{fa ? row.line_fa : row.line_en}</span>
          <GapBadge kind="declared_gap" />
        </div>
        {(row.caveat_en || row.caveat_fa) && (
          <p className="text-[10.5px] text-slate-500">{fa ? row.caveat_fa : row.caveat_en}</p>
        )}
      </div>
    );
  }

  return (
    <div className="rounded-md border border-white/5 bg-white/[0.015] p-2.5">
      <div className="mb-1 flex flex-wrap items-baseline justify-between gap-1.5">
        <span className="text-[12px] font-medium text-slate-100">{fa ? row.line_fa : row.line_en}</span>
        <span className="flex items-center gap-1.5">
          {row.year && (
            <span className="rounded bg-white/5 px-1 py-0.5 font-mono text-[9.5px] text-slate-400">{row.year}</span>
          )}
          {row.source ? (
            row.source_url ? (
              <a
                href={row.source_url}
                target="_blank"
                rel="noopener noreferrer"
                className="font-mono text-[9.5px] text-slate-500 underline-offset-2 hover:text-slate-300 hover:underline"
              >
                {row.source}
              </a>
            ) : (
              <span className="font-mono text-[9.5px] text-slate-500">{row.source}</span>
            )
          ) : (
            <GapBadge kind="declared_gap" detail="row has no source" />
          )}
        </span>
      </div>
      <div className="text-[12px] leading-relaxed text-slate-300">
        <ValueOrGap value={fa ? row.detail_fa : row.detail_en} />
      </div>
      {(row.caveat_en || row.caveat_fa) && (
        <p className="mt-1 text-[10.5px] leading-snug text-amber-400/70">{fa ? row.caveat_fa : row.caveat_en}</p>
      )}
    </div>
  );
}
