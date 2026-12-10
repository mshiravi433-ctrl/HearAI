"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { DrugSummary } from "@/lib/types";
import { PageHeader, Disclaimer, Severity } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconCheck, IconSearch, IconX } from "@/components/Icons";

type Result = Awaited<ReturnType<typeof api.checkInteractions>>;

export default function InteractionsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [drugs, setDrugs] = useState<DrugSummary[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [result, setResult] = useState<Result | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    api.drugs(lang).then((r) => setDrugs(r.items)).catch(() => setError(true));
  }, [lang]);

  const matches = query.trim()
    ? drugs.filter((d) => d.name.toLowerCase().includes(query.trim().toLowerCase()) && !selected.includes(d.slug)).slice(0, 8)
    : drugs.filter((d) => !selected.includes(d.slug)).slice(0, 30);

  const check = async () => {
    if (selected.length < 2) return;
    setLoading(true);
    setResult(null);
    try {
      setResult(await api.checkInteractions(selected));
    } catch {
      setError(true);
    } finally {
      setLoading(false);
    }
  };

  const maxSeverity = result?.max_severity;
  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "تداخل دارویی" : "Interactions" },
        ]}
        eyebrow={fa ? "ایمنی دارویی" : "Medication safety"}
        title={fa ? "بررسی تداخل دارویی" : "Drug Interaction Checker"}
        description={
          fa
            ? "فهرست داروها را وارد کنید تا تداخل‌های پرخطر با مکانیسم، شدت و راهنمای مدیریت نشان داده شود."
            : "Enter a medication list to reveal high-risk interactions with mechanism, severity and management advice."
        }
      />

      <div className="grid gap-4 lg:grid-cols-5">
        <div className="glass p-5 lg:col-span-2">
          <h2 className="font-display text-base font-semibold text-white">{fa ? "داروهای انتخاب‌شده" : "Selected medication list"}</h2>
          <div className="mt-3 flex flex-wrap gap-1.5">
            {selected.length === 0 && <p className="text-[12px] text-slate-500">{fa ? "هنوز دارویی اضافه نشده." : "No drugs added yet."}</p>}
            {selected.map((s) => (
              <button
                key={s}
                onClick={() => setSelected((prev) => prev.filter((x) => x !== s))}
                className="chip border-mint-400/30 bg-mint-400/10 text-mint-300 hover:border-coral-400/40 hover:text-coral-400"
              >
                {drugs.find((d) => d.slug === s)?.name ?? s}
                <IconX className="h-3 w-3" />
              </button>
            ))}
          </div>

          <div className="relative mt-4">
            <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              className="field ps-9"
              placeholder={fa ? "افزودن دارو…" : "Add a drug…"}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="mt-2 max-h-52 space-y-1 overflow-y-auto scrollbar-thin">
            {matches.map((d) => (
              <button
                key={d.slug}
                onClick={() => {
                  setSelected((p) => [...p, d.slug]);
                  setQuery("");
                }}
                className="flex w-full items-center justify-between rounded-lg px-2.5 py-1.5 text-start text-[12.5px] text-slate-300 hover:bg-white/[0.05]"
              >
                <span>{d.name}</span>
                {d.high_alert && <IconAlert className="h-3 w-3 text-coral-400" />}
              </button>
            ))}
          </div>

          <button onClick={check} className="btn-primary mt-4 w-full" disabled={selected.length < 2 || loading}>
            {loading ? (fa ? "در حال بررسی…" : "Checking…") : fa ? "بررسی تداخل" : "Check interactions"}
          </button>
          {selected.length > 0 && (
            <button onClick={() => { setSelected([]); setResult(null); }} className="btn-ghost mt-2 w-full !py-2 !text-xs">
              {fa ? "پاک کردن" : "Clear list"}
            </button>
          )}
        </div>

        <div className="lg:col-span-3">
          {loading && <LoadingSkeleton rows={2} />}
          {error && (
            <EmptyState
              title={fa ? "بررسی انجام نشد" : "Check failed"}
              description={fa ? "اتصال به API برقرار نشد." : "The API could not be reached."}
            />
          )}
          {!result && !loading && (
            <div className="glass flex h-full min-h-52 flex-col items-center justify-center p-8 text-center">
              <IconSearch className="h-8 w-8 text-slate-700" />
              <p className="mt-3 text-sm text-slate-500">
                {fa ? "حداقل دو دارو انتخاب کنید تا بررسی انجام شود." : "Select at least two drugs to run a check."}
              </p>
            </div>
          )}
          {result && (
            <div className="space-y-3">
              <div
                className={`card p-4 ${
                  maxSeverity === "contraindicated" || maxSeverity === "major"
                    ? "border-coral-500/35 bg-coral-500/[0.07]"
                    : maxSeverity === "moderate"
                      ? "border-amberish-500/30 bg-amberish-500/[0.06]"
                      : ""
                }`}
              >
                <div className="flex items-center gap-2">
                  {result.interactions.length === 0 ? (
                    <IconCheck className="h-4 w-4 text-mint-400" />
                  ) : (
                    <IconAlert className={`h-4 w-4 ${maxSeverity === "minor" ? "text-slate-300" : "text-coral-400"}`} />
                  )}
                  <p className="text-[13px] font-semibold text-white">
                    {lang === "fa" ? result.summary_fa : result.summary_en}
                  </p>
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5 text-[11px] text-slate-400">
                  {Object.entries(result.counts)
                    .filter(([, n]) => n > 0)
                    .map(([sev, n]) => (
                      <span key={sev} className="chip">{sev}: {n}</span>
                    ))}
                  {result.unknown_slugs.length > 0 && (
                    <span className="chip border-coral-500/30 text-coral-400">
                      {fa ? "ناشناخته" : "Unknown"}: {result.unknown_slugs.join(", ")}
                    </span>
                  )}
                </div>
              </div>

              {result.interactions.map((i) => (
                <article key={i.id} className="glass p-4">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-[13px] font-semibold text-white">{i.drug_a}</span>
                    <span className="text-slate-600">+</span>
                    <span className="text-[13px] font-semibold text-white">{i.drug_b}</span>
                    <Severity severity={i.severity} />
                  </div>
                  <p className="mt-2 text-[12px] leading-relaxed text-slate-400">
                    <span className="font-semibold text-slate-300">{fa ? "مکانیسم: " : "Mechanism: "}</span>
                    {lang === "fa" ? i.mechanism_fa : i.mechanism_en}
                  </p>
                  <p className="mt-1.5 rounded-lg border border-mint-400/15 bg-mint-400/[0.05] p-2.5 text-[12px] leading-relaxed text-slate-300">
                    <span className="font-semibold text-mint-300">{fa ? "مدیریت: " : "Management: "}</span>
                    {lang === "fa" ? i.management_fa : i.management_en}
                  </p>
                </article>
              ))}

              <p className="rounded-xl border border-amberish-500/20 bg-amberish-500/[0.05] p-3 text-[11px] leading-relaxed text-slate-400">
                {result.coverage_note}
              </p>
            </div>
          )}
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}
