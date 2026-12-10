"use client";

import { useCallback, useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type SystemStatus = {
  system: string;
  uri: string;
  status: "native" | "projection" | "not_mapped" | "not_implemented";
  detail_en: string;
  detail_fa: string;
};

type Capability = {
  implementation: {
    name: string;
    kind: string;
    is_fhir_server: boolean;
    is_fhir_conformant: boolean;
    conformance_note_en: string;
    conformance_note_fa: string;
  };
  resources: { type: string; interactions: string[]; search_params: string[] }[];
  terminology: SystemStatus[];
  crosswalk: {
    version: string;
    covered: Record<string, number>;
    rule_en: string;
    rule_fa: string;
    notes: { en: string; fa: string };
  };
  unmapped: {
    diseases_without_icd10: string[];
    procedures_without_cpt: string[];
    diseases_with_snomed: string[];
    diseases_unmapped_to_snomed: number;
    drugs_unmapped_to_rxnorm: number;
    statement_en: string;
    statement_fa: string;
  };
};

const STATUS_STYLE: Record<string, { text: string; border: string; bg: string; label: { en: string; fa: string } }> = {
  native: {
    text: "text-emerald-300",
    border: "border-emerald-400/30",
    bg: "bg-emerald-400/[0.07]",
    label: { en: "native codes", fa: "کد بومی" },
  },
  projection: {
    text: "text-sky-300",
    border: "border-sky-400/30",
    bg: "bg-sky-400/[0.07]",
    label: { en: "FHIR projection", fa: "تصویر FHIR" },
  },
  not_mapped: {
    text: "text-amber-300",
    border: "border-amber-400/30",
    bg: "bg-amber-400/[0.07]",
    label: { en: "not mapped", fa: "نگاشت‌نشده" },
  },
  not_implemented: {
    text: "text-rose-300",
    border: "border-rose-400/30",
    bg: "bg-rose-400/[0.07]",
    label: { en: "not implemented", fa: "پیاده‌سازی‌نشده" },
  },
};

/* ----------------------------------------------------------------- page */

export default function InteropPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<Capability | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showJson, setShowJson] = useState(false);
  const [sample, setSample] = useState<unknown>(null);

  const load = useCallback(() => {
    setError(null);
    api
      .interopCapability()
      .then((r) => setData(r as unknown as Capability))
      .catch(() =>
        setError(fa ? "بارگذاری قابلیت‌ها ناموفق بود." : "Could not load the capability document."),
      );
  }, [fa]);

  useEffect(() => {
    load();
  }, [load]);

  const loadSample = async () => {
    try {
      const resource = await api.fhirCondition("af");
      setSample(resource);
      setShowJson(true);
    } catch {
      setError(fa ? "دریافت نمونه ناموفق بود." : "Could not fetch the sample resource.");
    }
  };

  return (
    <div className="mx-auto max-w-[1000px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "قابلیت هم‌کنش‌پذیری" : "Interoperability"}
        title={fa ? "چه چیزی واقعاً صادر می‌شود" : "What actually exports"}
        description={
          fa
            ? "این یک سرور FHIR نیست. کدها فقط از رکورد یا crosswalk تأییدشده می‌آیند و آنچه نگاشت نشده، صریحاً اعلام می‌شود."
            : "This is not a FHIR server. Codes come only from the record or a verified crosswalk, and what is unmapped is stated plainly."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "هم‌کنش‌پذیری" : "Interoperability" },
        ]}
      />

      {error && <ErrorBox message={error} onRetry={load} />}
      {!data && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      {data && (
        <>
          {/* ----------------------------------------------- not a fhir server */}
          <div className="mb-4 rounded-xl border border-amber-400/25 bg-amber-400/[0.05] px-3.5 py-3">
            <div className="mb-1.5 flex flex-wrap items-center gap-2">
              <span className="rounded border border-amber-400/40 px-1.5 py-0.5 font-mono text-[9.5px] uppercase tracking-wider text-amber-300">
                {data.implementation.kind}
              </span>
              <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                is_fhir_server = {String(data.implementation.is_fhir_server)}
              </span>
              <span className="font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                conformant = {String(data.implementation.is_fhir_conformant)}
              </span>
            </div>
            <p className="text-[11.5px] leading-relaxed text-amber-200/85">
              {fa
                ? data.implementation.conformance_note_fa
                : data.implementation.conformance_note_en}
            </p>
          </div>

          {/* ------------------------------------------------------ terminology */}
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {fa ? "وضعیت هر سامانه اصطلاحات" : "Status of each terminology system"}
          </h2>
          <div className="mb-5 space-y-1.5">
            {data.terminology.map((system) => {
              const style = STATUS_STYLE[system.status] ?? STATUS_STYLE.not_mapped;
              return (
                <div
                  key={system.system}
                  className={`rounded-xl border px-3 py-2.5 ${style.border} ${style.bg}`}
                >
                  <div className="flex flex-wrap items-center gap-2">
                    <span className={`font-mono text-[11px] font-semibold ${style.text}`}>
                      {system.system}
                    </span>
                    <span
                      className={`rounded px-1.5 py-px font-mono text-[9px] uppercase tracking-wider ${style.text}`}
                    >
                      {fa ? style.label.fa : style.label.en}
                    </span>
                  </div>
                  <p className="mt-1 text-[10.5px] leading-relaxed text-slate-400">
                    {fa ? system.detail_fa : system.detail_en}
                  </p>
                </div>
              );
            })}
          </div>

          {/* -------------------------------------------------------- unmapped */}
          <GlassCard className="mb-4 !border-amber-400/20 !p-3.5">
            <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-amber-300">
                {fa ? "آنچه با کد استاندارد وارد نمی‌شود" : "What will not import with a standard code"}
              </h2>
              <span className="font-mono text-[10px] text-slate-500">
                crosswalk {data.crosswalk.version}
              </span>
            </div>
            <p className="text-[11.5px] leading-relaxed text-slate-300">
              {fa ? data.unmapped.statement_fa : data.unmapped.statement_en}
            </p>
            <div className="mt-2 grid gap-1.5 sm:grid-cols-3">
              <div className="rounded-lg border border-white/10 px-2 py-1.5">
                <div className="font-mono text-[15px] text-amber-300">
                  {data.unmapped.diseases_with_snomed.length}
                </div>
                <div className="text-[9.5px] text-slate-500">
                  {fa ? "بیماری با SNOMED" : "diseases with SNOMED"}
                </div>
              </div>
              <div className="rounded-lg border border-white/10 px-2 py-1.5">
                <div className="font-mono text-[15px] text-amber-300">
                  {data.unmapped.diseases_unmapped_to_snomed}
                </div>
                <div className="text-[9.5px] text-slate-500">
                  {fa ? "بیماری بدون SNOMED" : "diseases without SNOMED"}
                </div>
              </div>
              <div className="rounded-lg border border-white/10 px-2 py-1.5">
                <div className="font-mono text-[15px] text-amber-300">
                  {data.unmapped.drugs_unmapped_to_rxnorm}
                </div>
                <div className="text-[9.5px] text-slate-500">
                  {fa ? "دارو بدون RxNorm" : "drugs without RxNorm"}
                </div>
              </div>
            </div>
            <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
              {fa ? data.crosswalk.rule_fa : data.crosswalk.rule_en}
            </p>
          </GlassCard>

          {/* --------------------------------------------------- resources */}
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {fa ? "منابع صادرشده" : "Exported resources"}
          </h2>
          <div className="mb-3 grid gap-2 sm:grid-cols-2">
            {data.resources.map((resource) => (
              <div
                key={resource.type}
                className="rounded-xl border px-3 py-2.5"
                style={{ borderColor: "var(--glass-border)" }}
              >
                <div className="font-mono text-[11.5px] text-slate-200">{resource.type}</div>
                <div className="mt-1 text-[10px] text-slate-500">
                  {resource.interactions.join(", ")}
                </div>
                {resource.search_params.length === 0 && (
                  <div className="mt-0.5 font-mono text-[9.5px] text-slate-600">
                    {fa ? "بدون پارامتر جست‌وجو" : "no search parameters"}
                  </div>
                )}
              </div>
            ))}
          </div>

          <button
            onClick={loadSample}
            className="rounded-lg border border-brand-cyan/30 bg-brand-cyan/[0.07] px-3 py-1.5 text-[11.5px] text-brand-cyan transition hover:bg-brand-cyan/15"
          >
            {fa ? "نمایش یک منبع Condition واقعی" : "Show a real Condition resource"}
          </button>

          {showJson && sample !== null && (
            <pre className="mt-2 max-h-80 overflow-auto rounded-xl border bg-black/30 p-3 font-mono text-[10px] leading-relaxed text-slate-400"
                 style={{ borderColor: "var(--glass-border)" }}>
              {JSON.stringify(sample, null, 2)}
            </pre>
          )}
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
