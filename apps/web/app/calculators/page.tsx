"use client";

import { useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { CALCULATORS, defaultsFor, type CalculatorDef, type Field } from "@/lib/calculators";
import type { CalcResult } from "@/lib/types";
import { PageHeader, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconCalc, IconCheck } from "@/components/Icons";

export default function CalculatorsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [active, setActive] = useState<CalculatorDef>(CALCULATORS[0]);
  const [values, setValues] = useState<Record<string, unknown>>(() => defaultsFor(CALCULATORS[0]));
  const [result, setResult] = useState<CalcResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const select = (c: CalculatorDef) => {
    setActive(c);
    setValues(defaultsFor(c));
    setResult(null);
    setError(null);
  };

  /**
   * Fields documented as "leave at 0 to omit" are sent only when non-zero.
   * Passing the sentinel through would compute a gap against a measured
   * osmolality of zero, which is not a measurement — it is an absent one.
   */
  const OMIT_WHEN_ZERO = new Set(["ethanol_mg_dl", "measured_osmolality", "sodium_mmol_l_opt"]);

  const coerce = (f: Field, raw: unknown): unknown => {
    if (f.type === "boolean") return Boolean(raw);
    if (f.type === "number") return raw === "" ? 0 : Number(raw);
    if (f.type === "select") {
      // numeric-looking selects are enum points in the API schema
      const asNum = Number(raw);
      return !Number.isNaN(asNum) && f.options?.every((o) => !Number.isNaN(Number(o.value))) ? asNum : raw;
    }
    return raw;
  };

  const run = async () => {
    setLoading(true);
    setError(null);
    try {
      const payload: Record<string, unknown> = {};
      for (const f of active.fields) {
        const v = coerce(f, values[f.key]);
        if (OMIT_WHEN_ZERO.has(f.key) && (v === 0 || v === "" || v === 0)) continue;
        payload[f.key] = v;
      }
      setResult(await api.calculator(active.key, payload));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed");
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  const grouped = useMemo(() => CALCULATORS, []);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "محاسبه‌گرها" : "Calculators" },
        ]}
        eyebrow={fa ? "موتور قواعد" : "Rules engine"}
        title={fa ? "محاسبه‌گرهای بالینی" : "Clinical Calculators"}
        description={
          fa
            ? "همهٔ امتیازها با فرمول‌های قطعی و قابل ممیزی محاسبه می‌شوند؛ هیچ مدل زبانی در محاسبه دخالت ندارد. هر ابزار جمعیت، موارد استثنا و منبع خود را همراه دارد."
            : "Every score is computed by deterministic, auditable formulas — no language model is involved. Each instrument carries its population, exclusions and source."
        }
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="lg:col-span-4">
          <div className="glass p-2">
            {grouped.map((c) => (
              <button
                key={c.key}
                onClick={() => select(c)}
                className={`flex w-full items-start gap-3 rounded-xl px-3 py-2.5 text-start transition ${
                  active.key === c.key ? "bg-mint-500/12 ring-1 ring-mint-400/25" : "hover:bg-white/[0.04]"
                }`}
              >
                <IconCalc className={`mt-0.5 h-4 w-4 shrink-0 ${active.key === c.key ? "text-mint-400" : "text-slate-600"}`} />
                <span>
                  <span className="block text-[13px] font-semibold text-white">{fa ? c.name_fa : c.name_en}</span>
                  <span className="block text-[11px] text-slate-500">{fa ? c.short_fa : c.short_en}</span>
                </span>
              </button>
            ))}
          </div>
        </div>

        <div className="space-y-4 lg:col-span-8">
          <div className="glass p-5">
            <h2 className="font-display text-lg font-semibold text-white">{fa ? active.name_fa : active.name_en}</h2>
            <div className="mt-4 grid gap-3 sm:grid-cols-2">
              {active.fields.map((f) => (
                <div key={f.key}>
                  {f.type === "boolean" ? (
                    <label className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-white/10 bg-ink-950/50 px-3.5 py-2.5">
                      <span className="text-[12.5px] text-slate-300">{fa ? f.label_fa : f.label_en}</span>
                      <input
                        type="checkbox"
                        className="h-4 w-4 accent-mint-500"
                        checked={Boolean(values[f.key])}
                        onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.checked }))}
                      />
                    </label>
                  ) : (
                    <>
                      <label className="label">{fa ? f.label_fa : f.label_en}</label>
                      {f.type === "select" ? (
                        <select
                          className="field"
                          value={String(values[f.key] ?? "")}
                          onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
                        >
                          {f.options?.map((o) => (
                            <option key={o.value} value={o.value}>{fa ? o.label_fa : o.label_en}</option>
                          ))}
                        </select>
                      ) : (
                        <input
                          className="field"
                          type="number"
                          min={f.min}
                          max={f.max}
                          step={f.step ?? 1}
                          value={String(values[f.key] ?? "")}
                          onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
                        />
                      )}
                    </>
                  )}
                </div>
              ))}
            </div>
            <button onClick={run} className="btn-primary mt-5 w-full sm:w-auto" disabled={loading}>
              {loading ? (fa ? "محاسبه…" : "Calculating…") : fa ? "محاسبه امتیاز" : "Calculate"}
            </button>
          </div>

          {loading && <LoadingSkeleton rows={2} />}
          {error && (
            <EmptyState
              title={fa ? "محاسبه انجام نشد" : "Calculation failed"}
              description={error}
              action={
                <button onClick={run} className="btn-ghost !py-1.5 !text-xs">
                  {fa ? "تلاش دوباره" : "Try again"}
                </button>
              }
            />
          )}

          {result && (
            <div className="glass p-5">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    {fa ? "امتیاز" : "Score"}
                  </p>
                  <p className="mt-0.5 font-display text-3xl font-semibold tabular-nums text-mint-300">
                    {result.display_score}
                  </p>
                </div>
                <span
                  className={`chip ${
                    result.source_status === "demo-unvalidated"
                      ? "border-amberish-500/30 bg-amberish-500/10 text-amberish-400"
                      : "border-mint-400/30 bg-mint-400/10 text-mint-300"
                  }`}
                >
                  {result.source_status === "demo-unvalidated" ? (fa ? "اعتبارسنجی‌نشده" : "Demo — unvalidated") : fa ? "استاندارد درمان" : "Standard of care"}
                </span>
              </div>

              <p className="mt-3 inline-flex rounded-lg bg-white/[0.04] px-3 py-1 text-[13px] font-semibold text-white">
                {fa ? result.risk_label_fa : result.risk_label}
              </p>
              <p className="mt-2 text-[13px] leading-relaxed text-slate-300">
                {fa ? result.interpretation_fa : result.interpretation}
              </p>

              {result.components.length > 0 && (
                <div className="mt-4 overflow-hidden rounded-xl border border-white/[0.06]">
                  <table className="w-full text-[12px]">
                    <thead className="bg-white/[0.03] text-slate-500">
                      <tr>
                        <th className="px-3 py-2 text-start font-medium">{fa ? "مؤلفه" : "Component"}</th>
                        <th className="px-3 py-2 text-end font-medium">{fa ? "امتیاز" : "Points"}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {result.components.map((c, i) => (
                        <tr key={i} className="border-t border-white/[0.05]">
                          <td className="px-3 py-1.5 text-slate-300">
                            {fa ? c.label_fa : c.label}
                            <span className="ms-1.5 text-slate-600">({String(c.value)})</span>
                          </td>
                          <td className="px-3 py-1.5 text-end tabular-nums text-slate-300">{c.points}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {result.warnings.map((w) => (
                <p key={w} className="mt-2 flex items-start gap-2 text-[11.5px] leading-relaxed text-amberish-400/90">
                  <IconAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  {w}
                </p>
              ))}

              <div className="mt-4 flex items-start gap-2 rounded-lg border border-mint-400/15 bg-mint-400/[0.04] p-3">
                <IconCheck className="mt-0.5 h-4 w-4 shrink-0 text-mint-400" />
                <p className="text-[11.5px] leading-relaxed text-slate-400">
                  <span className="font-semibold text-slate-300">{fa ? "منبع: " : "Source: "}</span>
                  <a href={result.source_url} target="_blank" rel="noreferrer" className="link">{result.source}</a>
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}
