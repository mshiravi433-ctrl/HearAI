"use client";

/**
 * THE ATLAS PAGE FOR ONE STRUCTURE.
 *
 * A printed atlas gives every structure its own spread: a name, what it is made
 * of, what it is continuous with, a table of measurements, a set of numbered
 * sections, and the limits of what the drawing can claim. That is exactly the
 * shape of `AtlasEntry`, and this component is the spread.
 *
 * Two design decisions worth stating.
 *
 * 1. The limitation is never optional. Every entry carries one, and it is
 *    rendered in a distinct notice rather than as small print, because the
 *    honest answer to "is this how my heart looks?" is "no — this is a teaching
 *    composite". Hiding that in grey text would be the one place this atlas
 *    implicitly lies.
 *
 * 2. Sections are numbered, as in an atlas. Numbering is what lets a clinician
 *    say "see the third section" in a teaching session, and it makes the panel
 *    scannable without reading every word.
 */

import { useMemo, useState } from "react";
import { atlasEntry, type AtlasEntry } from "@/lib/atlas-detail";
import { STRUCTURES } from "@/lib/structures";
import type { Lang } from "@/lib/types";

/** The list the picker shows: scene order, which is proximal-to-distal.
 *
 *  Deliberately from lib/structures.ts and not from HeartModel.tsx: importing the
 *  scene here would pull three.js into the page's initial bundle and make the
 *  text atlas depend on WebGL for no reason. */
export function atlasStructureList() {
  return STRUCTURES.map((s) => ({ id: s.id, name_en: s.name_en, name_fa: s.name_fa }));
}

function SectionRule({ n }: { n: number }) {
  return (
    <span className="mt-[3px] grid h-5 w-5 shrink-0 place-items-center rounded-full border border-accent/35 bg-accent/10 text-[10px] font-semibold tabular-nums text-accent-soft">
      {n}
    </span>
  );
}

