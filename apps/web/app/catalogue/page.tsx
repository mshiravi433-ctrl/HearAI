"use client";

/**
 * The catalogue browser: all of ICD-10 and all of ATC, in one page.
 *
 * The page exists because the product is no longer a cardiology app with a few
 * extra conditions — it is an entry point to medicine, and an entry point has to
 * let somebody look up something that is not one of the nineteen written pages.
 *
 * The visual rule that matters: a `catalogue` row is rendered differently from a
 * `curated` row. Not subtly — the curated rows carry a link and a name, the
 * catalogue rows carry a code and a title and say "index only". A reader must be
 * able to tell, at a glance, whether they are looking at a write-up or an entry
 * in an index, because only one of them can be read for advice.
 */

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { AtcDrug, CatalogueSummary, IcdChapter, IcdCode } from "@/lib/types";
import { PageHeader, ErrorBox } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconArrow, IconBook, IconPill, IconSearch } from "@/components/Icons";

type Tab = "diseases" | "drugs";

export default function CataloguePage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [tab, setTab] = useState<Tab>("diseases");
  const [summary, setSummary] = useState<CatalogueSummary | null>(null);
  const [chapters, setChapters] = useState<IcdChapter[]>([]);
  const [codes, setCodes] = useState<IcdCode[]>([]);
  const [codeTotal, setCodeTotal] = useState(0);
  const [drugs, setDrugs] = useState<AtcDrug[]>([]);
  const [drugTotal, setDrugTotal] = useState(0);
  const [q, setQ] = useState("");
  const [chapter, setChapter] = useState("");
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    api
      .catalogue()
      .then(setSummary)
      .catch(() => setState("error"));
    api
      .icd10Chapters()
      .then((r) => setChapters(r.chapters))
      .catch(() => undefined);
  }, []);

  // Debounced so that typing a code does not issue twelve requests.
  useEffect(() => {
    let cancelled = false;
    const t = setTimeout(() => {
      if (tab === "diseases") {
        api
          .icd10Codes({ q: q || undefined, chapter: chapter || undefined, limit: 60 })
          .then((r) => {
            if (cancelled) return;
            setCodes(r.items);
            setCodeTotal(r.total);
            setState("ready");
          })
          .catch(() => !cancelled && setState("error"));
      } else {
        api
          .atcDrugs({ q: q || undefined, limit: 60 })
          .then((r) => {
            if (cancelled) return;
            setDrugs(r.items);
            setDrugTotal(r.total);
            setState("ready");
          })
          .catch(() => !cancelled && setState("error"));
      }
    }, 250);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [tab, q, chapter]);

  const note = useMemo(() => {
    if (!summary) return "";
    return fa ? summary.depth_note_fa : summary.depth_note_en;
  }, [summary, fa]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "نمایهٔ کامل پزشکی" : "Medical catalogue" },
        ]}
        eyebrow={fa ? "نمایهٔ کامل" : "Complete index"}
        title={fa ? "کل پزشکی، قابل جست‌وجو" : "The whole of medicine, searchable"}
        description={
          fa
            ? "همهٔ کدهای ICD-10 و همهٔ مواد ATC. هر ردیف می‌گوید نمایه است یا پروندهٔ نوشته‌شده دارد."
            : "Every ICD-10 code and every ATC substance. Each row says whether it is an index entry or has a written record behind it."
        }
      />

      {summary && (
        <>
          <section className="glass mb-3 grid grid-cols-2 gap-3 p-4 sm:grid-cols-4">
            <Stat label={fa ? "کد بیماری" : "Disease codes"} value={summary.diseases.codes} />
            <Stat label={fa ? "با عنوان فارسی" : "With Persian title"} value={summary.diseases.persian_titles} />
            <Stat label={fa ? "مادهٔ دارویی" : "Drug substances"} value={summary.drugs.substances} />
            <Stat
              label={fa ? "نام تجاری ایرانی" : "Iranian brands"}
              value={summary.drugs.iran_brands.brands_listed}
            />
          </section>
          <div className="glass mb-4 p-3">
            <p className="text-[11.5px] leading-relaxed text-slate-400">
              {fa ? summary.drugs.iran_brands.coverage.note_fa : summary.drugs.iran_brands.coverage.note_en}
            </p>
            <p className="mt-1 text-[10.5px] text-slate-500">
              {fa
                ? `${summary.drugs.iran_brands.atc5_covered.toLocaleString()} ماده، نام تجاری ایرانی ثبت‌شده دارد.`
                : `${summary.drugs.iran_brands.atc5_covered.toLocaleString()} substances have a registered Iranian trade name.`}
            </p>
          </div>
        </>
      )}

      {note && (
        <div className="glass mb-4 border-amberish-400/25 bg-amberish-400/[0.05] p-3">
          <p className="text-[12px] leading-relaxed text-amberish-200/90">{note}</p>
        </div>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-2">
        <button
          onClick={() => setTab("diseases")}
          className={`chip ${tab === "diseases" ? "border-accent/50 bg-accent/10 text-accent-soft" : ""}`}
        >
          <IconBook className="me-1 h-3.5 w-3.5" />
          {fa ? "بیماری‌ها (ICD-10)" : "Diseases (ICD-10)"}
        </button>
        <button
          onClick={() => setTab("drugs")}
          className={`chip ${tab === "drugs" ? "border-accent/50 bg-accent/10 text-accent-soft" : ""}`}
        >
          <IconPill className="me-1 h-3.5 w-3.5" />
          {fa ? "داروها (ATC)" : "Drugs (ATC)"}
        </button>

        <div className="relative ms-auto w-full sm:w-72">
          <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={
              tab === "diseases"
                ? fa ? "جست‌وجوی کد یا نام…" : "Search a code or name…"
                : fa ? "جست‌وجوی ماده یا کد ATC…" : "Search a substance or ATC code…"
            }
            className="input w-full !py-2 ps-9 text-[13px]"
            aria-label={fa ? "جست‌وجو در نمایه" : "Search the catalogue"}
          />
        </div>

        {tab === "diseases" && (
          <select
            value={chapter}
            onChange={(e) => setChapter(e.target.value)}
            className="input !py-2 text-[12px]"
            aria-label={fa ? "فصل" : "Chapter"}
          >
            <option value="">{fa ? "همهٔ فصل‌ها" : "All chapters"}</option>
            {chapters.map((c) => (
              <option key={c.roman} value={c.roman}>
                {c.roman} — {c.title.slice(0, 44)}
              </option>
            ))}
          </select>
        )}
      </div>

      {state === "error" && <ErrorBox message={fa ? "نمایه بارگذاری نشد." : "The catalogue did not load."} />}
      {state === "loading" && <LoadingSkeleton rows={6} />}

      {state === "ready" && tab === "diseases" && (
        <>
          <p className="mb-2 text-[11px] text-slate-500">
            {codeTotal.toLocaleString()} {fa ? "کد" : "codes"}
            {codeTotal > codes.length && (
              <> · {fa ? `نمایش ${codes.length}` : `showing ${codes.length}`}</>
            )}
          </p>
          {codes.length === 0 ? (
            <EmptyState
              title={fa ? "کدی پیدا نشد." : "No code matches."}
              description={
                fa
                  ? "کد یا بخشی از نام را امتحان کنید. نمایه فقط عنوان رسمی را دارد."
                  : "Try a code or part of a title. The index holds official titles only."
              }
            />
          ) : (
            <div className="grid gap-2">
              {codes.map((c) => (
                <Link
                  key={c.code}
                  href={`/catalogue/icd10/${encodeURIComponent(c.code)}`}
                  className="glass card-hover flex items-center gap-3 p-3"
                >
                  <code className="shrink-0 rounded-md border border-white/10 bg-white/5 px-2 py-1 font-mono text-[11.5px] text-accent-soft">
                    {c.code}
                  </code>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] text-fg-strong">
                      {fa ? c.curated_name_fa ?? c.title_fa ?? c.title : c.title}
                    </span>
                    {c.depth === "curated" ? (
                      <span className="mt-0.5 inline-flex items-center gap-1 text-[10.5px] font-medium text-mint-400">
                        {fa ? "پروندهٔ نوشته‌شده" : "written record"}
                        <IconArrow className="h-3 w-3" />
                      </span>
                    ) : (
                      <span className="mt-0.5 block text-[10.5px] text-slate-500">
                        {fa ? "فقط نمایه — کد و عنوان" : "index only — code and title"}
                      </span>
                    )}
                  </span>
                </Link>
              ))}
            </div>
          )}
        </>
      )}

      {state === "ready" && tab === "drugs" && (
        <>
          <p className="mb-2 text-[11px] text-slate-500">
            {drugTotal.toLocaleString()} {fa ? "مادهٔ دارویی" : "substances"}
            {drugTotal > drugs.length && <> · {fa ? `نمایش ${drugs.length}` : `showing ${drugs.length}`}</>}
          </p>
          {drugs.length === 0 ? (
            <EmptyState
              title={fa ? "دارویی پیدا نشد." : "No substance matches."}
              description={
                fa
                  ? "نام ژنریک یا کد ATC را امتحان کنید."
                  : "Try a generic name or an ATC code."
              }
            />
          ) : (
            <div className="grid gap-2">
              {drugs.map((d) => (
                <Link
                  key={d.atc5}
                  href={`/catalogue/atc/${encodeURIComponent(d.atc5)}`}
                  className="glass card-hover flex items-center gap-3 p-3"
                >
                  <code className="shrink-0 rounded-md border border-white/10 bg-white/5 px-2 py-1 font-mono text-[11.5px] text-teal-300">
                    {d.atc5}
                  </code>
                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[13px] capitalize text-fg-strong">
                      {fa && d.name_fa ? d.name_fa : d.names.join(", ")}
                    </span>
                    <span className="mt-0.5 block truncate text-[10.5px] text-slate-500">
                      {d.atc4_name}
                      {d.ddd ? ` · DDD ${d.ddd}${d.ddd_unit ?? ""}` : ""}
                      {d.iran_brands ? ` · ${d.iran_brands} ${fa ? "نام تجاری ایرانی" : "Iranian brands"}` : ""}
                    </span>
                  </span>
                  {d.depth === "curated" && (
                    <span className="shrink-0 text-[10.5px] font-medium text-mint-400">
                      {fa ? "پرونده" : "record"}
                    </span>
                  )}
                </Link>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <div className="font-display text-xl font-semibold text-white">{value.toLocaleString()}</div>
      <div className="mt-0.5 text-[10.5px] uppercase tracking-wide text-slate-500">{label}</div>
    </div>
  );
}
