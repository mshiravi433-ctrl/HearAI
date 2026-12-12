"use client";

import { useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconSearch } from "@/components/Icons";
import { dermApi, type ResearchPayload } from "@/lib/derm-api";
import { GapBadge } from "@/components/DermIntel";

/**
 * Literature and trials.
 *
 * Both panels are built around one rule: an outage must never render as
 * "nothing exists". When the connector fails, the page shows the connector's own
 * failure reason, and the empty results list is accompanied by that reason
 * rather than standing alone.
 */

export default function DermatologyResearch() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [tab, setTab] = useState<"literature" | "trials">("literature");
  const [q, setQ] = useState("dupilumab atopic dermatitis");
  const [papers, setPapers] = useState<ResearchPayload | null>(null);
  const [trials, setTrials] = useState<Awaited<ReturnType<typeof dermApi.trials>> | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async (which: "literature" | "trials") => {
    if (!q.trim()) return;
    setLoading(true);
    setError(null);
    try {
      if (which === "literature") setPapers(await dermApi.research(q));
      else setTrials(await dermApi.trials(q));
    } catch (e) {
      setError(String(e));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "پژوهش زنده" : "Live research"}
        description={
          fa
            ? "متون Europe PMC و کارآزمایی‌های ثبت‌شدهٔ ClinicalTrials.gov. اگر سرویس پاسخ ندهد، دلیلش نمایش داده می‌شود تا فهرست خالی «چیزی منتشر نشده» خوانده نشود."
            : "Europe PMC literature and registered ClinicalTrials.gov studies. If a service does not answer, its reason is displayed so an empty list is not read as “nothing published”."
        }
        breadcrumb={[
          { label: fa ? "خانه" : "Home", href: "/" },
          { label: fa ? "پوست" : "Dermatology", href: "/dermatology" },
          { label: fa ? "پژوهش" : "Research" },
        ]}
      />

      <div className="mb-4 flex flex-wrap gap-1.5">
        <button
          type="button"
          onClick={() => setTab("literature")}
          className={`rounded-md border px-2.5 py-1 text-[11.5px] transition ${
            tab === "literature" ? "border-white/25 bg-white/10 text-white" : "border-white/10 text-slate-400"
          }`}
        >
          {fa ? "متون علمی" : "Literature"}
        </button>
        <button
          type="button"
          onClick={() => setTab("trials")}
          className={`rounded-md border px-2.5 py-1 text-[11.5px] transition ${
            tab === "trials" ? "border-white/25 bg-white/10 text-white" : "border-white/10 text-slate-400"
          }`}
        >
          {fa ? "کارآزمایی‌ها" : "Trials"}
        </button>
      </div>

      <div className="mb-4 flex gap-2">
        <div className="relative flex-1">
          <IconSearch className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-500" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run(tab)}
            placeholder={
              tab === "literature"
                ? fa ? "پرس‌وجوی متون علمی…" : "Search the literature…"
                : fa ? "نام بیماری برای کارآزمایی…" : "Condition for trial search…"
            }
            className="w-full rounded-lg border border-white/10 bg-white/[0.03] py-2 pl-9 pr-3 text-[12.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
            aria-label={fa ? "جست‌وجو" : "Search"}
          />
        </div>
        <button
          type="button"
          onClick={() => run(tab)}
          disabled={loading || !q.trim()}
          className="shrink-0 rounded-lg border border-white/20 bg-white/10 px-4 text-[12px] font-medium text-white transition hover:bg-white/15 disabled:opacity-40"
        >
          {loading ? (fa ? "…" : "…") : fa ? "جست‌وجو" : "Search"}
        </button>
      </div>

      {error && <ErrorBox message={error} />}
      {loading && <LoadingSkeleton rows={4} />}

      {/* ------------------------------------------------------------- literature */}
      {tab === "literature" && !loading && (
        <>
          {papers && !papers.ok && (
            <div className="mb-3 rounded-lg border border-rose-500/25 bg-rose-500/[0.07] p-3">
              <span className="mb-1 block text-[11px] font-semibold text-rose-300">
                {fa ? "سرویس متون پاسخ نداد" : "The literature service did not answer"}
              </span>
              <p className="text-[11px] leading-relaxed text-slate-400">{fa ? papers.error_fa : papers.error_en}</p>
            </div>
          )}
          {papers && papers.ok && papers.papers.length === 0 && (
            <EmptyState
              title={fa ? "مقاله‌ای برنگشت." : "No papers returned."}
              description={fa ? "پرس‌وجو را تغییر دهید." : "Try a different query."}
            />
          )}
          {papers && papers.papers.length > 0 && (
            <div className="space-y-2">
              {papers.papers.map((p, i) => (
                <div key={p.pmid ?? p.doi ?? i} className="glass p-3">
                  <div className="mb-1 flex flex-wrap items-baseline gap-2">
                    <span className="font-mono text-[9.5px] text-slate-600">
                      {p.pmid ? `PMID ${p.pmid}` : p.doi ? p.doi : ""}
                    </span>
                    {p.year && <span className="font-mono text-[9.5px] text-slate-600">{p.year}</span>}
                    {p.open_access && (
                      <span className="rounded bg-emerald-500/10 px-1 py-0.5 text-[9px] text-emerald-400">OA</span>
                    )}
                  </div>
                  <p className="text-[12px] font-medium leading-snug text-slate-100">{p.title}</p>
                  {p.journal && <p className="mt-0.5 text-[10.5px] italic text-slate-500">{p.journal}</p>}
                  {p.abstract && (
                    <p className="mt-1.5 line-clamp-4 text-[10.5px] leading-relaxed text-slate-400">{p.abstract}</p>
                  )}
                  {p.doi && (
                    <a
                      href={`https://doi.org/${p.doi}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="mt-1.5 inline-block text-[10px] text-slate-400 underline-offset-2 hover:text-white hover:underline"
                    >
                      doi.org/{p.doi} ↗
                    </a>
                  )}
                </div>
              ))}
            </div>
          )}
          {papers && (
            <div className="mt-3 rounded-lg border border-white/10 bg-white/[0.02] p-3">
              <p className="text-[10.5px] leading-relaxed text-slate-500">
                {fa ? papers.limitations_fa : papers.limitations_en}
              </p>
            </div>
          )}
        </>
      )}

      {/* ---------------------------------------------------------------- trials */}
      {tab === "trials" && !loading && (
        <>
          {trials && (
            <div className="mb-3 rounded-lg border border-amber-500/25 bg-amber-500/[0.06] p-3">
              <p className="text-[11px] leading-relaxed text-amber-200/90">
                {fa ? trials.warning_fa : trials.warning_en}
              </p>
            </div>
          )}
          {trials && !trials.ok && (
            <div className="mb-3">
              <GapBadge kind="unreachable" detail="ClinicalTrials.gov did not answer" />
            </div>
          )}
          {trials && trials.ok && trials.trials.length === 0 && (
            <EmptyState
              title={fa ? "کارآزمایی‌ای برنگشت." : "No trials returned."}
              description={fa ? "نام بیماری را تغییر دهید." : "Try a different condition name."}
            />
          )}
          {trials && trials.trials.length > 0 && (
            <div className="space-y-2">
              {trials.trials.map((t) => (
                <div key={t.nct_id} className="glass p-3">
                  <div className="mb-1 flex flex-wrap items-center gap-2">
                    <a
                      href={`https://clinicaltrials.gov/study/${t.nct_id}`}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="font-mono text-[10px] text-slate-400 underline-offset-2 hover:text-white hover:underline"
                    >
                      {t.nct_id}
                    </a>
                    {t.phase && <span className="rounded bg-white/5 px-1 py-0.5 text-[9px] text-slate-400">{t.phase}</span>}
                    {t.status && <span className="text-[9.5px] text-slate-600">{t.status}</span>}
                    <span className="rounded bg-slate-500/10 px-1 py-0.5 text-[9px] text-slate-500">
                      {fa ? "ثبت‌شده، منتشرنشده" : "registered, not published"}
                    </span>
                  </div>
                  <p className="text-[12px] font-medium leading-snug text-slate-100">{t.title}</p>
                  {t.start_date && <p className="mt-0.5 text-[10px] text-slate-600">start {t.start_date}</p>}
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {!papers && !trials && !loading && !error && (
        <p className="text-[11.5px] text-slate-500">
          {fa ? "یک پرس‌وجو بنویسید و جست‌وجو را بزنید." : "Type a query and run the search."}
        </p>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
