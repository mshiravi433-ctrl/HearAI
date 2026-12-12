"use client";

/**
 * How the seven sections were produced.
 *
 * Collapsed by default and never collapsed away: a reader who trusts the answer
 * needs to be able to see which sources were asked, which answered, and which
 * step did what. The panel is a log, so it shows *skipped* steps too — a step
 * that did not run is the most informative thing in the list when a section is
 * empty.
 *
 * This is deliberately not a spinner or a progress bar. Nothing here is
 * estimated or animated; every row is a fact the server reported after the fact.
 */

import { useState } from "react";
import type { DossierRoute, Provider } from "@/lib/types";

type Lang = "en" | "fa";

/** Human names for the ids the API reports, so the panel does not show `ncbi_eutils`. */
const PROVIDER_LABEL: Record<string, string> = {
  ncbi_eutils: "NCBI E-utilities",
  ncbi_statpearls: "StatPearls",
  europepmc: "Europe PMC",
  pubmed: "PubMed",
  openfda_label: "openFDA",
  rxnorm: "RxNorm",
  pubchem: "PubChem",
  clinicaltrials: "ClinicalTrials.gov",
  dailymed: "DailyMed",
  medlineplus_connect: "MedlinePlus",
  who_gho: "WHO GHO",
  cochrane: "Cochrane",
  nice: "NICE",
  crossref: "Crossref",
  openalex: "OpenAlex",
  ihme_gbd: "IHME GBD",
  lactmed: "LactMed",
  isic_archive: "ISIC Archive",
  dermnet: "DermNet NZ",
  merck_manual: "Merck Manual",
  arupconsult: "ARUP Consult",
  pathologyoutlines: "Pathology Outlines",
  uptodate: "UpToDate",
  dynamed: "DynaMed",
  bmj_best_practice: "BMJ Best Practice",
  who_icd: "WHO ICD-11",
  iran_fda: "Iran FDA",
};

const STEP_LABEL: Record<string, { en: string; fa: string }> = {
  resolve: { en: "Resolve the disease", fa: "تشخیص بیماری" },
  specialty: { en: "Attach the specialty", fa: "تعیین تخصص" },
  route_providers: { en: "Select providers", fa: "انتخاب منابع" },
  "section:summary": { en: "خلاصه — summary", fa: "خلاصه بیماری" },
  "section:epidemiology": { en: "Epidemiology", fa: "اپیدمیولوژی" },
  "section:treatment": { en: "Treatment", fa: "پروتکل درمانی" },
  "section:histopathology": { en: "Histopathology", fa: "بافت‌شناسی" },
  "section:laboratory": { en: "Laboratory", fa: "آزمایشات بیماری" },
  "section:special_populations": { en: "Special populations", fa: "گروه‌های خاص" },
  "section:images": { en: "Images", fa: "عکس" },
  verify_sources: { en: "Verify sources", fa: "تأیید منابع" },
  provenance: { en: "Attach provenance", fa: "ثبت منشأ" },
};

export function DossierRoutePanel({
  route,
  lang,
  registry,
}: {
  route: DossierRoute;
  lang: Lang;
  registry?: Provider[];
}) {
  const fa = lang === "fa";
  const [open, setOpen] = useState(false);

  const statusOf = (id: string) =>
    registry?.find((p) => p.id === id)?.status ?? null;

  return (
    <div className="mt-1.5 overflow-hidden rounded-lg border border-black/10 dark:border-white/10">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2 px-2.5 py-1.5 text-left transition hover:bg-black/[0.03] dark:hover:bg-white/[0.03]"
      >
        <span className="text-[11px] opacity-40">{open ? "▾" : "▸"}</span>
        <span className="flex-1 text-[11px] font-medium">
          {fa ? "مسیر ساخت هفت بخش" : "How the seven sections were built"}
        </span>
        <span className="font-mono text-[9.5px] opacity-40">
          {route.steps_ran.length}/{route.steps.length}
          {fa ? " گام" : " steps"}
        </span>
      </button>

      {open && (
        <div className="border-t border-black/10 px-2.5 py-2 dark:border-white/10">
          {route.specialty && (
            <p className="mb-1.5 text-[10px] opacity-55">
              {fa ? "تخصص: " : "Specialty: "}
              <span className="font-mono">{route.specialty}</span>
            </p>
          )}

          <ol className="space-y-0.5">
            {route.steps.map((step) => {
              const label = STEP_LABEL[step.key];
              const name = label ? (fa ? label.fa : label.en) : step.key;
              return (
                <li key={step.n} className="flex items-start gap-1.5">
                  <span
                    className={`mt-1 h-1.5 w-1.5 shrink-0 rounded-full ${
                      step.ran ? "bg-emerald-500" : "bg-neutral-400 dark:bg-neutral-600"
                    }`}
                    aria-hidden
                  />
                  <span className="min-w-0 flex-1">
                    <span className="text-[11px] font-medium">
                      {step.n}. {name}
                    </span>
                    {/* The detail is shown for a skipped step even when the row
                        is long, because "it did not run" is the finding. */}
                    <span className="ml-1 text-[10px] opacity-50">
                      {fa ? step.detail_fa : step.detail_en}
                    </span>
                    {step.elapsed_ms > 0 && (
                      <span className="ml-1 font-mono text-[9px] opacity-30">
                        {step.elapsed_ms}ms
                      </span>
                    )}
                  </span>
                </li>
              );
            })}
          </ol>

          {route.providers_asked.length > 0 && (
            <div className="mt-2 border-t border-black/5 pt-1.5 dark:border-white/5">
              <p className="mb-1 text-[9.5px] font-medium tracking-wide uppercase opacity-40">
                {fa ? "منابع پرسیده‌شده" : "Providers asked"}
              </p>
              <div className="flex flex-wrap gap-1">
                {route.providers_asked.map((id) => {
                  const st = statusOf(id);
                  return (
                    <span
                      key={id}
                      title={st ? `${id} — ${st}` : id}
                      className={`rounded border px-1.5 py-px text-[9.5px] ${
                        st === "CONNECTED" || st === null
                          ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400"
                          : "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400"
                      }`}
                    >
                      {PROVIDER_LABEL[id] ?? id}
                    </span>
                  );
                })}
              </div>
            </div>
          )}

          {route.warnings.length > 0 && (
            <div className="mt-2 rounded border border-amber-500/30 bg-amber-500/5 p-1.5">
              <p className="text-[9.5px] font-medium text-amber-700 dark:text-amber-300">
                {fa ? "هشدارهای مسیر" : "Route warnings"}
              </p>
              <ul className="mt-0.5 space-y-0.5">
                {route.warnings.map((w, i) => (
                  <li key={i} className="font-mono text-[9px] leading-relaxed opacity-70">
                    {w}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
