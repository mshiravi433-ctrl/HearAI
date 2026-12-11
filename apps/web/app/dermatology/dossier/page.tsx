"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconSearch } from "@/components/Icons";
import {
  dermApi,
  type Dossier,
  type DossierSection,
  type DossierSearchHit,
} from "@/lib/derm-api";

/**
 * The seven-section disease dossier.
 *
 * Every disease answers with the same seven sections in the same order, so a
 * clinician learns the layout once and can compare two diseases without
 * re-reading. A section with no content is rendered as a *stated absence* with
 * its reason — never as an empty box, and never filled to look complete.
 *
 * The pastel status word is always present. Colour alone is not a signal.
 */

const SECTION_FALLBACK: { key: string; title_fa: string; title_en: string; icon: string }[] = [
  { key: "summary", title_fa: "خلاصه بیماری", title_en: "Disease summary", icon: "○" },
  { key: "epidemiology", title_fa: "اپیدمیولوژی", title_en: "Epidemiology", icon: "◐" },
  { key: "treatment", title_fa: "پروتکل درمانی", title_en: "Treatment protocol", icon: "◆" },
  { key: "histopathology", title_fa: "بافت‌شناسی", title_en: "Histopathology", icon: "▤" },
  { key: "laboratory", title_fa: "آزمایشات بیماری", title_en: "Laboratory investigations", icon: "◉" },
  { key: "special_populations", title_fa: "گسترش در جمعیت خاص", title_en: "Spread in special populations", icon: "◈" },
  { key: "images", title_fa: "عکس", title_en: "Images", icon: "▣" },
];

const STATUS_COPY: Record<string, { fa: string; en: string; cls: string }> = {
  sourced: {
    fa: "کامل",
    en: "Sourced",
    cls: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  },
  partial: {
    fa: "ناقص",
    en: "Partial",
    cls: "border-amber-500/30 bg-amber-500/10 text-amber-300",
  },
  not_available: {
    fa: "ناموجود",
    en: "Not available",
    cls: "border-rose-500/30 bg-rose-500/10 text-rose-300",
  },
};

const QUICK: { id: string; fa: string; en: string }[] = [
  { id: "atopic-dermatitis", fa: "درماتیت آتوپیک", en: "Atopic dermatitis" },
  { id: "plaque-psoriasis", fa: "پسوریازیس پلاکی", en: "Plaque psoriasis" },
  { id: "seborrheic-dermatitis", fa: "درماتیت سبورئیک", en: "Seborrheic dermatitis" },
  { id: "dyshidrotic-eczema", fa: "اگزمای دیس‌هیدروتیک", en: "Dyshidrotic eczema" },
];

