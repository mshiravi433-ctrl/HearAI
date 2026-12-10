"use client";

import { useMemo, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { ECGAnalysis, EcgUpload } from "@/lib/types";
import { PageHeader, Disclaimer, Severity, EmergencyBanner } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { EcgWaveform } from "@/components/charts";
import { GlassCard } from "@/components/design";
import { IconActivity, IconAlert, IconCheck, IconUpload, IconX } from "@/components/Icons";

const RHYTHMS = [
  { value: "sinus", en: "Sinus rhythm", fa: "ریتم سینوسی" },
  { value: "irregular", en: "Irregular rhythm", fa: "ریتم نامنظم" },
  { value: "tachycardia", en: "Tachycardia", fa: "تاکی‌کاردی" },
  { value: "bradycardia", en: "Bradycardia", fa: "برادی‌کاردی" },
];

const AXES = [
  { value: "normal", en: "Normal axis", fa: "محور طبیعی" },
  { value: "left", en: "Left axis", fa: "محور چپ" },
  { value: "right", en: "Right axis", fa: "محور راست" },
];

export default function ECGPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [form, setForm] = useState({
    heart_rate: "72",
    pr_ms: "160",
    qrs_ms: "90",
    qt_ms: "400",
    sex: "male" as "male" | "female",
    rhythm: "sinus",
    axis: "normal",
    st_deviation_mm: "0",
    t_inversion: false,
    quality: "0.9",
  });
  const [result, setResult] = useState<ECGAnalysis | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(false);
  const [upload, setUpload] = useState<EcgUpload | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadErr, setUploadErr] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  // Digitised samples the clinician pastes in. The API refuses raw waveforms
  // (no validated signal model), so this is a *plotter*: it draws exactly the
  // numbers supplied and makes no measurement or rhythm claim of its own.
  const [traceText, setTraceText] = useState("");
  const trace = useMemo(() => {
    const nums = traceText
      .split(/[\s,;]+/)
      .filter(Boolean)
      .map(Number);
    if (!nums.length || nums.some((n) => !Number.isFinite(n))) return [];
    return nums.slice(0, 6000);
  }, [traceText]);
  const traceInvalid =
    traceText.trim().length > 0 && trace.length === 0;

  async function onFile(file: File) {
    setUploading(true);
    setUploadErr(null);
    setUpload(null);
    try {
      setUpload(await api.ecgUpload(file));
    } catch {
      setUploadErr(fa ? "بارگذاری تصویر ناموفق بود." : "Image upload failed.");
    } finally {
      setUploading(false);
    }
  }

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(false);
    try {
      const payload: Record<string, unknown> = {
        sex: form.sex,
        rhythm: form.rhythm,
        axis: form.axis,
        t_inversion: form.t_inversion,
      };
      const numeric = ["heart_rate", "pr_ms", "qrs_ms", "qt_ms", "st_deviation_mm", "quality"] as const;
      for (const k of numeric) {
        const v = form[k];
        if (v !== "") payload[k] = Number(v);
      }
      setResult(await api.ecg(payload));
    } catch {
      setError(true);
      setResult(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "نوار قلب" : "ECG" },
        ]}
        eyebrow={fa ? "ECG Engine" : "ECG engine"}
        title={fa ? "تحلیل قاعده‌محور نوار قلب" : "ECG Rule Analysis"}
        description={
          fa
            ? "فواصل اندازه‌گیری‌شده را وارد کنید تا قواعد شفاف و قابل ممیزی اعمال شود. تحلیل سیگنال خام نیازمند مدل اعتبارسنجی‌شده است و در این نسخه ارائه نمی‌شود."
            : "Enter clinically measured intervals to apply transparent, auditable rules. Raw waveform analysis requires a validated model and is not offered in this build."
        }
      />

      {/* ---- image upload: quality & geometry only, never a rhythm claim ---- */}
      <div className="mb-4 card p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-[13px] font-semibold text-white">
              {fa ? "بارگذاری تصویر نوار قلب" : "Upload an ECG image"}
            </h2>
            <p className="mt-0.5 max-w-xl text-[11.5px] leading-relaxed text-slate-500">
              {fa
                ? "این بخش فقط کیفیت تصویر و مقیاس شبکه را می‌سنجد. تشخیص ریتم یا ایسکمی از پیکسل انجام نمی‌شود — برای تحلیل واقعی، فواصل را در فرم پایین وارد کنید."
                : "This checks image quality and grid scale only. No rhythm or ischaemia is read from pixels — for real analysis, enter the intervals in the form below."}
            </p>
          </div>
          <div className="flex gap-2">
            {upload && (
              <button onClick={() => setUpload(null)} className="chip" aria-label={fa ? "بستن" : "Clear"}>
                <IconX className="h-3 w-3" />
              </button>
            )}
            <button
              onClick={() => fileRef.current?.click()}
              disabled={uploading}
              className="chip hover:border-mint-400/40 hover:text-mint-300 disabled:opacity-40"
            >
              <IconUpload className="me-1 h-3 w-3" />
              {uploading
                ? fa
                  ? "در حال بررسی…"
                  : "Checking…"
                : fa
                  ? "انتخاب تصویر"
                  : "Choose image"}
            </button>
            <input
              ref={fileRef}
              type="file"
              accept="image/png,image/jpeg,image/webp"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) onFile(f);
                e.target.value = "";
              }}
            />
          </div>
        </div>

        {uploadErr && <p className="mt-2 text-[11.5px] text-coral-400">{uploadErr}</p>}

        {upload && (
          <div className="mt-3 space-y-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <span
                className={`chip ${
                  upload.accepted
                    ? "border-mint-400/30 text-mint-300"
                    : "border-coral-500/40 text-coral-400"
                }`}
              >
                {upload.accepted
                  ? fa
                    ? `کیفیت: ${upload.quality}`
                    : `Quality: ${upload.quality}`
                  : fa
                    ? "رد شد"
                    : "Rejected"}
              </span>
              {upload.dimensions && (
                <span className="chip font-mono text-[10px]">
                  {upload.dimensions.width}×{upload.dimensions.height}
                </span>
              )}
              {upload.grid_calibration && (
                <span className="chip border-mint-400/25 text-[10px] text-mint-300">
                  {fa ? "شبکه کالیبره شد" : "Grid calibrated"}:{" "}
                  {upload.grid_calibration.ms_per_small_square} ms/mm
                </span>
              )}
              <span className="chip border-amberish-500/25 text-[10px] text-amberish-400">
                {fa ? "بدون تفسیر ریتم" : "No rhythm interpretation"}
              </span>
            </div>

            {(fa ? upload.problems_fa : upload.problems_en).length > 0 && (
              <ul className="space-y-0.5">
                {(fa ? upload.problems_fa : upload.problems_en).map((pr) => (
                  <li key={pr} className="flex gap-1.5 text-[11px] text-coral-300/90">
                    <IconAlert className="mt-0.5 h-3 w-3 shrink-0" />
                    {pr}
                  </li>
                ))}
              </ul>
            )}

            <ul className="space-y-0.5 border-t border-white/[0.06] pt-2">
              {(fa ? upload.next_steps_fa : upload.next_steps_en).map((st) => (
                <li key={st} className="flex gap-1.5 text-[11px] leading-relaxed text-slate-400">
                  <span className="text-mint-400/70">→</span>
                  {st}
                </li>
              ))}
            </ul>
            <p className="text-[10.5px] leading-relaxed text-slate-600">{upload.why_not_assessed}</p>
            <p className="font-mono text-[9.5px] text-slate-700">SHA-256 {upload.sha256.slice(0, 16)}…</p>
          </div>
        )}
      </div>

      {result?.status === "emergency-flag" && (
        <div className="mb-4">
          <EmergencyBanner
            text={fa ? result.next_steps_fa : result.next_steps_en}
          />
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-12">
        <form onSubmit={run} className="glass p-5 lg:col-span-5">
          <div className="grid grid-cols-2 gap-3">
            {[
              ["heart_rate", "Heart rate (bpm)", "ضربان (bpm)", "40", "220"],
              ["pr_ms", "PR interval (ms)", "فاصله PR (ms)", "80", "320"],
              ["qrs_ms", "QRS duration (ms)", "مدت QRS (ms)", "50", "220"],
              ["qt_ms", "QT interval (ms)", "فاصله QT (ms)", "200", "680"],
              ["st_deviation_mm", "ST deviation (mm)", "انحراف ST (mm)", "-5", "5"],
              ["quality", "Signal quality (0–1)", "کیفیت سیگنال (۰ تا ۱)", "0", "1"],
            ].map(([key, en, faLabel, min, max]) => (
              <div key={key}>
                <label className="label">{fa ? faLabel : en}</label>
                <input
                  className="field"
                  type="number"
                  min={min}
                  max={max}
                  step={key === "quality" ? "0.05" : "1"}
                  value={form[key as keyof typeof form] as string}
                  onChange={(e) => setForm({ ...form, [key]: e.target.value })}
                />
              </div>
            ))}
            <div>
              <label className="label">{fa ? "جنسیت" : "Sex"}</label>
              <select className="field" value={form.sex} onChange={(e) => setForm({ ...form, sex: e.target.value as "male" | "female" })}>
                <option value="male">{fa ? "مرد" : "Male"}</option>
                <option value="female">{fa ? "زن" : "Female"}</option>
              </select>
            </div>
            <div>
              <label className="label">{fa ? "ریتم" : "Rhythm"}</label>
              <select className="field" value={form.rhythm} onChange={(e) => setForm({ ...form, rhythm: e.target.value })}>
                {RHYTHMS.map((r) => <option key={r.value} value={r.value}>{fa ? r.fa : r.en}</option>)}
              </select>
            </div>
            <div>
              <label className="label">{fa ? "محور" : "Axis"}</label>
              <select className="field" value={form.axis} onChange={(e) => setForm({ ...form, axis: e.target.value })}>
                {AXES.map((a) => <option key={a.value} value={a.value}>{fa ? a.fa : a.en}</option>)}
              </select>
            </div>
            <label className="col-span-2 flex cursor-pointer items-center justify-between rounded-xl border border-white/10 bg-ink-950/50 px-3.5 py-2.5">
              <span className="text-[12.5px] text-slate-300">{fa ? "معکوس شدن موج T" : "T-wave inversion"}</span>
              <input
                type="checkbox"
                className="h-4 w-4 accent-mint-500"
                checked={form.t_inversion}
                onChange={(e) => setForm({ ...form, t_inversion: e.target.checked })}
              />
            </label>
          </div>
          <button type="submit" className="btn-primary mt-4 w-full" disabled={loading}>
            <IconActivity className="h-[18px] w-[18px]" />
            {loading ? (fa ? "تحلیل…" : "Analysing…") : fa ? "تحلیل نوار" : "Analyse ECG"}
          </button>
          <p className="mt-3 text-[11px] leading-relaxed text-slate-500">
            {fa
              ? "این ابزار آموزشی است و جایگزین تفسیر پزشک یا مدل اعتبارسنجی‌شده نیست."
              : "Educational tool only — not a substitute for clinician interpretation or a validated model."}
          </p>
        </form>

        <div className="space-y-4 lg:col-span-7">
          {loading && <LoadingSkeleton rows={3} />}
          {error && (
            <EmptyState
              title={fa ? "تحلیل ناموفق بود" : "Analysis failed"}
              description={
                fa
                  ? "موتور نتوانست پاسخ دهد. مقادیر را بررسی و دوباره تلاش کنید."
                  : "The engine did not respond. Check the values and try again."
              }
              action={
                <button type="button" onClick={() => setError(false)} className="btn-ghost !py-1.5 !text-xs">
                  {fa ? "تأیید" : "Dismiss"}
                </button>
              }
            />
          )}
          {!result && !loading && (
            <div className="glass flex min-h-52 flex-col items-center justify-center p-8 text-center">
              <IconActivity className="h-8 w-8 text-slate-700" />
              <p className="mt-3 text-sm text-slate-500">
                {fa ? "فواصل را وارد و تحلیل را اجرا کنید." : "Enter intervals and run the analysis."}
              </p>
            </div>
          )}
          {result && (
            <div className="space-y-3">
              <div className="glass p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    {result.status === "emergency-flag" ? (
                      <IconAlert className="h-5 w-5 text-coral-400" />
                    ) : (
                      <IconCheck className="h-5 w-5 text-mint-400" />
                    )}
                    <p className="text-sm font-semibold text-white">
                      {result.status === "emergency-flag" ? (fa ? "هشدار اورژانسی" : "Emergency flag") : fa ? "تحلیل کامل شد" : "Analysis complete"}
                    </p>
                  </div>
                  <span className="chip">
                    {fa ? "اطمینان" : "Confidence"} {(result.confidence * 100).toFixed(0)}%
                  </span>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4">
                  {[
                    ["QTc (Bazett)", result.intervals.qtc_bazett_ms],
                    ["QTc (Fridericia)", result.intervals.qtc_fridericia_ms],
                    ["QRS", result.intervals.qrs_ms],
                    ["PR", result.intervals.pr_ms],
                  ].map(([k, v]) => (
                    <div key={String(k)} className="rounded-lg bg-white/[0.03] p-2.5">
                      <p className="text-[10px] uppercase tracking-wider text-slate-500">{k}</p>
                      <p className="text-[13px] font-semibold tabular-nums text-white">{v ?? "—"}</p>
                    </div>
                  ))}
                </div>
              </div>

              {result.rhythms.length > 0 && (
                <div className="glass p-4">
                  <h3 className="text-[13px] font-semibold text-white">{fa ? "ریتم" : "Rhythm"}</h3>
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {result.rhythms.map((r) => (
                      <span key={r.code} className="chip">{fa ? r.fa : r.en}</span>
                    ))}
                  </div>
                </div>
              )}

              {result.findings.length > 0 && (
                <div className="glass p-4">
                  <h3 className="text-[13px] font-semibold text-white">{fa ? "یافته‌ها" : "Findings"}</h3>
                  <ul className="mt-2 space-y-2">
                    {result.findings.map((f) => (
                      <li key={f.code} className="flex items-start justify-between gap-3 rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5">
                        <span className="text-[12.5px] leading-relaxed text-slate-300">{fa ? f.fa : f.en}</span>
                        {f.severity && <Severity severity={f.severity} />}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {result.flags.length > 0 && (
                <div className="rounded-xl border border-amberish-500/20 bg-amberish-500/[0.05] p-3">
                  {result.flags.map((f) => (
                    <p key={f} className="text-[11.5px] leading-relaxed text-amberish-400/90">• {f}</p>
                  ))}
                </div>
              )}

              <div className="glass p-4">
                <h3 className="text-[13px] font-semibold text-white">{fa ? "گام‌های بعدی" : "Next steps"}</h3>
                <p className="mt-1.5 text-[12.5px] leading-relaxed text-slate-300">
                  {fa ? result.next_steps_fa : result.next_steps_en}
                </p>
                <p className="mt-2 text-[11px] text-slate-500">{fa ? result.disclaimer_fa : result.disclaimer_en}</p>
                <p className="mt-1 text-[11px] text-slate-600">
                  {fa ? "کیفیت سیگنال" : "Quality"}: {result.quality.grade} ({result.quality.score})
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
      {/* ---- trace plotter: user-supplied samples, plotted verbatim ---- */}
      <section className="mt-5" aria-labelledby="trace-plotter">
        <GlassCard className="p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 id="trace-plotter" className="text-[13px] font-semibold text-fg-strong">
                {fa ? "نمایش نوار دیجیتال‌شده" : "Plot a digitised trace"}
              </h2>
              <p className="mt-0.5 max-w-2xl text-[11.5px] leading-relaxed text-fg-muted">
                {fa
                  ? "نمونه‌های ولتاژ خود را (میلی‌ولت، با فاصله از هم جدا) جای‌گذاری کنید. این ابزار فقط رسم می‌کند؛ فاصله‌ها را اندازه نمی‌گیرد و ریتم را تشخیص نمی‌دهد."
                  : "Paste your own voltage samples (in mV, space-separated). This is a plotter only — it measures no intervals and diagnoses no rhythm."}
              </p>
            </div>
            {trace.length > 0 && (
              <span className="chip border-mint-400/40 text-mint-300">
                {trace.length} {fa ? "نمونه" : "samples"}
              </span>
            )}
          </div>

          <label htmlFor="trace-input" className="mt-3 block text-[10px] font-semibold uppercase tracking-[0.14em] text-fg-muted">
            {fa ? "نمونه‌ها (mV)" : "Samples (mV)"}
          </label>
          <textarea
            id="trace-input"
            value={traceText}
            onChange={(e) => setTraceText(e.target.value)}
            rows={3}
            dir="ltr"
            spellCheck={false}
            placeholder="0.00 0.01 0.03 0.12 0.48 0.20 -0.22 …"
            className="mt-1 w-full rounded-xl border border-white/10 bg-black/25 p-3 font-mono text-[11.5px] text-fg outline-none focus:border-accent/50"
          />

          {traceInvalid && (
            <p role="alert" className="mt-1.5 text-[11px] text-critical">
              {fa
                ? "ورودی شامل مقدار غیرعددی است. فقط اعداد را وارد کنید."
                : "Input contains a non-numeric value. Enter numbers only."}
            </p>
          )}

          {trace.length > 0 ? (
            <div className="mt-3">
              <EcgWaveform samples={trace} label={fa ? "نمای نوار ورودی" : "Your trace"} />
            </div>
          ) : (
            !traceInvalid && (
              <p className="mt-3 rounded-xl border border-dashed p-4 text-center text-[11.5px] text-fg-muted" style={{ borderColor: "var(--glass-border-strong)" }}>
                {fa
                  ? "برای شروع، نمونه‌های ولتاژ را جای‌گذاری کنید."
                  : "Paste voltage samples to start plotting."}
              </p>
            )
          )}
        </GlassCard>
      </section>

      <Disclaimer />
    </div>
  );
}
