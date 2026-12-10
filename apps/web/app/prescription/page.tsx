"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Disclaimer, ErrorBox, PageHeader, Severity } from "@/components/ui";
import { EmptyState } from "@/components/design";
import { IconAlert, IconCheck, IconPill, IconShield } from "@/components/Icons";
import { api } from "@/lib/api";
import type { PrescriptionDraft } from "@/lib/types";

export default function PrescriptionPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [drugs, setDrugs] = useState<string[]>([]);
  const [drugList, setDrugList] = useState<{ slug: string; name: string; drug_class: string; origin?: string }[]>([]);
  const [query, setQuery] = useState("");
  const [indication, setIndication] = useState("");
  const [age, setAge] = useState("");
  const [sex, setSex] = useState<"" | "male" | "female">("");
  const [weight, setWeight] = useState("");
  const [egfr, setEgfr] = useState("");
  const [pregnant, setPregnant] = useState(false);
  const [allergies, setAllergies] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<PrescriptionDraft | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api
      .drugs(lang)
      .then((r) => setDrugList(r.items.map((d) => ({ ...d, origin: (d as { origin?: string }).origin }))))
      .catch(() => undefined);
  }, [lang]);

  const filtered = useMemo(() => {
    const n = query.trim().toLowerCase();
    if (!n) return drugList.slice(0, 8);
    return drugList
      .filter((d) => d.name.toLowerCase().includes(n) || d.slug.includes(n))
      .slice(0, 10);
  }, [drugList, query]);

  const build = async () => {
    setBusy(true);
    setError(false);
    try {
      const payload: Parameters<typeof api.prescription>[0] = {
        drugs,
        indication: indication.trim(),
        lang,
        pregnant,
        allergies: allergies
          .split(",")
          .map((a) => a.trim())
          .filter(Boolean),
      };
      if (age.trim()) payload.age = Number(age);
      if (sex) payload.sex = sex;
      if (weight.trim()) payload.weight_kg = Number(weight);
      if (egfr.trim()) payload.egfr = Number(egfr);
      const r = await api.prescription(payload);
      setResult(r);
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  };

  const p = result?.prescription;
  const hasBlocker = (p?.blocking_issues.length ?? 0) > 0;

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "نسخه" : "Prescription" },
        ]}
        eyebrow={fa ? "نسخه دقیق" : "Precision prescription"}
        title={fa ? "ساخت نسخه ساختارمند" : "Structured Prescription Builder"}
        description={
          fa
            ? "داروها را انتخاب کنید تا پیش‌نویسی با دوز، تنظیم کلیوی/کبدی، پایش، هشدار بارداری، حساسیت و تداخل‌ها ساخته شود — برای بازبینی و امضای پزشک."
            : "Select drugs to assemble a draft with dosing, renal/hepatic notes, monitoring, pregnancy and allergy flags, and interactions — ready for clinician review and signature."
        }
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="space-y-3 lg:col-span-5">
          <div className="glass p-4">
            <label className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {fa ? "اندیکاسیون (الزامی)" : "Indication (required)"}
            </label>
            <input
              value={indication}
              onChange={(e) => setIndication(e.target.value)}
              placeholder={fa ? "مثلاً AF با CHA₂DS₂-VASc = ۴" : "e.g. AF with CHA₂DS₂-VASc = 4"}
              className="mt-1 w-full rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-[12.5px] text-slate-200 outline-none focus:border-mint-400/40"
            />

            <label className="mt-3 block text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {fa ? "داروها" : "Drugs"}
            </label>
            {drugs.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {drugs.map((s) => (
                  <button
                    key={s}
                    onClick={() => setDrugs(drugs.filter((d) => d !== s))}
                    className="inline-flex items-center gap-1 rounded-md bg-mint-500/15 px-2 py-1 text-[11px] text-mint-300 ring-1 ring-mint-400/30"
                  >
                    {drugList.find((d) => d.slug === s)?.name ?? s}
                    <span className="text-mint-400/70">×</span>
                  </button>
                ))}
              </div>
            )}
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={fa ? "جستجوی دارو برای افزودن…" : "Search to add a drug…"}
              className="mt-2 w-full rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-[12.5px] text-slate-200 outline-none focus:border-mint-400/40"
            />
            <div className="mt-1 max-h-32 space-y-0.5 overflow-y-auto">
              {filtered.map((d) => (
                <button
                  key={d.slug}
                  onClick={() => !drugs.includes(d.slug) && setDrugs([...drugs, d.slug])}
                  disabled={drugs.includes(d.slug)}
                  className="flex w-full items-center justify-between rounded px-2 py-1 text-start text-[11.5px] text-slate-400 transition hover:bg-white/[0.04] hover:text-slate-200 disabled:opacity-40"
                >
                  <span>{d.name}</span>
                  <span className="text-[10px] text-slate-600">
                    {d.origin === "herbal" ? (fa ? "گیاهی" : "herbal") : d.drug_class.split(" ")[0]}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="glass p-4">
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
              {fa ? "بیمار" : "Patient"}
            </h3>
            <div className="mt-2 grid grid-cols-3 gap-2">
              <MiniField label={fa ? "سن" : "Age"} value={age} onChange={setAge} />
              <MiniField label={fa ? "وزن (kg)" : "Weight (kg)"} value={weight} onChange={setWeight} />
              <MiniField label="eGFR" value={egfr} onChange={setEgfr} />
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-2">
              {(["male", "female"] as const).map((s) => (
                <button
                  key={s}
                  onClick={() => setSex(sex === s ? "" : s)}
                  className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium ring-1 transition ${
                    sex === s
                      ? "bg-mint-500/15 text-mint-300 ring-mint-400/30"
                      : "text-slate-400 ring-transparent hover:bg-white/[0.04]"
                  }`}
                >
                  {fa ? (s === "male" ? "مرد" : "زن") : s}
                </button>
              ))}
              <button
                onClick={() => setPregnant(!pregnant)}
                className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium ring-1 transition ${
                  pregnant
                    ? "bg-coral-500/15 text-coral-300 ring-coral-400/30"
                    : "text-slate-400 ring-transparent hover:bg-white/[0.04]"
                }`}
              >
                {fa ? "بارداری" : "Pregnant"}
              </button>
            </div>
            <input
              value={allergies}
              onChange={(e) => setAllergies(e.target.value)}
              placeholder={fa ? "حساسیت‌ها (با کاما)" : "Allergies (comma separated)"}
              className="mt-2 w-full rounded-lg border border-white/10 bg-white/[0.03] px-3 py-2 text-[12px] text-slate-200 outline-none focus:border-mint-400/40"
            />
          </div>

          <button
            onClick={build}
            disabled={busy || drugs.length === 0 || !indication.trim()}
            className="btn-primary w-full !py-2.5"
          >
            <IconPill className="h-4 w-4" />
            {busy ? (fa ? "در حال ساخت…" : "Building…") : fa ? "ساخت پیش‌نویس نسخه" : "Build prescription draft"}
          </button>
          {drugs.length === 0 && (
            <p className="text-center text-[11px] text-slate-500">
              {fa ? "حداقل یک دارو اضافه کنید." : "Add at least one drug."}
            </p>
          )}
        </div>

        <div className="space-y-3 lg:col-span-7">
          {error && (
            <EmptyState
              title={fa ? "ساخت نسخه ناموفق بود." : "Could not build the draft."}
              description={
                fa
                  ? "اتصال به API برقرار نشد. داروهای انتخاب‌شده حفظ شده‌اند."
                  : "The API could not be reached. Your selected drugs are preserved."
              }
              action={
                <button onClick={build} className="btn-ghost !py-1.5 !text-xs">
                  {fa ? "تلاش دوباره" : "Try again"}
                </button>
              }
            />
          )}
          {result?.status === "insufficient_input" && (
            <ErrorBox message={fa ? (result.message_fa ?? "") : (result.message_en ?? "")} />
          )}

          {!result && !error && (
            <div className="glass flex flex-col items-center justify-center p-10 text-center">
              <div className="grid h-14 w-14 place-items-center rounded-2xl bg-mint-500/10 ring-1 ring-mint-400/25">
                <IconShield className="h-7 w-7 text-mint-400" />
              </div>
              <p className="mt-3 max-w-md text-[12.5px] leading-relaxed text-slate-400">
                {fa
                  ? "پیش‌نویس فقط با اندیکاسیون ساخته می‌شود. جفت‌های منع‌مصرف، تکرار درمان و هشدارهای کلیوی و بارداری پیش از هر امضا نمایان می‌شوند."
                  : "A draft requires an indication. Contraindicated pairs, therapy duplication, and renal and pregnancy flags surface before anything is signed."}
              </p>
            </div>
          )}

          {result?.status === "draft" && p && (
            <>
              {hasBlocker && (
                <div className="glass border-coral-500/40 bg-coral-500/[0.07] p-4">
                  <h3 className="flex items-center gap-1.5 text-[12px] font-semibold text-coral-200">
                    <IconAlert className="h-4 w-4" />
                    {fa ? "مسدودکننده — پیش از امضا حل کنید" : "Blocking — resolve before signing"}
                  </h3>
                  <div className="mt-2 space-y-1.5">
                    {p.blocking_issues.map((b, i) => (
                      <p key={i} className="text-[11.5px] leading-relaxed text-coral-100/90">
                        <span className="font-semibold">{b.drug_a} + {b.drug_b}:</span> {fa ? b.fa : b.en}
                      </p>
                    ))}
                  </div>
                </div>
              )}

              <div className="glass p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-[10px] uppercase tracking-wider text-slate-500">{fa ? "اندیکاسیون" : "Indication"}</p>
                    <p className="text-[13px] font-semibold text-white">{p.indication}</p>
                  </div>
                  <span className="chip border-amber-400/30 bg-amber-400/10 text-amber-300">
                    {fa ? "نیازمند امضای پزشک" : "Requires clinician signature"}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[11px] text-slate-500">
                  {p.patient.age != null && <span>{fa ? "سن" : "Age"}: {p.patient.age}</span>}
                  {p.patient.sex && <span>{fa ? "جنسیت" : "Sex"}: {p.patient.sex}</span>}
                  {p.patient.weight_kg != null && <span>{fa ? "وزن" : "Weight"}: {p.patient.weight_kg} kg</span>}
                  {p.patient.egfr != null && <span>eGFR: {p.patient.egfr} ({p.patient.ckd_stage})</span>}
                  {p.patient.pregnant && <span className="text-coral-400">{fa ? "باردار" : "Pregnant"}</span>}
                </div>
              </div>

              <div className="space-y-2.5">
                {p.lines.map((line) => (
                  <div key={line.slug} className="glass p-4">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div className="min-w-0">
                        <h3 className="text-[13.5px] font-semibold text-white">
                          {line.drug}
                          {line.high_alert && (
                            <span className="ms-2 rounded bg-coral-500/15 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-coral-400">
                              {fa ? "پرخطر" : "High-alert"}
                            </span>
                          )}
                        </h3>
                        <p className="text-[11px] text-slate-500">
                          {line.drug_class}
                          {line.brand_examples.length > 0 && ` · ${line.brand_examples.join(" / ")}`}
                        </p>
                      </div>
                      <div className="flex shrink-0 gap-1">
                        {line.routes.map((r) => (
                          <span key={r} className="rounded bg-white/[0.06] px-1.5 py-0.5 text-[10px] font-medium text-slate-300">
                            {r}
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="mt-2 rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5">
                      <p className="text-[10px] uppercase tracking-wider text-slate-500">{fa ? "دوز" : "Dose"}</p>
                      <p className="mt-0.5 text-[12.5px] leading-relaxed text-slate-200">{line.dose}</p>
                      {!line.dose_translated && (
                        <p className="mt-1 text-[10px] text-amber-400">
                          {fa ? "ترجمه فارسی موجود نیست — متن انگلیسی نمایش داده می‌شود." : "Translation unavailable — showing the original."}
                        </p>
                      )}
                    </div>

                    {line.warnings.length > 0 && (
                      <div className="mt-2 space-y-1">
                        {line.warnings.map((w, i) => (
                          <p
                            key={i}
                            className={`rounded px-2 py-1 text-[11px] leading-relaxed ${
                              w.severity === "critical"
                                ? "bg-coral-500/10 text-coral-200"
                                : w.severity === "major"
                                  ? "bg-amber-500/10 text-amber-200"
                                  : "bg-white/[0.04] text-slate-400"
                            }`}
                          >
                            {fa ? w.fa : w.en}
                          </p>
                        ))}
                      </div>
                    )}

                    <div className="mt-2 grid gap-2 sm:grid-cols-2">
                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">{fa ? "تنظیم کلیوی" : "Renal"}</p>
                        <p className="mt-0.5 text-[11px] leading-relaxed text-slate-400">{line.renal_adjustment || "—"}</p>
                      </div>
                      <div>
                        <p className="text-[10px] uppercase tracking-wider text-slate-500">{fa ? "پایش" : "Monitoring"}</p>
                        <p className="mt-0.5 text-[11px] leading-relaxed text-slate-400">
                          {line.monitoring.length ? line.monitoring.join(" · ") : "—"}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {p.duplication_and_safety_warnings.length > 0 && (
                <div className="glass p-4">
                  <h3 className="text-[12px] font-semibold text-white">
                    {fa ? "هشدارهای ترکیب درمان" : "Combination safety warnings"}
                  </h3>
                  <div className="mt-2 space-y-1.5">
                    {p.duplication_and_safety_warnings.map((w, i) => (
                      <p key={i} className="text-[11.5px] leading-relaxed text-amber-200/90">
                        • {fa ? w.fa : w.en}
                      </p>
                    ))}
                  </div>
                </div>
              )}

              {p.interaction_summary.all.length > 0 && (
                <div className="glass p-4">
                  <h3 className="text-[12px] font-semibold text-white">
                    {fa ? `تداخل‌ها (${p.interaction_summary.all.length})` : `Interactions (${p.interaction_summary.all.length})`}
                  </h3>
                  <div className="mt-2 space-y-1.5">
                    {p.interaction_summary.all.map((ix) => (
                      <div key={ix.id} className="flex items-start gap-2 rounded-lg border border-white/[0.06] p-2">
                        <Severity severity={ix.severity} />
                        <div>
                          <p className="text-[11.5px] font-medium text-slate-300">{ix.drug_a} + {ix.drug_b}</p>
                          <p className="text-[11px] leading-relaxed text-slate-400">{fa ? ix.management_fa : ix.management_en}</p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {result.safety_checklist_en && (
                <div className="glass p-4">
                  <h3 className="mb-1.5 text-[12px] font-semibold text-white">{fa ? "چک‌لیست ایمنی" : "Safety checklist"}</h3>
                  <ul className="space-y-1">
                    {(fa ? result.safety_checklist_fa : result.safety_checklist_en)?.map((s, i) => (
                      <li key={i} className="flex gap-2 text-[11.5px] leading-relaxed text-slate-400">
                        <IconCheck className="mt-0.5 h-3 w-3 shrink-0 text-mint-400" />
                        {s}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              <p className="rounded-xl border border-amber-400/20 bg-amber-400/[0.04] p-3 text-[11px] leading-relaxed text-amber-200/70">
                {fa ? result.limitations_fa : result.limitations_en}
              </p>

              <Link href="/interactions" className="btn-ghost inline-flex !py-2 !text-[11.5px]">
                {fa ? "بررسی کامل تداخل‌ها" : "Full interaction checker"}
              </Link>
            </>
          )}
        </div>
      </div>
      <Disclaimer />
    </div>
  );
}

function MiniField({ label, value, onChange }: { label: string; value: string; onChange: (v: string) => void }) {
  return (
    <label className="block">
      <span className="text-[10px] uppercase tracking-wider text-slate-500">{label}</span>
      <input
        value={value}
        onChange={(e) => onChange(e.target.value)}
        inputMode="decimal"
        className="mt-0.5 w-full rounded-lg border border-white/10 bg-white/[0.03] px-2 py-1.5 text-[12px] text-slate-200 outline-none focus:border-mint-400/40"
      />
    </label>
  );
}
