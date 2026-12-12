"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { IconSearch } from "@/components/Icons";

/**
 * Universal search.
 *
 * Every group is rendered even when it is empty, and each says how many it
 * matched. Hiding empty groups would make "no medication matched" look identical
 * to "medications are not searchable", which is a materially different claim.
 */

type Item = Record<string, unknown> & {
  name_en?: string;
  name_fa?: string;
  code?: string;
  title_en?: string;
  href?: string;
  summary_en?: string;
  summary_fa?: string;
  drug_class_en?: string;
  name_latin?: string;
  evidence_basis?: string;
  completeness?: number;
};

type Group = {
  label_en: string;
  label_fa: string;
  href: string;
  items: Item[];
  count: number;
};

type Payload = {
  query: string;
  total: number;
  groups: Record<string, Group>;
  empty_groups: string[];
  note_en: string;
  note_fa: string;
  icd_persian_coverage: {
    codes_with_persian_title: number;
    codes_total: number;
    note_en: string;
    note_fa: string;
  };
};

const EXAMPLES = ["psoriasis", "L20", "itch", "methotrexate", "tinea", "chamomile", "پسوریازیس", "اگزما"];

export default function SearchPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [q, setQ] = useState("");
  const [data, setData] = useState<Payload | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const seq = useRef(0);

  const run = useCallback(async (term: string) => {
    const value = term.trim();
    if (value.length < 2) {
      setData(null);
      setError("");
      return;
    }
    const mine = ++seq.current;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`/api/v1/dermatology/search?q=${encodeURIComponent(value)}&limit=8`, {
        cache: "no-store",
      });
      if (res.status === 503) {
        setError(fa ? "پایگاه دانش در دسترس نیست؛ نتیجهٔ خالی به‌معنای «چیزی پیدا نشد» نیست." : "The knowledge base is unavailable. An empty result here does not mean nothing matched.");
        setData(null);
        return;
      }
      const payload = (await res.json()) as Payload;
      // Ignore a stale response that raced a newer keystroke.
      if (mine === seq.current) setData(payload);
    } catch {
      if (mine === seq.current) setError(fa ? "جست‌وجو ناموفق بود." : "The search failed.");
    } finally {
      if (mine === seq.current) setBusy(false);
    }
  }, [fa]);

  // Debounce typing so a fast typist does not fire a request per character.
  useEffect(() => {
    const t = setTimeout(() => run(q), 250);
    return () => clearTimeout(t);
  }, [q, run]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "جست‌وجوی همگانی" : "Universal search"}
        title={fa ? "جست‌وجو در همهٔ ماژول‌ها" : "Search every module"}
        description={
          fa
            ? "بیماری، دارو، نشانه، مورفولوژی، کد ICD و تصویر — در یک جست‌وجو، گروه‌بندی‌شده بر پایهٔ ماژول."
            : "Disease, medication, symptom, morphology, ICD code and image — in one search, grouped by module."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "جست‌وجو" : "Search" }]}
      />

      <div className="relative mb-3">
        <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          autoFocus
          placeholder={fa ? "نام بیماری، دارو، نشانه، کد ICD…" : "disease, drug, symptom, ICD code…"}
          className="w-full rounded-lg border border-white/12 bg-white/[0.03] py-2.5 pl-10 pr-3 text-[13px] text-slate-100 placeholder:text-slate-600 focus:border-white/30 focus:outline-none"
        />
        {busy && <span className="absolute right-3 top-1/2 -translate-y-1/2 font-mono text-[9px] text-slate-600">…</span>}
      </div>

      <div className="mb-4 flex flex-wrap gap-1">
        {EXAMPLES.map((e) => (
          <button
            key={e}
            type="button"
            onClick={() => setQ(e)}
            className="rounded border border-white/10 px-1.5 py-0.5 text-[10px] text-slate-500 transition hover:border-white/25 hover:text-slate-300"
          >
            {e}
          </button>
        ))}
      </div>

      {error && <ErrorBox message={error} />}

      {data && (
        <>
          <p className="mb-3 font-mono text-[10px] text-slate-500">
            {data.total} {fa ? "نتیجه برای" : "results for"} “{data.query}”
          </p>

          <div className="space-y-3">
            {Object.entries(data.groups).map(([key, group]) => (
              <div key={key} className={`rounded-lg border p-3 ${group.count ? "border-white/8 bg-white/[0.02]" : "border-white/5 bg-white/[0.008]"}`}>
                <div className="mb-1.5 flex items-baseline justify-between gap-2">
                  <h3 className={`text-[11px] font-semibold uppercase tracking-wider ${group.count ? "text-slate-400" : "text-slate-600"}`}>
                    {fa ? group.label_fa : group.label_en}
                  </h3>
                  <span className={`font-mono text-[9.5px] ${group.count ? "text-slate-500" : "text-slate-700"}`}>
                    {group.count}
                  </span>
                </div>

                {group.count === 0 ? (
                  <p className="text-[10px] italic text-slate-600">
                    {fa ? "هیچ نتیجه‌ای در این ماژول." : "no match in this module"}
                  </p>
                ) : (
                  <div className="space-y-1">
                    {group.items.map((item, i) => {
                      const title = (fa && item.name_fa ? item.name_fa : item.name_en ?? item.title_en ?? item.code ?? "—") as string;
                      const sub = item.summary_en && !fa ? item.summary_en : item.summary_fa && fa ? item.summary_fa : item.drug_class_en ?? item.name_latin ?? null;
                      return (
                        <Link
                          key={`${key}-${i}`}
                          href={(item.href as string) ?? group.href}
                          className="block rounded-md border border-white/5 bg-white/[0.015] px-2.5 py-1.5 transition hover:border-white/20 hover:bg-white/[0.04]"
                        >
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="truncate text-[11.5px] text-slate-200">{title}</span>
                            <span className="flex shrink-0 items-center gap-1.5 font-mono text-[8.5px] text-slate-600">
                              {item.code && <span>{item.code as string}</span>}
                              {typeof item.completeness === "number" && <span>{item.completeness}%</span>}
                            </span>
                          </div>
                          {sub && <p className="mt-0.5 line-clamp-1 text-[9.5px] text-slate-500">{String(sub)}</p>}
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </div>

          <div className="mt-3 space-y-2 rounded-lg border border-white/10 bg-white/[0.02] p-3">
            <p className="text-[10px] leading-relaxed text-slate-500">{fa ? data.note_fa : data.note_en}</p>
            {data.groups.icd10?.count > 0 && (
              <p className="text-[9.5px] leading-relaxed text-slate-600">
                {fa ? data.icd_persian_coverage.note_fa : data.icd_persian_coverage.note_en}
                <span className="ml-1 font-mono">
                  ({data.icd_persian_coverage.codes_with_persian_title}/{data.icd_persian_coverage.codes_total})
                </span>
              </p>
            )}
          </div>
        </>
      )}

      {!data && !error && !busy && (
        <div className="glass p-6 text-center">
          <p className="text-[11.5px] text-slate-500">
            {fa ? "دست‌کم دو نویسه بنویسید." : "Type at least two characters."}
          </p>
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
