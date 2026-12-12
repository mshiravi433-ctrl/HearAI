"use client";

/**
 * THE PROVIDER PANEL.
 *
 * One rule governs this component: it must never make a model look more
 * trustworthy than it is. In a clinical teaching tool the failure mode is not an
 * ugly panel — it is a green "AI connected" badge that a trainee reads as "this
 * has been checked".
 *
 * So the panel is ordered by what a reader should know first:
 *
 *   1. What the model is permitted to do (Google's card forbids diagnosis,
 *      management, treatment and clinical calculation outright).
 *   2. Whether it is doing anything at all right now.
 *   3. What it does when it is on — it explains retrieved sources; it is never
 *      the source of a fact.
 *   4. What it cannot do, named individually.
 *
 * The "test connection" button exists because `configured` and `working` are
 * different claims and only one of them is worth anything to an operator. Its
 * success message deliberately says what it does *not* prove.
 */

import { useState } from "react";
import type { AiStatus, MedGemmaStatus } from "@/lib/types";
import { api } from "@/lib/api";

type VerifyResponse = Awaited<ReturnType<typeof api.aiVerify>>;

function Row({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="flex items-baseline justify-between gap-3 border-t border-white/6 py-1 first:border-t-0">
      <span className="text-[11px] text-fg-muted">{label}</span>
      <span className="font-mono text-[11px] tabular-nums text-fg-strong" dir="ltr">
        {value}
      </span>
    </div>
  );
}

export function ProviderPanel({ status, lang }: { status: AiStatus; lang: "en" | "fa" }) {
  const fa = lang === "fa";
  const mg: MedGemmaStatus | undefined = status.medgemma;
  const [verify, setVerify] = useState<VerifyResponse | null>(null);
  const [busy, setBusy] = useState(false);

  // If the API build predates the provider block, say so rather than rendering
  // a panel that implies the provider is absent.
  if (!mg) {
    return (
      <div className="glass p-4 text-xs text-fg-muted">
        {fa
          ? "این نسخهٔ API اطلاعات ارائه‌دهنده را برنمی‌گرداند."
          : "This API build does not report provider details."}
      </div>
    );
  }

  const live = mg.enabled;
  const modelName = fa && mg.model.label_fa ? mg.model.label_fa : mg.model.label_en ?? mg.model.id;

  async function runVerify() {
    setBusy(true);
    try {
      setVerify(await api.aiVerify());
    } catch {
      setVerify(null);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="glass overflow-hidden" aria-labelledby="provider-heading">
      <header className="border-b border-white/8 bg-white/[0.03] px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <h3 id="provider-heading" className="text-sm font-semibold text-fg-strong">
            {fa ? "ارائه‌دهندهٔ مدل" : "Model provider"}
          </h3>
          <span className="chip font-mono text-[10px]">MedGemma</span>
          <span
            className={`chip text-[10px] ${
              live
                ? "border-mint-400/30 text-mint-300"
                : "border-amberish-500/30 text-amberish-400"
            }`}
          >
            {live
              ? fa
                ? "فعال"
                : "enabled"
              : fa
                ? "غیرفعال — بدون مدل زبانی"
                : "disabled — no language model"}
          </span>
          <span className="ml-auto font-mono text-[10px] text-fg-muted" dir="ltr">
            {mg.model.id}
          </span>
        </div>
        <p className="mt-1.5 text-[11px] leading-relaxed text-fg">
          {fa ? mg.role_fa : mg.role_en}
        </p>
      </header>

      <div className="space-y-3 px-4 py-3">
        {/* 1. The permitted use, first, because it bounds everything below. */}
        <div className="rounded border border-amber-400/25 bg-amber-400/[0.06] px-2.5 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-300/90">
            {fa ? "کاربرد مجاز — از کارت مدل" : "Permitted use — from the model card"}
          </p>
          <p className="mt-0.5 text-[11px] leading-relaxed text-fg">
            {fa ? mg.intended_use_fa : mg.intended_use_en}
          </p>
        </div>

        {/* 2. Specifications, or an honest "unknown model id". */}
        <div>
          <h4 className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "مشخصات" : "Specifications"}
          </h4>
          {mg.model.recognised ? (
            <div>
              <Row label={fa ? "مدل" : "Model"} value={modelName} />
              <Row label={fa ? "پارامترها" : "Parameters"} value={mg.model.params ?? "—"} />
              <Row
                label={fa ? "پنجرهٔ زمینه" : "Context window"}
                value={`${((mg.model.context ?? 0) / 1000).toFixed(0)}K tokens`}
              />
              <Row
                label={fa ? "ورودی‌ها" : "Inputs"}
                value={(fa ? mg.model.modalities_fa : mg.model.modalities_en) ?? "—"}
              />
              <Row
                label={fa ? "دمای نمونه‌گیری" : "Temperature"}
                value={`${mg.sampling.temperature} · top_p ${mg.sampling.top_p} · top_k ${mg.sampling.top_k}`}
              />
            </div>
          ) : (
            <p className="text-[11px] leading-relaxed text-fg-muted">
              {fa ? mg.model.note_fa : mg.model.note_en}
            </p>
          )}
        </div>

        {/* 3. Vision: capability vs permission, stated explicitly. */}
        <div className="rounded border border-white/10 bg-white/[0.03] px-2.5 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "تصویر: خاموش" : "Images: off"}
          </p>
          <p className="mt-0.5 text-[11px] leading-relaxed text-fg">
            {fa ? mg.vision_reason_fa : mg.vision_reason_en}
          </p>
        </div>

        {/* 4. The limitations, individually. */}
        <div>
          <h4 className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "محدودیت‌های نام‌برده‌شده" : "Named limitations"}
          </h4>
          <ul className="space-y-1">
            {(fa ? mg.limits_fa : mg.limits_en).map((l, i) => (
              <li key={i} className="flex gap-2 text-[11px] leading-relaxed text-fg">
                <span aria-hidden className="mt-[6px] h-1 w-1 shrink-0 rounded-full bg-amber-400/60" />
                <span>{l}</span>
              </li>
            ))}
          </ul>
        </div>

        {/* 5. The check: configuration is not evidence. */}
        <div className="rounded border border-white/10 px-2.5 py-2">
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={runVerify}
              disabled={busy}
              className="btn-ghost !px-2.5 !py-1 !text-[11px] disabled:opacity-50"
            >
              {busy
                ? fa
                  ? "در حال بررسی…"
                  : "Checking…"
                : fa
                  ? "آزمایش اتصال"
                  : "Test connection"}
            </button>
            <span className="text-[10px] text-fg-muted">
              {fa
                ? "پیکربندی، مدرک نیست — یک درخواست کوچک می‌فرستد."
                : "Configuration is not evidence — this sends one small request."}
            </span>
          </div>
          {verify && (
            <div className="mt-2">
              <p
                className={`text-[11px] font-medium ${
                  verify.ok ? "text-mint-300" : "text-amberish-400"
                }`}
              >
                {fa ? verify.detail_fa : verify.detail_en}
              </p>
              <p className="mt-1 text-[10px] leading-relaxed text-fg-muted">
                {fa ? verify.does_not_prove_fa : verify.does_not_prove_en}
              </p>
            </div>
          )}
        </div>

        <p className="text-[10px] leading-relaxed text-fg-muted">
          {fa ? mg.citation_fa : mg.citation_en}
        </p>
      </div>
    </section>
  );
}
