"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { GlassCard } from "@/components/design";
import { TrendChart, type Series } from "@/components/charts";
import { PageHeader, Disclaimer } from "@/components/ui";
import { IconAlert, IconUpload } from "@/components/Icons";
import type { LabCatalogue, LabResult } from "@/lib/types";

const FLAG_STYLE: Record<string, string> = {
  normal: "border-white/10 bg-white/[0.02] text-slate-300",
  low: "border-sky-400/30 bg-sky-400/10 text-sky-300",
  high: "border-amberish-500/30 bg-amberish-500/10 text-amberish-400",
  "critical-low": "border-coral-500/50 bg-coral-500/15 text-coral-400",
  "critical-high": "border-coral-500/50 bg-coral-500/15 text-coral-400",
};

const FLAG_LABEL_FA: Record<string, string> = {
  normal: "طبیعی",
  low: "پایین",
  high: "بالا",
  "critical-low": "بحرانی — پایین",
  "critical-high": "بحرانی — بالا",
};

/** Start with the analytes a cardiac admission almost always has. */
const STARTER = ["troponin_t", "ntprobnp", "creatinine", "potassium", "sodium", "hemoglobin", "inr"];

type Row = { key: string; value: string; unit: string };

export default function LabsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [catalogue, setCatalogue] = useState<LabCatalogue | null>(null);
  const [rows, setRows] = useState<Row[]>(STARTER.map((k) => ({ key: k, value: "", unit: "" })));
  const [age, setAge] = useState("");
  const [sex, setSex] = useState<"" | "male" | "female">("");
  const [drugs, setDrugs] = useState("");
  const [result, setResult] = useState<LabResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [uploadNote, setUploadNote] = useState<string | null>(null);

  // Longitudinal trend: only values the clinician types here are plotted.
  // The API stores no patient history, so nothing is prefilled or inferred.
  const [trendKey, setTrendKey] = useState("troponin_t");
  const [trendText, setTrendText] = useState("");
  const trendSeries: Series[] = useMemo(() => {
    const parts = trendText.split(/[\n,;]+/).map((x) => x.trim()).filter(Boolean);
    const out: Series[] = [];
    for (const part of parts) {
      const [label, raw] = part.split(/[:=]/).map((x) => x.trim());
      if (raw === undefined) continue;
      const value = Number(raw);
      if (!Number.isFinite(value)) continue;
      out.push({ label, value });
    }
    return out;
  }, [trendText]);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.labCatalogue().then(setCatalogue).catch(() => setCatalogue(null));
  }, []);

  const byKey = useMemo(() => {
    const m = new Map<string, LabCatalogue["analytes"][number]>();
    catalogue?.analytes.forEach((a) => m.set(a.key, a));
    return m;
  }, [catalogue]);

  const filled = rows.filter((r) => r.value.trim() !== "" && r.key);

  function update(i: number, patch: Partial<Row>) {
    setRows((rs) => rs.map((r, idx) => (idx === i ? { ...r, ...patch } : r)));
  }

  async function run() {
    if (!filled.length || busy) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const results: Record<string, number> = {};
      const units: Record<string, string> = {};
      for (const r of filled) {
        const n = Number(r.value);
        if (Number.isFinite(n)) {
          results[r.key] = n;
          if (r.unit) units[r.key] = r.unit;
        }
      }
      const res = await api.labs({
        results,
        units: Object.keys(units).length ? units : undefined,
        age: age ? Number(age) : undefined,
        sex: sex || undefined,
        drugs: drugs
          ? drugs.split(",").map((d) => d.trim()).filter(Boolean)
          : undefined,
        lang,
      });
      setResult(res);
    } catch {
      setError(fa ? "تفسیر انجام نشد. ورودی‌ها را بررسی کنید." : "Interpretation failed. Check the inputs.");
    } finally {
      setBusy(false);
    }
  }

  async function onUpload(file: File) {
    setUploadNote(null);
    try {
      const res = await api.labExtract(file);
      if (res.needs_ocr) {
        setUploadNote(
          fa
            ? "این فایل به OCR نیاز دارد که در این نسخه فعال نیست. مقادیر را دستی وارد کنید — موتور تفسیر بقیه کار را انجام می‌دهد."
            : "This file needs OCR, which is not enabled in this build. Enter the values manually — the interpreter does the rest.",
        );
        return;
      }
      const entries = Object.entries(res.extracted);
      if (!entries.length) {
        setUploadNote(fa ? "مقداری در فایل پیدا نشد." : "No values were found in the file.");
        return;
      }
      setRows((rs) => {
        const next = [...rs];
        for (const [key, val] of entries) {
          const idx = next.findIndex((r) => r.key === key);
          if (idx >= 0) next[idx] = { ...next[idx], value: String(val) };
          else next.push({ key, value: String(val), unit: "" });
        }
        return next;
      });
      setUploadNote(
        fa
          ? `${entries.length} مقدار استخراج و در فرم قرار گرفت. هر عدد را با گزارش اصلی تطبیق دهید.`
          : `${entries.length} value(s) extracted into the form. Verify each against the original report.`,
      );
    } catch {
      setUploadNote(fa ? "خواندن فایل ناموفق بود." : "Could not read the file.");
    }
  }

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "خوانش آزمایش" : "Labs" },
        ]}
        eyebrow={fa ? "خوانش آزمایش" : "Lab reader"}
        title={fa ? "تفسیر آزمایش قلب" : "Cardiac laboratory interpretation"}
        description={
          fa
            ? "مقادیر را وارد کنید یا گزارش PDF دارای لایه متنی را بارگذاری کنید. واحدها تبدیل می‌شوند، محدوده مرجع هر جنس اعمال می‌شود و الگوهای چندعاملی (هیپرکالمی، نارسایی کلیه، مسمومیت دیگوکسین) تشخیص داده می‌شوند."
            : "Enter values or upload a PDF report with a text layer. Units are converted, sex-specific reference intervals applied, and cross-analyte patterns (hyperkalaemia, renal failure, digoxin toxicity) detected."
        }
      />

      <div className="grid gap-4 lg:grid-cols-5">
        {/* ------------------------------------------------ input */}
        <div className="space-y-3 lg:col-span-3">
          <div className="glass p-4">
            <div className="mb-3 flex items-center justify-between gap-2">
              <h2 className="text-[13px] font-semibold text-white">
                {fa ? "مقادیر" : "Values"}
              </h2>
              <button
                onClick={() => fileRef.current?.click()}
                className="chip hover:border-mint-400/40 hover:text-mint-300"
              >
                <IconUpload className="me-1 h-3 w-3" />
                {fa ? "بارگذاری گزارش" : "Upload report"}
              </button>
              <input
                ref={fileRef}
                type="file"
                accept=".pdf,.png,.jpg,.jpeg"
                className="hidden"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) onUpload(f);
                  e.target.value = "";
                }}
              />
            </div>

            {uploadNote && (
              <p className="mb-3 rounded-lg border border-sky-400/20 bg-sky-400/[0.06] p-2.5 text-[11.5px] leading-relaxed text-sky-300">
                {uploadNote}
              </p>
            )}

            <div className="space-y-1.5">
              {rows.map((r, i) => {
                const a = byKey.get(r.key);
                return (
                  <div key={i} className="flex items-center gap-1.5">
                    <select
                      value={r.key}
                      onChange={(e) => update(i, { key: e.target.value, unit: "" })}
                      className="input w-0 flex-1 text-[11.5px]"
                      aria-label={fa ? "آنالیت" : "Analyte"}
                    >
                      {catalogue?.analytes.map((x) => (
                        <option key={x.key} value={x.key}>
                          {fa ? x.name_fa : x.name_en}
                        </option>
                      ))}
                    </select>
                    <input
                      value={r.value}
                      onChange={(e) => update(i, { value: e.target.value })}
                      inputMode="decimal"
                      placeholder="—"
                      className="input w-20 shrink-0 text-center font-mono text-[11.5px]"
                      aria-label={fa ? "مقدار" : "Value"}
                    />
                    <select
                      value={r.unit}
                      onChange={(e) => update(i, { unit: e.target.value })}
                      className="input w-24 shrink-0 text-[10.5px]"
                      aria-label={fa ? "واحد" : "Unit"}
                    >
                      <option value="">{a?.unit ?? "unit"}</option>
                      {a?.alt_units.map((u) => (
                        <option key={u} value={u}>
                          {u}
                        </option>
                      ))}
                    </select>
                    <button
                      onClick={() => setRows((rs) => rs.filter((_, idx) => idx !== i))}
                      className="shrink-0 px-1 text-slate-600 hover:text-coral-400"
                      aria-label={fa ? "حذف" : "Remove"}
                    >
                      ×
                    </button>
                  </div>
                );
              })}
            </div>

            <button
              onClick={() => setRows((rs) => [...rs, { key: "potassium", value: "", unit: "" }])}
              className="mt-2 text-[11.5px] text-mint-400 hover:text-mint-300"
            >
              + {fa ? "افزودن مقدار" : "Add analyte"}
            </button>
          </div>

          <div className="glass p-4">
            <h2 className="mb-2.5 text-[13px] font-semibold text-white">
              {fa ? "زمینه بالینی (اختیاری)" : "Clinical context (optional)"}
            </h2>
            <div className="grid gap-2 sm:grid-cols-3">
              <label className="block">
                <span className="mb-1 block text-[11px] text-slate-500">{fa ? "سن" : "Age"}</span>
                <input
                  value={age}
                  onChange={(e) => setAge(e.target.value)}
                  inputMode="numeric"
                  className="input text-[12px]"
                  placeholder="70"
                />
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] text-slate-500">{fa ? "جنس" : "Sex"}</span>
                <select
                  value={sex}
                  onChange={(e) => setSex(e.target.value as "" | "male" | "female")}
                  className="input text-[12px]"
                >
                  <option value="">{fa ? "نامشخص" : "Unspecified"}</option>
                  <option value="male">{fa ? "مرد" : "Male"}</option>
                  <option value="female">{fa ? "زن" : "Female"}</option>
                </select>
              </label>
              <label className="block">
                <span className="mb-1 block text-[11px] text-slate-500">
                  {fa ? "داروها (با کاما)" : "Drugs (comma)"}
                </span>
                <input
                  value={drugs}
                  onChange={(e) => setDrugs(e.target.value)}
                  className="input text-[12px]"
                  placeholder={fa ? "وارفارین، اسپیرونولاکتون" : "warfarin, spironolactone"}
                />
              </label>
            </div>
          </div>

          <button
            onClick={run}
            disabled={busy || !filled.length}
            className="btn w-full disabled:opacity-40"
          >
            {busy
              ? fa
                ? "در حال تفسیر…"
                : "Interpreting…"
              : fa
                ? `تفسیر ${filled.length} مقدار`
                : `Interpret ${filled.length} value(s)`}
          </button>
          {error && <p className="text-[12px] text-coral-400">{error}</p>}
        </div>

        {/* ------------------------------------------------ results */}
        <div className="space-y-3 lg:col-span-2">
          {!result && (
            <div className="glass grid min-h-[240px] place-items-center p-6 text-center">
              <p className="max-w-xs text-[12px] leading-relaxed text-slate-500">
                {fa
                  ? "نتایج اینجا ظاهر می‌شوند. محدوده مرجع استفاده‌شده برای هر مقدار نمایش داده می‌شود."
                  : "Results appear here. The reference interval actually used is shown for every value."}
              </p>
            </div>
          )}

          {result && (
            <>
              {result.critical.length > 0 && (
                <div className="glass border-coral-500/40 bg-coral-500/[0.1] p-3.5">
                  <div className="flex items-center gap-2">
                    <IconAlert className="h-4 w-4 text-coral-400" />
                    <h3 className="text-[12.5px] font-bold text-coral-300">
                      {fa ? "مقادیر بحرانی" : "Critical values"}
                    </h3>
                  </div>
                  <ul className="mt-1.5 space-y-0.5">
                    {result.critical.map((c) => (
                      <li key={c.analyte} className="font-mono text-[11px] text-coral-300/90">
                        {fa ? c.name_fa : c.name_en} {c.value} {c.unit}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.patterns.map((p) => (
                <div
                  key={p.id}
                  className={`card p-3.5 ${
                    p.severity === "critical"
                      ? "border-coral-500/30 bg-coral-500/[0.06]"
                      : p.severity === "major"
                        ? "border-amberish-500/25 bg-amberish-500/[0.05]"
                        : ""
                  }`}
                >
                  <h3 className="text-[12.5px] font-semibold text-white">
                    {fa ? p.title_fa : p.title_en}
                  </h3>
                  <p className="mt-1 text-[11.5px] leading-relaxed text-slate-400">
                    {fa ? p.detail_fa : p.detail_en}
                  </p>
                  <ul className="mt-1.5 space-y-0.5">
                    {(fa ? p.actions_fa : p.actions_en).map((a) => (
                      <li key={a} className="flex gap-1.5 text-[11px] text-slate-300">
                        <span className="text-mint-400">→</span>
                        {a}
                      </li>
                    ))}
                  </ul>
                </div>
              ))}

              <div className="glass p-3.5">
                <h3 className="mb-2 text-[12.5px] font-semibold text-white">
                  {fa ? "همه مقادیر" : "All values"}
                </h3>
                <div className="space-y-1">
                  {result.findings.map((f) => (
                    <div
                      key={f.analyte}
                      className={`flex items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 ${
                        FLAG_STYLE[f.flag] ?? FLAG_STYLE.normal
                      }`}
                    >
                      <span className="truncate text-[11.5px]">{fa ? f.name_fa : f.name_en}</span>
                      <span className="shrink-0 font-mono text-[11px]">
                        {f.value} {f.unit}
                        <span className="ms-1.5 opacity-60">
                          ({f.reference_low ?? "–"}–{f.reference_high ?? "–"})
                        </span>
                      </span>
                    </div>
                  ))}
                </div>
              </div>

              {result.derived.length > 0 && (
                <div className="glass p-3.5">
                  <h3 className="mb-1.5 text-[12.5px] font-semibold text-white">
                    {fa ? "شاخص‌های محاسبه‌شده" : "Derived indices"}
                  </h3>
                  {result.derived.map((d) => (
                    <div key={d.name} className="py-1">
                      <p className="text-[11.5px] text-slate-300">
                        {fa ? d.name_fa : d.name}
                        {d.value !== null && (
                          <span className="ms-1.5 font-mono text-mint-300">
                            {d.value} {d.unit}
                          </span>
                        )}
                      </p>
                      <p className="text-[10.5px] leading-relaxed text-slate-500">{d.note}</p>
                    </div>
                  ))}
                </div>
              )}

              {result.drug_correlations.length > 0 && (
                <div className="glass p-3.5">
                  <h3 className="mb-1.5 text-[12.5px] font-semibold text-white">
                    {fa ? "ارتباط با داروها" : "Drug correlations"}
                  </h3>
                  {result.drug_correlations.map((d, i) => (
                    <p key={i} className="py-0.5 text-[11px] leading-relaxed text-slate-400">
                      <span className="font-medium text-slate-300">{d.drug}</span> —{" "}
                      {fa ? d.effect_fa : d.effect_en}. <span className="text-slate-500">{d.action}</span>
                    </p>
                  ))}
                </div>
              )}

              {result.recommended_tests.length > 0 && (
                <div className="glass p-3.5">
                  <h3 className="mb-1.5 text-[12.5px] font-semibold text-white">
                    {fa ? "موارد ناقص" : "Not yet available"}
                  </h3>
                  <ul className="space-y-0.5">
                    {result.recommended_tests.map((t) => (
                      <li key={t} className="flex gap-1.5 text-[11px] text-slate-400">
                        <span className="text-amberish-400/70">?</span>
                        {t}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}
        </div>
      </div>

      {/* ---- longitudinal trend: user-entered points, real reference band ---- */}
      <section className="mt-5" aria-labelledby="lab-trend">
        <GlassCard className="p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 id="lab-trend" className="text-[13px] font-semibold text-fg-strong">
                {fa ? "روند یک آنالیت" : "Trend an analyte"}
              </h2>
              <p className="mt-0.5 max-w-2xl text-[11.5px] leading-relaxed text-fg-muted">
                {fa
                  ? "هر خط = یک اندازه‌گیری، به شکل «برچسب: مقدار». نوار مرجع از کاتالوگ آزمایش گرفته می‌شود. این اپ سابقهٔ بیمار را ذخیره نمی‌کند؛ فقط همان چیزی را که وارد می‌کنید رسم می‌شود."
                  : "One line per measurement, as \"label: value\". The reference band comes from the analyte catalogue. This app stores no patient history — only what you type is plotted."}
              </p>
            </div>
            {trendSeries.length >= 2 && (
              <span className="chip border-accent/40 text-accent-soft">
                {trendSeries.length} {fa ? "نقطه" : "points"}
              </span>
            )}
          </div>

          <div className="mt-3 grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <div>
              <label htmlFor="trend-analyte" className="block text-[10px] font-semibold uppercase tracking-[0.14em] text-fg-muted">
                {fa ? "آنالیت" : "Analyte"}
              </label>
              <select
                id="trend-analyte"
                value={trendKey}
                onChange={(e) => setTrendKey(e.target.value)}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/25 px-3 py-2 text-[12px] text-fg outline-none focus:border-accent/50"
              >
                {(catalogue?.analytes ?? []).map((a) => (
                  <option key={a.key} value={a.key} className="bg-slate-900">
                    {fa ? a.name_fa : a.name_en} ({a.unit})
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="trend-input" className="block text-[10px] font-semibold uppercase tracking-[0.14em] text-fg-muted">
                {fa ? "اندازه‌گیری‌ها" : "Measurements"}
              </label>
              <textarea
                id="trend-input"
                value={trendText}
                onChange={(e) => setTrendText(e.target.value)}
                rows={3}
                dir="ltr"
                spellCheck={false}
                placeholder={"0 h: 12\n3 h: 48\n6 h: 210"}
                className="mt-1 w-full rounded-xl border border-white/10 bg-black/25 p-2.5 font-mono text-[11.5px] text-fg outline-none focus:border-accent/50"
              />
            </div>
          </div>

          {(() => {
            const a = catalogue?.analytes.find((x) => x.key === trendKey);
            if (!a) return null;
            if (trendSeries.length < 2) {
              return (
                <p className="mt-3 rounded-xl border border-dashed p-4 text-center text-[11.5px] text-fg-muted" style={{ borderColor: "var(--glass-border-strong)" }}>
                  {fa
                    ? "برای رسم روند حداقل دو اندازه‌گیری لازم است."
                    : "At least two measurements are needed to draw a trend."}
                </p>
              );
            }
            return (
              <div className="mt-3">
                <TrendChart
                  label={`${fa ? a.name_fa : a.name_en} ${fa ? "در طول زمان" : "over time"}`}
                  unit={a.unit}
                  series={trendSeries}
                  reference={
                    a.reference_low !== null || a.reference_high !== null
                      ? {
                          low: a.reference_low ?? undefined,
                          high: a.reference_high ?? undefined,
                          label: fa ? "محدودهٔ مرجع" : "Reference",
                        }
                      : undefined
                  }
                />
                <p className="mt-1 text-[10px] text-fg-muted">
                  {fa
                    ? "برچسب‌های محور افقی همان چیزی است که وارد کرده‌اید؛ زمان‌ها با فاصلهٔ واقعی مقیاس نشده‌اند."
                    : "Horizontal labels are exactly what you typed; time points are not spaced by real elapsed time."}
                </p>
              </div>
            );
          })()}
        </GlassCard>
      </section>

      <Disclaimer />
    </div>
  );
}
