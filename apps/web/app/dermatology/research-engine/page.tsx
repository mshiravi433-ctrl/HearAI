"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";

/**
 * Research engine — eight evidence domains.
 *
 * When retrieval fails the page says *why* in words: an unreachable source is
 * not an empty evidence base. Rendering an empty list with no explanation is the
 * single most misleading thing this page could do, so the failure state is a
 * full-width statement and the result area stays hidden until a search succeeds.
 */

type Domain = { id: string; en: string; fa: string; query_hint_en: string; query_hint_fa: string; what_en: string; what_fa: string };
type DateOpt = { id: string; en: string; fa: string };
type DesignOpt = { id: string; en: string; fa: string };

type Paper = {
  pmid: string | null;
  doi: string | null;
  title: string;
  authors: string | null;
  journal: string | null;
  year: string | null;
  designs: string[];
  is_open_access: boolean;
  cited_by: number | null;
  abstract: string | null;
  url: string | null;
};

type Result = {
  ok: boolean;
  subject: string;
  domain: string;
  domain_label_en?: string;
  domain_label_fa?: string;
  query: string;
  papers: Paper[];
  count: number;
  hit_count_total?: number | null;
  transport: string;
  kind?: string;
  error?: string;
  message_en?: string;
  message_fa?: string;
  completeness_en?: string;
  completeness_fa?: string;
  reading_en?: string;
  reading_fa?: string;
  standing_en?: string;
  standing_fa?: string;
  dropped_by_filter?: Record<string, number>;
};