function StatusPill({ status }: { status: string }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const copy = STATUS_COPY[status] ?? STATUS_COPY.not_available;
  return (
    <span className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${copy.cls}`}>
      {fa ? copy.fa : copy.en}
    </span>
  );
}

/** Render a curated or live row without assuming which fields it carries. */
function Row({ row }: { row: Record<string, unknown> }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const s = (k: string) => (typeof row[k] === "string" ? (row[k] as string) : "");

  const label = fa ? s("label_fa") || s("line_fa") || s("stage_fa") || s("test_fa") || s("title") : s("label_en") || s("line_en") || s("stage_en") || s("test_en") || s("title");
  const body = fa
    ? s("text_fa") || s("claim_fa") || s("detail_fa") || s("findings_fa") || s("role_fa") || s("text_en")
    : s("text_en") || s("claim_en") || s("detail_en") || s("findings_en") || s("role_en");
  const source = s("source");
  const url = s("url") || s("chapter_url");
  const verified = row["_verified"];
  const population = s("population_fa") || s("population_en");
  const isIran = row["kind"] === "iran";

  return (
    <li className="rounded-lg border border-white/10 bg-white/[0.03] p-3">
      <div className="mb-1 flex flex-wrap items-center gap-2">
        {label && <span className="text-sm font-semibold text-slate-100">{label}</span>}
        {s("year") && <span className="text-[11px] text-slate-500">({s("year")})</span>}
        {population && (
          <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-[10px] text-sky-300">
            {population}
          </span>
        )}
        {isIran && (
          <span className="rounded border border-violet-500/30 bg-violet-500/10 px-1.5 py-0.5 text-[10px] text-violet-300">
            {fa ? "مطالعهٔ ایران" : "Iran study"}
          </span>
        )}
        {verified === false && (
          <span className="rounded border border-amber-500/30 bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-300">
            {fa ? "تأییدنشده" : "unverified"}
          </span>
        )}
      </div>
      {body && <p className="text-[13px] leading-relaxed text-slate-300">{body}</p>}
      {source && (
        <p className="mt-1.5 text-[11px] text-slate-500">
          {url ? (
            <a href={url} target="_blank" rel="noopener noreferrer" className="underline hover:text-slate-300">
              {source}
            </a>
          ) : (
            source
          )}
        </p>
      )}
      {s("authors") && <p className="text-[11px] text-slate-600">{s("authors")}</p>}
    </li>
  );
}

function SectionCard({ section }: { section: DossierSection }) {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [open, setOpen] = useState(section.order <= 3);

  const title = fa ? section.title_fa : section.title_en;
  const note = fa ? section.note_fa : section.note_en;
  const rows = [...section.curated, ...section.live];
  const images = section.images ?? [];

  return (
    <section className="overflow-hidden rounded-xl border border-white/10 bg-slate-900/40">
      <button
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center gap-3 px-4 py-3 text-left transition hover:bg-white/[0.03]"
      >
        <span className="text-lg text-slate-500">{section.icon}</span>
        <span className="flex-1">
          <span className="block text-sm font-semibold text-slate-100">
            {section.order}. {title}
          </span>
          <span className="block text-[11px] text-slate-500">
            {fa ? `${section.item_count} مورد` : `${section.item_count} item${section.item_count === 1 ? "" : "s"}`}
            {section.sources.length > 0 && ` · ${section.sources.join(", ")}`}
          </span>
        </span>
        <StatusPill status={section.status} />
        <span className="text-slate-600">{open ? "▾" : "▸"}</span>
      </button>

      {open && (
        <div className="border-t border-white/10 px-4 py-3">
          {/* An empty section says why. That sentence is the content. */}
          {section.status === "not_available" && section.reason && (
            <div className="rounded-lg border border-rose-500/20 bg-rose-500/[0.06] p-3">
              <p className="text-[13px] text-rose-200">{fa ? section.reason.fa : section.reason.en}</p>
              <p className="mt-1 font-mono text-[10px] text-rose-400/70">{section.reason.code}</p>
            </div>
          )}

          {images.length > 0 && (
            <div className="mb-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {images.map((img, i) => {
                const url = String(img.page ?? img.url ?? img.file ?? "");
                const src = String(img.url ?? img.file ?? "");
                const caption = fa
                  ? String(img.caption_fa ?? img.caption_en ?? "")
                  : String(img.caption_en ?? "");
                const licence = String(img.licence ?? img._licence ?? "");
                const artist = String(img.artist ?? img.attribution ?? "");
                return (
                  <figure key={i} className="overflow-hidden rounded-lg border border-white/10 bg-black/20">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={src}
                      alt={caption}
                      className="h-40 w-full object-cover"
                      loading="lazy"
                      onError={(e) => {
                        (e.currentTarget as HTMLImageElement).style.display = "none";
                      }}
                    />
                    <figcaption className="space-y-1 p-2">
                      <p className="text-[11px] leading-snug text-slate-300">{caption}</p>
                      <p className="text-[10px] text-slate-500">
                        {artist && <span>{artist} · </span>}
                        {licence && <span>{licence}</span>}
                        {url && (
                          <>
                            {" · "}
                            <a href={url} target="_blank" rel="noopener noreferrer" className="underline">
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
            <ul className="space-y-2">
              {rows.map((row, i) => (
                <Row key={i} row={row} />
              ))}
            </ul>
          )}

          {note && <p className="mt-3 border-t border-white/5 pt-2 text-[11px] leading-relaxed text-slate-500">{note}</p>}

          {section.retrieved_at && (
            <p className="mt-2 font-mono text-[10px] text-slate-600">
              {fa ? "بازیابی: " : "retrieved "}
              {section.retrieved_at}
            </p>
          )}
        </div>
      )}
    </section>
  );
}

export default function DossierPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [q, setQ] = useState("");
  const [hits, setHits] = useState<DossierSearchHit[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [dossier, setDossier] = useState<Dossier | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [live, setLive] = useState(true);

  const load = useCallback(
    async (identifier: string, useLive: boolean) => {
      setLoading(true);
      setError("");
      try {
        const d = await dermApi.diseaseDossier(identifier, useLive);
        setDossier(d);
      } catch (e) {
        setDossier(null);
        setError(
          fa
            ? "این بیماری در پایگاه یافت نشد. اسلاگ، کد ICD-10 یا نام دیگری را امتحان کنید."
            : "No disease matched. Try a slug, an ICD-10 code, or another name.",
        );
      } finally {
        setLoading(false);
      }
    },
    [fa],
  );

  useEffect(() => {
    void load("atopic-dermatitis", true);
  }, [load]);

  const search = useCallback(async () => {
    const term = q.trim();
    if (term.length < 2) {
      setHits(null);
      return;
    }
    setSearching(true);
    try {
      const r = await dermApi.dossierSearch(term);
      setHits(r.items);
    } catch {
      setHits([]);
    } finally {
      setSearching(false);
    }
  }, [q]);

  useEffect(() => {
    const t = setTimeout(() => {
      if (q.trim().length >= 2) void search();
      else setHits(null);
    }, 400);
    return () => clearTimeout(t);
  }, [q, search]);

  const completeness = dossier?.completeness;
  const pct = completeness?.percent ?? 0;

  return (
    <div className="mx-auto max-w-5xl px-4 py-8" dir={fa ? "rtl" : "ltr"}>
      <PageHeader
        title={fa ? "پروندهٔ هفت‌بخشی بیماری" : "Seven-section disease dossier"}
        description={
          fa
            ? "برای هر بیماری، هفت بخش ثابت و به‌روز: خلاصه، اپیدمیولوژی، پروتکل درمانی، بافت‌شناسی، آزمایشات، جمعیت خاص، و عکس."
            : "Every disease, the same seven up-to-date sections: summary, epidemiology, treatment protocol, histopathology, laboratory, special populations, and images."
        }
      />

      {/* Ask about any disease */}
      <div className="mt-6 rounded-xl border border-white/10 bg-slate-900/40 p-4">
        <label className="mb-2 block text-xs font-medium text-slate-400">
          {fa ? "نام بیماری، یا کد ICD-10" : "Disease name, or ICD-10 code"}
        </label>
        <div className="flex items-center gap-2">
          <div className="relative flex-1">
            <span className="pointer-events-none absolute left-3 top-1/2 -translate-y-1/2 text-slate-500">
              <IconSearch />
            </span>
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && q.trim()) void load(q.trim(), live);
              }}
              placeholder={fa ? "مثلاً پسوریازیس، دیابت، L40.0" : "e.g. psoriasis, diabetes, L40.0"}
              className="w-full rounded-lg border border-white/10 bg-slate-950/60 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder:text-slate-600 focus:border-sky-500/50 focus:outline-none"
            />
          </div>
          <button
            onClick={() => q.trim() && void load(q.trim(), live)}
            className="rounded-lg border border-sky-500/40 bg-sky-500/10 px-4 py-2 text-sm font-medium text-sky-300 transition hover:bg-sky-500/20"
          >
            {fa ? "جست‌وجو" : "Search"}
          </button>
        </div>

        {searching && <p className="mt-2 text-xs text-slate-500">{fa ? "در حال جست‌وجو…" : "Searching…"}</p>}

        {hits && hits.length > 0 && (
          <ul className="mt-3 max-h-56 space-y-1 overflow-y-auto">
            {hits.map((h) => (
              <li key={h.code}>
                <button
                  onClick={() => {
                    setQ("");
                    setHits(null);
                    void load(h.code, live);
                  }}
                  className="flex w-full items-center gap-2 rounded border border-white/5 px-2 py-1.5 text-left text-xs transition hover:border-white/20 hover:bg-white/5"
                >
                  <span className="font-mono text-[11px] text-sky-400">{h.code}</span>
                  <span className="flex-1 text-slate-300">{fa && h.title_fa ? h.title_fa : h.title}</span>
                  {h.has_authored_profile && (
                    <span className="rounded border border-emerald-500/30 px-1 text-[10px] text-emerald-400">
                      {fa ? "پروندهٔ کامل" : "full profile"}
                    </span>
                  )}
                </button>
              </li>
            ))}
          </ul>
        )}

        {hits && hits.length === 0 && q.trim().length >= 2 && (
          <p className="mt-2 text-xs text-amber-400/80">
            {fa
              ? "چیزی یافت نشد. جست‌وجوی فارسی فقط ۱٬۴۹۷ کد از ۱۲٬۲۴۶ کد را پوشش می‌دهد — نام انگلیسی یا کد ICD-10 را امتحان کنید."
              : "Nothing found. The Persian index covers 1,497 of 12,246 codes — try the English name or the ICD-10 code."}
          </p>
        )}

        <div className="mt-3 flex flex-wrap items-center gap-2">
          {QUICK.map((item) => (
            <button
              key={item.id}
              onClick={() => void load(item.id, live)}
              className="rounded-full border border-white/10 px-3 py-1 text-[11px] text-slate-400 transition hover:border-white/25 hover:text-slate-200"
            >
              {fa ? item.fa : item.en}
            </button>
          ))}
          <label className="ml-auto flex cursor-pointer items-center gap-2 text-[11px] text-slate-400">
            <input type="checkbox" checked={live} onChange={(e) => setLive(e.target.checked)} className="accent-sky-500" />
            {fa ? "منابع زنده" : "live sources"}
          </label>
        </div>
      </div>

      {error && (
        <div className="mt-4">
          <ErrorBox message={error} />
        </div>
      )}

      {loading && (
        <div className="mt-6">
          <LoadingSkeleton rows={6} />
        </div>
      )}

      {!loading && dossier && (
        <div className="mt-6 space-y-4">
          {/* Header + completeness */}
          <div className="rounded-xl border border-white/10 bg-slate-900/40 p-4">
            <div className="flex flex-wrap items-baseline gap-3">
              <h2 className="text-xl font-bold text-slate-100">
                {fa ? dossier.name_fa ?? dossier.name_en : dossier.name_en}
              </h2>
              {dossier.icd10 && (
                <span className="rounded border border-sky-500/30 bg-sky-500/10 px-2 py-0.5 font-mono text-[11px] text-sky-300">
                  {dossier.icd10}
                </span>
              )}
              {dossier.catalogue_only && (
                <span className="rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] text-amber-300">
                  {fa ? "بدون پروندهٔ تألیف‌شده — فقط منابع زنده" : "no authored profile — live sources only"}
                </span>
              )}
            </div>

            <div className="mt-3">
              <div className="flex items-center justify-between text-[11px] text-slate-400">
                <span>
                  {fa
                    ? `${completeness?.sourced} کامل · ${completeness?.partial} ناقص · ${completeness?.not_available} ناموجود`
                    : `${completeness?.sourced} sourced · ${completeness?.partial} partial · ${completeness?.not_available} not available`}
                </span>
                <span>{pct}%</span>
              </div>
              <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-white/10">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-sky-500 to-emerald-500"
                  style={{ width: `${pct}%` }}
                />
              </div>
              <p className="mt-2 text-[11px] leading-relaxed text-slate-500">{fa ? dossier.policy_fa : dossier.policy_en}</p>
            </div>
          </div>

          {/* The seven sections, always all seven, always in this order */}
          {dossier.sections.map((s) => (
            <SectionCard key={s.key} section={s} />
          ))}

          <div className="rounded-xl border border-white/10 bg-slate-900/40 p-4">
            <p className="text-[11px] leading-relaxed text-slate-400">{fa ? dossier.disclaimer_fa : dossier.disclaimer_en}</p>
            <p className="mt-2 font-mono text-[10px] text-slate-600">
              {fa ? "تولید: " : "generated "}
              {dossier.generated_at}
            </p>
          </div>

          <Disclaimer />
        </div>
      )}

      {!loading && !dossier && !error && (
        <div className="mt-6">
          <EmptyState
            title={fa ? "بیماری‌ای انتخاب نشده" : "No disease selected"}
            description={fa ? "نام بیماری یا کد ICD-10 را وارد کنید." : "Enter a disease name or ICD-10 code."}
          />
        </div>
      )}
    </div>
  );
}
