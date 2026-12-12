"use client";

/**
 * The seven-section dossier, rendered inline in a chat answer.
 *
 * Every turn that names a disease gets these seven sections in this order. A
 * section with no content is shown as a *stated absence* with its reason — the
 * reason sentence is the content in that case, and hiding it would make an
 * unsourced section look like a clean one.
 *
 * This component lives here rather than in a page because it has two callers: the
 * chat, and the standalone `/dermatology/dossier` page. Duplicating it would let
 * the two drift, and the whole point is that the seven sections look the same
 * wherever they appear.
 */

import { useState } from "react";
import type { ChatDossier, DossierSection } from "@/lib/types";

type Lang = "en" | "fa";

const STATUS: Record<string, { en: string; fa: string; cls: string; dot: string }> = {
  sourced: {
    en: "Sourced",
    fa: "کامل",
    cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-600 dark:text-emerald-400",
    dot: "bg-emerald-500",
  },
  partial: {
    en: "Partial",
    fa: "ناقص",
    cls: "border-amber-500/30 bg-amber-500/10 text-amber-600 dark:text-amber-400",
    dot: "bg-amber-500",
  },
  not_available: {
    en: "Not available",
    fa: "ناموجود",
    cls: "border-rose-500/30 bg-rose-500/10 text-rose-600 dark:text-rose-400",
    dot: "bg-rose-500",
  },
};

function str(row: Record<string, unknown>, key: string): string {
  const v = row[key];
  return typeof v === "string" ? v : "";
}

/** One curated or live row, without assuming which fields it carries. */
function Row({ row, lang }: { row: Record<string, unknown>; lang: Lang }) {
  const fa = lang === "fa";
  const label =
    (fa ? str(row, "label_fa") || str(row, "line_fa") || str(row, "stage_fa") : "") ||
    str(row, "label_en") ||
    str(row, "line_en") ||
    str(row, "stage_en") ||
    str(row, "test_en") ||
    str(row, "title") ||
    "";

  const body =
    (fa
      ? str(row, "text_fa") ||
        str(row, "claim_fa") ||
        str(row, "detail_fa") ||
        str(row, "findings_fa") ||
        str(row, "role_fa")
      : "") ||
    str(row, "text_en") ||
    str(row, "claim_en") ||
    str(row, "detail_en") ||
    str(row, "findings_en") ||
    str(row, "role_en") ||
    str(row, "text_en");

  const source = str(row, "source");
  const url = str(row, "url") || str(row, "chapter_url");
  // Reference chapters are English. A Persian reader must be told, not handed
  // English silently inside a Persian page.
  const langOfRow = str(row, "language");
  const isEnglishText = langOfRow === "en" && fa;
  const heading = str(row, "heading");
  const year = str(row, "year");
  const population = fa ? str(row, "population_fa") : str(row, "population_en");
  const isIran = row["kind"] === "iran";
  const verified = row["_verified"];

  return (
    <li className="rounded-md border border-black/[0.07] bg-black/[0.02] p-2 dark:border-white/10 dark:bg-white/[0.03]">
      <div className="mb-0.5 flex flex-wrap items-center gap-1.5">
        {label && <span className="text-[12px] font-semibold">{label}</span>}
        {year && <span className="text-[10px] opacity-45">({year})</span>}
        {population && (
          <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1 py-px text-[9px] text-sky-600 dark:text-sky-400">
            {population}
          </span>
        )}
        {isIran && (
          <span className="rounded border border-violet-500/30 bg-violet-500/10 px-1 py-px text-[9px] text-violet-600 dark:text-violet-400">
            {fa ? "مطالعهٔ ایران" : "Iran"}
          </span>
        )}
        {verified === false && (
          <span className="rounded border border-amber-500/30 px-1 py-px text-[9px] text-amber-600 dark:text-amber-400">
            {fa ? "تأییدنشده" : "unverified"}
          </span>
        )}
        {heading && (
          <span className="rounded border border-black/10 px-1 py-px text-[9px] opacity-50 dark:border-white/15">
            {heading}
          </span>
        )}
        {isEnglishText && (
          <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1 py-px text-[9px] text-sky-700 dark:text-sky-400">
            متن انگلیسی
          </span>
        )}
      </div>
      {body && <p className="text-[12px] leading-relaxed opacity-85">{body}</p>}
      {source && (
        <p className="mt-1 text-[10px] opacity-45">
          {url ? (
            <a href={url} target="_blank" rel="noopener noreferrer" className="underline decoration-dotted">
              {source}
            </a>
          ) : (
            source
          )}
        </p>
      )}
      {str(row, "authors") && <p className="text-[10px] opacity-35">{str(row, "authors")}</p>}
    </li>
  );
}

