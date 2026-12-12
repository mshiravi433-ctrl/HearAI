"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";

/**
 * Structured report export.
 *
 * The draft banner is rendered inside the preview itself, not around it, so what
 * the clinician copies out already carries the warning. A banner that lives only
 * in the page chrome disappears the moment the text is pasted somewhere else.
 */

type Kind = { id: string; en: string; fa: string; includes_en: string; includes_fa: string };
type Section = { id: string; title_en: string; title_fa: string; lines: string[] };
type Report = {
  meta: { kind: string; generated_at: string; status: string; signed_by: string | null; review_required: boolean };
  slug: string | null;
  sections: Section[];
  caveats: string[];
  markdown: string;
  absences: { en: string; fa: string }[];
  filename: string;
};

export default function ReportsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [kinds, setKinds] = useState<Kind[]>([]);
  const [kind, setKind] = useState("case_review");
  const [slug, setSlug] = useState("atopic-dermatitis");
  const [slugs, setSlugs] = useState<{ slug: string; name_en: string; name_fa: string }[]>([]);
  const [severity, setSeverity] = useState("moderate");
  const [drugs, setDrugs] = useState("");
  const [report, setReport] = useState<Report | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    fetch("/api/v1/dermatology/reports/kinds", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => setKinds(d.kinds ?? []))
      .catch(() => setError(fa ? "بارگذاری انواع گزارش ناموفق بود." : "Could not load the report kinds."));
    fetch("/api/v1/dermatology/profiles", { cache: "no-store" })
      .then((r) => r.json())
      .then((d) => {
        const authored = (d.items ?? []).filter((i: { authored: boolean }) => i.authored);
        setSlugs(authored);
        if (authored.length && !authored.some((s: { slug: string }) => s.slug === slug)) setSlug(authored[0].slug);
      })
      .catch(() => undefined);
  }, [fa, slug]);

  async function build() {
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/v1/dermatology/reports/build", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          kind,
          slug,
          summary: { severity, current_medications: drugs.split(",").map((s) => s.trim()).filter(Boolean) },
          proposed_drugs: drugs.split(",").map((s) => s.trim()).filter(Boolean),
          lang,
        }),
      });
      const body = await res.json();
      if (!res.ok) {
        setError(body?.detail ?? (fa ? "ساخت گزارش ناموفق بود." : "Building the report failed."));
        setReport(null);
        return;
      }
      setReport(body);
    } catch {
      setError(fa ? "ساخت گزارش ناموفق بود." : "Building the report failed.");
    } finally {
      setBusy(false);
    }
  }

  function download() {
    if (!report) return;
    const blob = new Blob([report.markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = report.filename;
    a.click();
    URL.revokeObjectURL(url);
  }

  const current = kinds.find((k) => k.id === kind);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "گزارش" : "Reports"}
        title={fa ? "خروجی گزارش ساختاریافته" : "Structured report export"}
        description={
          fa
            ? "گزارش با منبع درون‌متنی و فهرست آنچه اثبات نشده. هر خروجی پیش‌نویس امضانشده است."
            : "Reports with inline provenance and an explicit list of what was not established. Every export is an unsigned draft."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "گزارش" : "Reports" }]}
      />

      {error && <ErrorBox message={error} />}

      <div className="glass mb-4 space-y-2 p-4">
        <div className="flex flex-wrap items-baseline gap-1.5">
          <span className="mr-1 text-[9.5px] uppercase tracking-wider text-slate-600">{fa ? "نوع" : "kind"}</span>
          {kinds.map((k) => (
            <button
              key={k.id}
              type="button"
              onClick={() => setKind(k.id)}
              className={`rounded border px-2 py-1 text-[10.5px] transition ${
                kind === k.id ? "border-white/30 bg-white/10 text-slate-100" : "border-white/10 text-slate-500 hover:border-white/20"
              }`}
            >
              {fa ? k.fa : k.en}
            </button>
          ))}
        </div>

        {current && <p className="text-[9.5px] italic text-slate-600">{fa ? current.includes_fa : current.includes_en}</p>}

        <div className="flex flex-wrap items-end gap-2">
          <label className="block">
            <span className="mb-0.5 block text-[9.5px] uppercase tracking-wider text-slate-600">
              {fa ? "بیماری" : "condition"}
            </span>
            <select value={slug} onChange={(e) => setSlug(e.target.value)} className={IN}>
              {slugs.map((s) => (
                <option key={s.slug} value={s.slug}>
                  {fa ? s.name_fa : s.name_en}
                </option>
              ))}
            </select>
          </label>

          {kind === "case_review" && (
            <>
              <label className="block">
                <span className="mb-0.5 block text-[9.5px] uppercase tracking-wider text-slate-600">{fa ? "شدت" : "severity"}</span>
                <select value={severity} onChange={(e) => setSeverity(e.target.value)} className={IN}>
                  {["mild", "moderate", "severe"].map((s) => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                </select>
              </label>
              <label className="block flex-1">
                <span className="mb-0.5 block text-[9.5px] uppercase tracking-wider text-slate-600">
                  {fa ? "داروها" : "medications"}
                </span>
                <input value={drugs} onChange={(e) => setDrugs(e.target.value)} className={IN} placeholder="methotrexate, ibuprofen" />
              </label>
            </>
          )}

          <button
            type="button"
            onClick={build}
            disabled={busy || !slug}
            className="rounded-md border border-white/20 px-3 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
          >
            {busy ? "…" : fa ? "ساخت" : "Build"}
          </button>
          {report && (
            <button
              type="button"
              onClick={download}
              className="rounded-md border border-emerald-500/30 bg-emerald-500/10 px-3 py-1.5 text-[11.5px] text-emerald-300 transition hover:bg-emerald-500/20"
            >
              {fa ? "دانلود Markdown" : "Download Markdown"}
            </button>
          )}
        </div>
      </div>

      {report && (
        <div className="space-y-2.5">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded border border-amber-500/40 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">
              {report.meta.status}
            </span>
            <span className="rounded border border-white/12 px-2 py-0.5 text-[10px] text-slate-400">
              {fa ? "امضاشده" : "signed"}: {report.meta.signed_by ?? "none"}
            </span>
            <span className="rounded border border-white/12 px-2 py-0.5 text-[10px] text-slate-400">
              {fa ? "بازبینی لازم" : "review required"}: {String(report.meta.review_required)}
            </span>
            <span className="font-mono text-[9px] text-slate-600">{report.meta.generated_at}</span>
          </div>

          <div className="glass p-4">
            <pre className="max-h-[560px] overflow-auto whitespace-pre-wrap break-words font-mono text-[10.5px] leading-relaxed text-slate-300">
              {report.markdown}
            </pre>
          </div>

          <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
            <h4 className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-slate-500">
              {fa ? "آنچه این گزارش ندارد" : "What this report does not contain"}
            </h4>
            <div className="flex flex-wrap gap-1">
              {report.absences.map((a) => (
                <span key={a.en} className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-500">
                  {fa ? a.fa : a.en}
                </span>
              ))}
            </div>
          </div>
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

const IN =
  "rounded-md border border-white/10 bg-white/[0.03] px-2 py-1 text-[11.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none";