export default function ResearchEnginePage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [domains, setDomains] = useState<Domain[]>([]);
  const [dates, setDates] = useState<DateOpt[]>([]);
  const [designs, setDesigns] = useState<DesignOpt[]>([]);
  const [domain, setDomain] = useState("efficacy");
  const [since, setSince] = useState("any");
  const [picked, setPicked] = useState<string[]>([]);
  const [openAccess, setOpenAccess] = useState(false);
  const [subject, setSubject] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/v1/dermatology/research/domains", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        setDomains(d.domains ?? []);
        setDates(d.dates ?? []);
        setDesigns(d.designs ?? []);
      })
      .catch(() => setError(fa ? "بارگذاری دامنه‌ها ناموفق بود." : "Could not load the domain list."));
  }, [fa]);

  async function run() {
    if (subject.trim().length < 2) return;
    setBusy(true);
    setError("");
    const params = new URLSearchParams({
      subject: subject.trim(),
      domain,
      since,
      page_size: "15",
    });
    if (picked.length) params.set("design", picked.join(","));
    if (openAccess) params.set("open_access_only", "true");
    try {
      const res = await fetch(`/api/v1/dermatology/research/search?${params}`, { cache: "no-store" });
      setResult(await res.json());
    } catch {
      setError(fa ? "جست‌وجو ناموفق بود." : "The search request failed.");
    } finally {
      setBusy(false);
    }
  }

  const toggle = (id: string) =>
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));

  const current = domains.find((d) => d.id === domain);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "پژوهش" : "Research"}
        title={fa ? "موتور پژوهش، هشت دامنه" : "Research engine, eight domains"}
        description={
          fa
            ? "بازیابی شواهد در هشت دامنه با فیلتر تاریخ، طراحی، دسترسی و جمعیت. پژوهش بازیابی‌شده جایگزین راهنمای بالینی نمی‌شود."
            : "Evidence retrieval across eight domains with date, design, access and population filters. Retrieved research does not replace a guideline."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "پژوهش" : "Research" }]}
      />

      {error && <ErrorBox message={error} />}

      {/* The eight domains, each explaining what it does and does not answer. */}
      <div className="mb-4 grid gap-1.5 sm:grid-cols-2 lg:grid-cols-4">
        {domains.map((d) => (
          <button
            key={d.id}
            type="button"
            onClick={() => setDomain(d.id)}
            className={`rounded-md border p-2 text-left transition ${
              domain === d.id ? "border-white/25 bg-white/[0.07]" : "border-white/5 bg-white/[0.015] hover:border-white/15"
            }`}
          >
            <div className="text-[11px] font-medium text-slate-200">{fa ? d.fa : d.en}</div>
            <div className="mt-0.5 text-[9.5px] leading-relaxed text-slate-500">{fa ? d.what_fa : d.what_en}</div>
          </button>
        ))}
      </div>

      <div className="glass mb-4 space-y-2.5 p-4">
        <div className="flex flex-wrap gap-1.5">
          <input
            value={subject}
            onChange={(e) => setSubject(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run()}
            placeholder={fa ? "نام بیماری، دارو یا نام لاتین گیاه" : "disease, drug, or Latin binomial"}
            className="min-w-[240px] flex-1 rounded-md border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-[12px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
          />
          <button
            type="button"
            onClick={run}
            disabled={busy || subject.trim().length < 2}
            className="rounded-md border border-white/20 px-3 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
          >
            {busy ? "…" : fa ? "جست‌وجو" : "Search"}
          </button>
        </div>

        {current && (
          <p className="text-[9.5px] italic text-slate-600">
            {fa ? "پرسش این دامنه:" : "this domain asks:"} {fa ? current.query_hint_fa : current.query_hint_en}
          </p>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-1.5">
            <span className="text-[9.5px] uppercase tracking-wider text-slate-600">{fa ? "تاریخ" : "date"}</span>
            {dates.map((d) => (
              <button
                key={d.id}
                type="button"
                onClick={() => setSince(d.id)}
                className={`rounded border px-1.5 py-0.5 text-[10px] transition ${
                  since === d.id ? "border-white/30 bg-white/10 text-slate-100" : "border-white/10 text-slate-500 hover:border-white/20"
                }`}
              >
                {fa ? d.fa : d.en}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={() => setOpenAccess(!openAccess)}
            className={`rounded border px-1.5 py-0.5 text-[10px] transition ${
              openAccess ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300" : "border-white/10 text-slate-500 hover:border-white/20"
            }`}
          >
            {fa ? "فقط دسترسی آزاد" : "open access only"}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-1">
          <span className="mr-1 text-[9.5px] uppercase tracking-wider text-slate-600">{fa ? "طراحی" : "design"}</span>
          {designs.map((d) => (
            <button
              key={d.id}
              type="button"
              onClick={() => toggle(d.id)}
              className={`rounded border px-1.5 py-0.5 text-[10px] transition ${
                picked.includes(d.id) ? "border-white/30 bg-white/10 text-slate-100" : "border-white/10 text-slate-500 hover:border-white/20"
              }`}
            >
              {fa ? d.fa : d.en}
            </button>
          ))}
          {picked.length > 0 && (
            <button type="button" onClick={() => setPicked([])} className="ml-1 text-[9.5px] text-slate-600 underline hover:text-slate-400">
              {fa ? "پاک کردن" : "clear"}
            </button>
          )}
        </div>
      </div>

      {/* Failure is a statement, not an empty list. */}
      {result && !result.ok && (
        <div className="mb-4 rounded-lg border border-amber-500/30 bg-amber-500/[0.07] p-3">
          <div className="mb-1 flex items-center gap-2">
            <span className="rounded bg-amber-500/20 px-1.5 py-0.5 font-mono text-[9px] text-amber-300">
              {result.kind ?? "error"}
            </span>
            <span className="font-mono text-[9px] text-amber-400/70">transport: {result.transport}</span>
          </div>
          <p className="text-[11px] leading-relaxed text-amber-200/85">{fa ? result.message_fa : result.message_en}</p>
          {result.error && <p className="mt-1 font-mono text-[9px] text-amber-400/60">{result.error}</p>}
        </div>
      )}

      {result && result.ok && (
        <>
          <div className="mb-3 glass p-3">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <span className="text-[11.5px] text-slate-300">
                {fa ? result.domain_label_fa : result.domain_label_en}
                <span className="ml-1.5 font-mono text-[10px] text-slate-500">
                  {result.count} {fa ? "نتیجه" : "shown"} · {result.hit_count_total ?? "?"} {fa ? "در نمایه" : "in index"}
                </span>
              </span>
              <span className="font-mono text-[9px] text-slate-600">transport: {result.transport}</span>
            </div>
            <p className="mt-1 text-[10px] leading-relaxed text-slate-500">{fa ? result.completeness_fa : result.completeness_en}</p>
          </div>

          <div className="space-y-1.5">
            {result.papers.map((p, i) => (
              <div key={p.pmid ?? p.doi ?? i} className="glass p-3">
                <div className="mb-1 flex flex-wrap items-center gap-1.5">
                  {p.designs.map((d) => (
                    <span key={d} className="rounded border border-white/12 px-1 py-0.5 text-[8.5px] text-slate-400">
                      {d.replace(/_/g, " ")}
                    </span>
                  ))}
                  {p.is_open_access && (
                    <span className="rounded border border-emerald-500/25 px-1 py-0.5 text-[8.5px] text-emerald-400">OA</span>
                  )}
                  <span className="font-mono text-[9px] text-slate-600">
                    {p.year ?? "—"} {p.cited_by != null ? `· cited ${p.cited_by}` : ""}
                  </span>
                </div>
                <p className="text-[12px] leading-snug text-slate-200">{p.title}</p>
                <p className="mt-0.5 text-[10px] text-slate-500">
                  {p.authors ?? "—"} · <span className="italic">{p.journal ?? "—"}</span>
                </p>
                {p.abstract && (
                  <p className="mt-1 line-clamp-3 text-[10px] leading-relaxed text-slate-500">{p.abstract}</p>
                )}
                <div className="mt-1 flex flex-wrap gap-2 font-mono text-[8.5px] text-slate-600">
                  {p.pmid && <span>PMID {p.pmid}</span>}
                  {p.doi && <span>DOI {p.doi}</span>}
                  {p.url && (
                    <a href={p.url} target="_blank" rel="noreferrer" className="underline hover:text-slate-400">
                      {fa ? "منبع" : "source"}
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="mt-3 space-y-1.5 rounded-lg border border-white/10 bg-white/[0.02] p-3">
            <p className="text-[10px] leading-relaxed text-slate-500">{fa ? result.reading_fa : result.reading_en}</p>
            <p className="text-[10px] leading-relaxed text-slate-500">{fa ? result.standing_fa : result.standing_en}</p>
          </div>
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