function Section({ section, lang }: { section: DossierSection; lang: Lang }) {
  const fa = lang === "fa";
  // The first three are opened by default: summary, epidemiology and treatment
  // are what a clinician reads first. The rest expand on demand.
  const [open, setOpen] = useState(section.order <= 3);

  const status = STATUS[section.status] ?? STATUS.not_available;
  const rows = [...section.curated, ...section.live];
  const images = section.images ?? [];
  const note = fa ? section.note_fa : section.note_en;

  return (
    <div className="overflow-hidden rounded-lg border border-black/10 dark:border-white/10">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-2 px-2.5 py-2 text-left transition hover:bg-black/[0.03] dark:hover:bg-white/[0.03]"
      >
        <span className="text-[13px] opacity-40">{section.icon}</span>
        <span className="flex-1">
          <span className="block text-[12.5px] font-semibold">
            {section.order}. {fa ? section.title_fa : section.title_en}
          </span>
          <span className="block text-[10px] opacity-45">
            {fa
              ? `${section.item_count} مورد`
              : `${section.item_count} item${section.item_count === 1 ? "" : "s"}`}
            {section.sources.length > 0 && ` · ${section.sources.join(", ")}`}
          </span>
        </span>
        {/* The word is always present; the dot is decoration, not the signal. */}
        <span
          className={`inline-flex shrink-0 items-center gap-1 rounded-full border px-1.5 py-px text-[9.5px] font-medium ${status.cls}`}
        >
          <span className={`h-1 w-1 rounded-full ${status.dot}`} aria-hidden />
          {fa ? status.fa : status.en}
        </span>
        <span className="text-[10px] opacity-40">{open ? "▾" : "▸"}</span>
      </button>

      {open && (
        <div className="border-t border-black/10 px-2.5 py-2 dark:border-white/10">
          {section.status === "not_available" && section.reason && (
            <div className="rounded-md border border-rose-500/20 bg-rose-500/[0.06] p-2">
              <p className="text-[11.5px] leading-relaxed text-rose-700 dark:text-rose-300">
                {fa ? section.reason.fa : section.reason.en}
              </p>
              <p className="mt-0.5 font-mono text-[9px] opacity-50">{section.reason.code}</p>
            </div>
          )}

          {images.length > 0 && (
            <div className="mb-2 grid grid-cols-1 gap-2 sm:grid-cols-2">
              {images.map((img, i) => {
                const src = String(img.url ?? img.file ?? "");
                const page = String(img.page ?? img.url ?? "");
                const caption = fa
                  ? String(img.caption_fa ?? img.caption_en ?? "")
                  : String(img.caption_en ?? "");
                const licence = String(img.licence ?? "");
                const artist = String(img.artist ?? img.attribution ?? "");
                return (
                  <figure
                    key={i}
                    className="overflow-hidden rounded-md border border-black/10 dark:border-white/10"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={src}
                      alt={caption}
                      className="h-32 w-full object-cover"
                      loading="lazy"
                      onError={(e) => {
                        (e.currentTarget as HTMLImageElement).style.display = "none";
                      }}
                    />
                    <figcaption className="p-1.5">
                      <p className="text-[10px] leading-snug opacity-80">{caption}</p>
                      <p className="mt-0.5 text-[9px] opacity-45">
                        {artist && <span>{artist} · </span>}
                        {licence}
                        {page && (
                          <>
                            {" · "}
                            <a href={page} target="_blank" rel="noopener noreferrer" className="underline">
                              {fa ? "منبع" : "source"}
                            </a>
                          </>
                        )}
                      </p>
                    </figcaption>
                  </figure>
                );
              })}
            </div>
          )}

          {rows.length > 0 && (
            <ul className="space-y-1.5">
              {rows.map((row, i) => (
                <Row key={i} row={row} lang={lang} />
              ))}
            </ul>
          )}

          {note && (
            <p className="mt-2 border-t border-black/5 pt-1.5 text-[10px] leading-relaxed opacity-50 dark:border-white/5">
              {note}
            </p>
          )}
          {section.retrieved_at && (
            <p className="mt-1 font-mono text-[9px] opacity-30">
              {fa ? "بازیابی: " : "retrieved "}
              {section.retrieved_at}
            </p>
          )}
        </div>
      )}
    </div>
  );
}

export function DossierSections({
  dossier,
  lang,
  compact = false,
}: {
  dossier: ChatDossier;
  lang: Lang;
  compact?: boolean;
}) {
  const fa = lang === "fa";
  const c = dossier.completeness;

  return (
    <div className="space-y-1.5">
      <div className="mb-2 rounded-lg border border-black/10 bg-black/[0.02] p-2.5 dark:border-white/10 dark:bg-white/[0.02]">
        <div className="flex flex-wrap items-baseline gap-2">
          <span className="text-[13px] font-bold">
            {fa ? dossier.name_fa ?? dossier.name_en : dossier.name_en}
          </span>
          {dossier.icd10 && (
            <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-px font-mono text-[9.5px] text-sky-600 dark:text-sky-400">
              {dossier.icd10}
            </span>
          )}
          {dossier.catalogue_only && (
            <span className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-px text-[9px] text-amber-600 dark:text-amber-400">
              {fa ? "فقط منابع زنده" : "live sources only"}
            </span>
          )}
        </div>

        <div className="mt-1.5 flex items-center justify-between text-[10px] opacity-55">
          <span>
            {fa
              ? `${c.sourced} کامل · ${c.partial} ناقص · ${c.not_available} ناموجود`
              : `${c.sourced} sourced · ${c.partial} partial · ${c.not_available} not available`}
          </span>
          <span>{c.percent}%</span>
        </div>
        <div className="mt-1 h-1 overflow-hidden rounded-full bg-black/10 dark:bg-white/10">
          <div
            className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-500"
            style={{ width: `${c.percent}%` }}
          />
        </div>
        {!compact && (
          <p className="mt-1.5 text-[10px] leading-relaxed opacity-45">
            {fa ? dossier.policy_fa : dossier.policy_en}
          </p>
        )}
      </div>

      {dossier.sections.map((s) => (
        <Section key={s.key} section={s} lang={lang} />
      ))}

      {!compact && (
        <p className="pt-1 text-[10px] leading-relaxed opacity-40">
          {fa ? dossier.disclaimer_fa : dossier.disclaimer_en}
        </p>
      )}
    </div>
  );
}