export function AtlasPanel({
  structureId,
  lang,
  onSwitch,
}: {
  structureId: string;
  lang: Lang;
  /** Called when the reader picks a different structure from the index. */
  onSwitch?: (id: string) => void;
}) {
  const fa = lang === "fa";
  const entry: AtlasEntry | undefined = useMemo(() => atlasEntry(structureId), [structureId]);
  const [openIndex, setOpenIndex] = useState(false);

  if (!entry) {
    return (
      <div className="glass p-4 text-xs text-fg-muted">
        {fa
          ? "برای این ساختار مدخل اطلس ثبت نشده است."
          : "No atlas entry is registered for this structure."}
      </div>
    );
  }

  const list = atlasStructureList();

  return (
    <div className="glass overflow-hidden">
      {/* Header: the plate number and the two names, as an atlas prints them. */}
      <header className="border-b border-white/8 bg-white/[0.03] px-4 py-3">
        <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
          <span className="rounded bg-accent/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold uppercase tracking-wider text-accent-soft">
            {fa ? "لوح" : "Plate"} {String(list.findIndex((s) => s.id === entry.id) + 1).padStart(2, "0")}
            <span className="text-fg-muted">/{String(list.length).padStart(2, "0")}</span>
          </span>
          <h3 className="text-sm font-semibold text-fg-strong">
            {fa ? entry.name_fa : entry.name_en}
          </h3>
          <span className="text-[11px] text-fg-muted" dir={fa ? "ltr" : "rtl"}>
            {fa ? entry.name_en : entry.name_fa}
          </span>
        </div>
        <p className="mt-1.5 text-xs leading-relaxed text-fg">
          {fa ? entry.summary_fa : entry.summary_en}
        </p>
      </header>

      <div className="space-y-4 px-4 py-3">
        {/* Parts — what the structure is made of. */}
        <section>
          <h4 className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "اجزا" : "Parts"}
          </h4>
          <ul className="space-y-1">
            {entry.parts.map((p, i) => (
              <li key={i} className="flex gap-2 text-[11px] leading-relaxed text-fg">
                <span aria-hidden className="mt-[5px] h-1 w-1 shrink-0 rounded-full bg-accent/70" />
                <span>{fa ? p.fa : p.en}</span>
              </li>
            ))}
          </ul>
        </section>

        {/* Continuity — the question "where does it end?" is the one students
            get wrong, so it gets its own block. */}
        <section>
          <h4 className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "پیوستگی" : "Continuous with"}
          </h4>
          <div className="flex flex-wrap gap-1.5">
            {entry.continuous_with.map((id) => {
              // Ids resolve to names, so the list reads as anatomy and behaves
              // as navigation: "continuous with the aorta" is one click from the
              // aorta's own plate.
              const target = list.find((s) => s.id === id);
              const label = target ? (fa ? target.name_fa : target.name_en) : id;
              return (
                <button
                  key={id}
                  onClick={() => onSwitch?.(id)}
                  disabled={!onSwitch || !target}
                  className="rounded border border-white/10 bg-white/[0.04] px-1.5 py-0.5 text-[10px] text-fg transition enabled:hover:border-accent/40 enabled:hover:bg-accent/10 enabled:hover:text-accent-soft disabled:opacity-60"
                >
                  {label}
                </button>
              );
            })}
          </div>
        </section>

        {/* Dimensions. Every row is an approximation and the values are given as
            ranges, never as a single confident number. */}
        <section>
          <h4 className="mb-1.5 flex items-baseline justify-between text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            <span>{fa ? "ابعاد" : "Dimensions"}</span>
            <span className="font-normal normal-case tracking-normal text-fg-muted">
              {fa ? "بزرگسال، تقریبی" : "adult, approximate"}
            </span>
          </h4>
          <table className="w-full border-collapse text-[11px]">
            <tbody>
              {entry.dimensions.map((d, i) => (
                <tr key={i} className="border-t border-white/6 first:border-t-0">
                  <th scope="row" className="py-1 pr-3 text-left font-normal text-fg-muted">
                    {fa ? d.label_fa : d.label_en}
                  </th>
                  <td className="py-1 text-right font-mono tabular-nums text-fg-strong" dir="ltr">
                    {d.value}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </section>

        {/* The numbered sections — the body of the write-up. */}
        <section className="space-y-2.5">
          <h4 className="text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "شرح تشریحی" : "Anatomical description"}
          </h4>
          {entry.sections.map((sec, i) => (
            <article key={i} className="flex gap-2.5">
              <SectionRule n={i + 1} />
              <div className="min-w-0 flex-1">
                <h5 className="text-[11px] font-semibold text-fg-strong">
                  {fa ? sec.heading_fa : sec.heading_en}
                </h5>
                <p className="mt-0.5 text-[11px] leading-relaxed text-fg">
                  {fa ? sec.body_fa : sec.body_en}
                </p>
              </div>
            </article>
          ))}
        </section>

        {/* Clinical relevance — why a learner should care about this structure. */}
        <section>
          <h4 className="mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-fg-muted">
            {fa ? "اهمیت بالینی" : "Clinical importance"}
          </h4>
          <ul className="space-y-1">
            {entry.clinical.map((c, i) => (
              <li
                key={i}
                className="rounded border-l-2 border-accent/40 bg-white/[0.03] py-1 pl-2 pr-2 text-[11px] leading-relaxed text-fg"
              >
                {fa ? c.fa : c.en}
              </li>
            ))}
          </ul>
        </section>

        {/* The limitation, in its own notice. Not fine print. */}
        <aside className="rounded border border-amber-400/25 bg-amber-400/[0.06] px-2.5 py-2">
          <p className="text-[10px] font-semibold uppercase tracking-wider text-amber-300/90">
            {fa ? "محدودیت این تصویر" : "Limits of this plate"}
          </p>
          <p className="mt-0.5 text-[11px] leading-relaxed text-fg">
            {fa ? entry.limitation.fa : entry.limitation.en}
          </p>
        </aside>
      </div>

      {/* The index: every other plate, one click away. */}
      <footer className="border-t border-white/8 bg-white/[0.02] px-3 py-2">
        <button
          onClick={() => setOpenIndex((o) => !o)}
          aria-expanded={openIndex}
          className="w-full text-left text-[10px] font-semibold uppercase tracking-wider text-fg-muted hover:text-fg-strong"
        >
          {fa ? "نمایهٔ ساختارها" : "Structure index"} {openIndex ? "−" : "+"}
        </button>
        {openIndex && (
          <div className="mt-2 grid grid-cols-2 gap-1">
            {list.map((s, i) => (
              <button
                key={s.id}
                onClick={() => onSwitch?.(s.id)}
                aria-pressed={s.id === entry.id}
                className={`flex items-baseline gap-1.5 rounded px-1.5 py-1 text-left text-[10px] transition ${
                  s.id === entry.id
                    ? "bg-accent/12 text-accent-soft"
                    : "text-fg hover:bg-white/5"
                }`}
              >
                <span className="font-mono tabular-nums opacity-50">
                  {String(i + 1).padStart(2, "0")}
                </span>
                <span className="truncate">{fa ? s.name_fa : s.name_en}</span>
              </button>
            ))}
          </div>
        )}
      </footer>
    </div>
  );
}
