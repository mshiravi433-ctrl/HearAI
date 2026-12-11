"use client";

import { useEffect, useRef, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { LoadingSkeleton } from "@/components/design";
import { dermIntel, type ImageAnalysis } from "@/lib/derm-intel-api";

/**
 * Image intelligence.
 *
 * This page analyses image *quality*, not disease. The upload result always
 * carries `diagnosis_available: false` and a reason. There is deliberately no
 * "likely diagnosis" field to render, so no amount of UI work can invent one.
 * The image is posted in memory and never stored.
 */

export default function ImageIntelPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const inputRef = useRef<HTMLInputElement>(null);
  const [analysis, setAnalysis] = useState<ImageAnalysis | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function onFile(file: File | undefined) {
    if (!file) return;
    setBusy(true);
    setError("");
    setAnalysis(null);
    setPreview((old) => {
      if (old) URL.revokeObjectURL(old);
      return URL.createObjectURL(file);
    });
    try {
      setAnalysis(await dermIntel.analyseImage(file));
    } catch {
      setError(fa ? "تحلیل تصویر ناموفق بود." : "Image analysis failed.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش تصویر" : "Image intelligence"}
        title={fa ? "تحلیل کیفیت تصویر" : "Image quality analysis"}
        description={
          fa
            ? "این ابزار کیفیت عکس را می‌سنجد تا بدانید برای بازبینی قابل استفاده است یا نه. تشخیص نمی‌دهد و نمی‌تواند بدهد."
            : "This measures whether a photograph is usable for review. It does not diagnose, and cannot be made to."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "تصویر" : "Images" }]}
      />

      <div className="glass p-4">
        <div className="mb-2 rounded-lg border border-amber-500/25 bg-amber-500/[0.05] p-2.5">
          <p className="text-[10.5px] leading-relaxed text-amber-200/75">
            {fa
              ? "هیچ تشخیصی از تصویر صادر نمی‌شود. تحلیل، تنها ویژگی‌های کیفی قابل سنجش را گزارش می‌کند و تصمیم بالینی با پزشک است."
              : "No diagnosis is produced from an image. The analysis reports measurable quality properties only; clinical judgement stays with the clinician."}
          </p>
        </div>

        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          className="hidden"
          onChange={(e) => onFile(e.target.files?.[0])}
        />
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={busy}
          className="rounded-md border border-dashed border-white/20 px-4 py-6 text-center text-[11.5px] text-slate-400 transition hover:border-white/35 hover:text-slate-200 disabled:opacity-40 w-full"
        >
          {busy ? (fa ? "در حال تحلیل…" : "Analyzing…") : fa ? "انتخاب تصویر (در حافظه پردازش می‌شود)" : "Choose an image (processed in memory)"}
        </button>
      </div>

      {error && <ErrorBox message={error} />}

      {preview && (
        <div className="mt-4 grid gap-4 md:grid-cols-2">
          <div className="glass overflow-hidden p-2">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={preview} alt="" className="max-h-[380px] w-full rounded object-contain" />
          </div>
          <div className="space-y-2.5">
            {!analysis && busy && <LoadingSkeleton rows={3} />}
            {analysis && !analysis.ok && (
              <ErrorBox message={analysis.error_en ?? "Could not read the image."} />
            )}
            {analysis && analysis.ok && analysis.quality && (
              <>
                <div className="glass p-4">
                  <div className="mb-2 flex items-center justify-between">
                    <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      {fa ? "قابلیت استفاده" : "Usability"}
                    </h3>
                    <span
                      className={`rounded border px-2 py-0.5 text-[10px] ${
                        analysis.quality.usable_for_review
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300"
                          : "border-rose-500/30 bg-rose-500/10 text-rose-300"
                      }`}
                    >
                      {analysis.quality.usable_for_review ? (fa ? "قابل استفاده" : "usable") : fa ? "ناکافی" : "insufficient"}
                    </span>
                  </div>
                  <div className="grid grid-cols-2 gap-2">
                    {[
                      [fa ? "ابعاد" : "Dimensions", `${analysis.quality.width}×${analysis.quality.height}`],
                      [fa ? "مگاپیکسل" : "Megapixels", analysis.quality.megapixels.toFixed(1)],
                      [fa ? "روشنایی" : "Brightness", analysis.quality.brightness.toFixed(0)],
                      [fa ? "کنتراست" : "Contrast", analysis.quality.contrast.toFixed(0)],
                      [fa ? "تیزی" : "Sharpness", analysis.quality.sharpness.toFixed(1)],
                      [fa ? "رنگ‌افتادگی" : "Colour cast", analysis.quality.colour_cast.toFixed(1)],
                    ].map(([k, v]) => (
                      <div key={k}>
                        <div className="text-[9px] uppercase tracking-wider text-slate-600">{k}</div>
                        <div className="font-mono text-[11px] text-slate-200">{v}</div>
                      </div>
                    ))}
                  </div>
                  <p className="mt-2 text-[9px] italic leading-relaxed text-slate-600">
                    {fa ? analysis.quality.method_fa : analysis.quality.method_en}
                  </p>
                </div>

                {analysis.issues && analysis.issues.length > 0 && (
                  <div className="glass p-4">
                    <h3 className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      {fa ? "چه چیزی را بهتر کنید" : "What to improve"}
                    </h3>
                    {analysis.issues.map((it, i) => (
                      <div key={i} className="mb-1.5 rounded border border-white/5 bg-white/[0.015] p-2">
                        <div className="flex items-center gap-1.5">
                          <span
                            className={`rounded px-1 py-0.5 text-[8.5px] ${
                              it.severity === "blocking" ? "bg-rose-500/15 text-rose-300" : "bg-amber-500/15 text-amber-300"
                            }`}
                          >
                            {it.severity}
                          </span>
                          <span className="text-[10.5px] text-slate-300">{fa ? it.fa : it.en}</span>
                        </div>
                        <p className="mt-1 text-[10px] leading-relaxed text-slate-500">{fa ? it.fix_fa : it.fix_en}</p>
                      </div>
                    ))}
                  </div>
                )}

                <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
                  <p className="text-[9.5px] uppercase tracking-wider text-slate-600">
                    {fa ? "چرا تشخیص ممکن نیست" : "Why no diagnosis"}
                  </p>
                  <p className="mt-1 text-[10.5px] leading-relaxed text-slate-400">
                    {fa ? analysis.diagnosis_unavailable_reason_fa : analysis.diagnosis_unavailable_reason_en}
                  </p>
                  {analysis.privacy_en && (
                    <p className="mt-1.5 text-[9.5px] text-slate-600">{analysis.privacy_en}</p>
                  )}
                </div>
              </>
            )}
          </div>
        </div>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
