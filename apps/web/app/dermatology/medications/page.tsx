"use client";

import { useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconSearch } from "@/components/Icons";
import { dermApi, type DermDossier } from "@/lib/derm-api";
import { DosingMatrix, GapBadge, StatusPill } from "@/components/DermIntel";

/**
 * The medication dossier with the population matrix.
 *
 * The live toggle is exposed to the clinician rather than hidden, because it
 * changes what the page is: `live` means "ask the regulator now", `off` means
 * "show only what is in the repository". When live fails, the failure is shown
 * in place — the dossier does not silently fall back and look identical.
 */

export default function DermatologyMedications() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [formulary, setFormulary] = useState<
    { slug: string; generic_name: string; name_fa: string | null; class: string; high_alert: boolean; iran_brands: number }[] | null
  >(null);
  const [q, setQ] = useState("");
  const [active, setActive] = useState<string | null>(null);
  const [live, setLive] = useState(true);
  const [dossier, setDossier] = useState<DermDossier | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    dermApi
      .formulary()
      .then((r) => {
        setFormulary(r.items);
        if (r.items.length > 0) setActive(r.items[0].slug);
      })
      .catch((e) => setError(String(e)));
  }, []);

  useEffect(() => {
    if (!active) return;
    setLoading(true);
    setDossier(null);
    setError(null);
    dermApi
      .dossier(active, live)
      .then(setDossier)
      .catch((e) => setError(String(e)))
      .finally(() => setLoading(false));
  }, [active, live]);

  const shown = useMemo(() => {
    if (!formulary) return [];
    const needle = q.trim().toLowerCase();
    if (!needle) return formulary;
    return formulary.filter((d) =>
      [d.generic_name, d.name_fa, d.class, d.slug].filter(Boolean).join(" ").toLowerCase().includes(needle),
    );
  }, [formulary, q]);

  const labelAvailable = dossier?.label?.available ?? false;

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "داروها" : "Medications"}
        description={
          fa
            ? "ماتریس ۱۳ ردیفی جمعیت از نوزاد تا سالمند، بارداری سه‌ماهه‌به‌سه‌ماهه و شیردهی. جمعیتی که منبع نام نمی‌برد «بررسی‌نشده» می‌ماند."
            : "A 13-row population matrix from neonate to elderly, pregnancy by trimester, and breastfeeding. A population the source does not name stays “not addressed”."
        }
        breadcrumb={[
          { label: fa ? "خانه" : "Home", href: "/" },
          { label: fa ? "پوست" : "Dermatology", href: "/dermatology" },
          { label: fa ? "داروها" : "Medications" },
        ]}
      />

      {error && <ErrorBox message={error} />}

      <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
        {/* ------------------------------------------------------------------ list */}
        <div>
          <div className="relative mb-2">
            <IconSearch className="pointer-events-none absolute left-2.5 top-1/2 h-3 w-3 -translate-y-1/2 text-slate-500" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={fa ? "جست‌وجوی دارو…" : "Search drugs…"}
              className="w-full rounded-md border border-white/10 bg-white/[0.03] py-1.5 pl-8 pr-2 text-[12px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
              aria-label={fa ? "جست‌وجوی دارو" : "Search medications"}
            />
          </div>
          {!formulary && !error && <LoadingSkeleton rows={6} />}
          {formulary && shown.length === 0 && (
            <p className="px-1 text-[11px] text-slate-500">{fa ? "دارویی پیدا نشد." : "No medication matched."}</p>
          )}
          <div className="max-h-[70vh] space-y-1 overflow-y-auto pr-1">
            {shown.map((d) => (
              <button
                key={d.slug}
                type="button"
                onClick={() => setActive(d.slug)}
                className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
                  active === d.slug
                    ? "border-white/25 bg-white/[0.07]"
                    : "border-white/5 bg-white/[0.015] hover:border-white/15"
                }`}
              >
                <div className="flex items-center justify-between gap-1.5">
                  <span className="truncate text-[11.5px] font-medium text-slate-100">
                    {fa && d.name_fa ? d.name_fa : d.generic_name}
                  </span>
                  {d.high_alert && <span className="shrink-0 text-[9px] text-rose-400">!</span>}
                </div>
                <div className="mt-0.5 truncate text-[10px] text-slate-500">{d.class}</div>
              </button>
            ))}
          </div>
        </div>

        {/* ---------------------------------------------------------------- detail */}
        <div>
          {loading && <LoadingSkeleton rows={5} />}

          {dossier && (
            <div className="space-y-3">
              <div className="glass flex flex-wrap items-center justify-between gap-2 p-4">
                <div>
                  <h2 className="font-display text-[15px] font-semibold text-white">
                    {fa && (dossier.kb?.name_fa as string) ? (dossier.kb?.name_fa as string) : String(dossier.kb?.generic_name ?? dossier.slug)}
                  </h2>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    {String(dossier.kb?.drug_class ?? "—")}
                    {dossier.kb?.class_code ? ` · ATC ${String(dossier.kb.class_code)}` : ""}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => setLive((v) => !v)}
                    className={`rounded-md border px-2.5 py-1 text-[11px] transition ${
                      live ? "border-emerald-500/30 bg-emerald-500/10 text-emerald-300" : "border-white/10 text-slate-400"
                    }`}
                    title={
                      live
                        ? fa
                          ? "درخواست زنده به مرجع دارو"
                          : "Ask the regulator live"
                        : fa
                          ? "فقط دادهٔ مخزن"
                          : "Repository data only"
                    }
                  >
                    {live ? (fa ? "زنده" : "live") : fa ? "آفلاین" : "offline"}
                  </button>
                  {labelAvailable ? (
                    <StatusPill status="api_reachable" label={fa ? "برچسب در دسترس" : "label fetched"} />
                  ) : (
                    <StatusPill status="blocked_egress" label={fa ? "برچسب نیست" : "no label"} />
                  )}
                </div>
              </div>

              {/* The failure is content, not a toast. */}
              {!labelAvailable && (dossier.label?.error_en || dossier.label?.error_fa) && (
                <div className="rounded-lg border border-rose-500/25 bg-rose-500/[0.07] p-3">
                  <span className="mb-1 block text-[11px] font-semibold text-rose-300">
                    {fa ? "برچسب مرجع دریافت نشد" : "The regulator label was not retrieved"}
                  </span>
                  <p className="text-[11px] leading-relaxed text-slate-400">
                    {fa ? dossier.label.error_fa : dossier.label.error_en}
                  </p>
                  <p className="mt-1 text-[10.5px] text-slate-500">
                    {fa
                      ? "آنچه می‌بینید فقط از پایگاه دانش مخزن است. سلول‌های جمعیتی «بررسی‌نشده» یعنی برچسبی برای خواندن نبود — نه اینکه آن جمعیت ایمن است."
                      : "What follows comes only from the repository knowledge base. A population cell reading “not addressed” means there was no label to read — not that the population is safe."}
                  </p>
                </div>
              )}

              {dossier.label?.available && dossier.label.effective_time && (
                <p className="px-1 font-mono text-[10px] text-slate-600">
                  {fa ? "تاریخ مؤثر برچسب:" : "label effective:"} {dossier.label.effective_time}
                  {dossier.label.set_id ? ` · set_id ${dossier.label.set_id}` : ""}
                </p>
              )}

              <div className="glass p-4">
                <div className="mb-2 flex flex-wrap items-baseline justify-between gap-1">
                  <h3 className="font-display text-[13px] font-semibold text-white">
                    {fa ? "ماتریس دوز جمعیتی" : "Population dosing matrix"}
                  </h3>
                  <span className="text-[10px] text-slate-600">
                    {dossier.population_dosing.length} {fa ? "ردیف" : "rows"}
                  </span>
                </div>
                <DosingMatrix rows={dossier.population_dosing} />
              </div>

              {dossier.administration && Object.keys(dossier.administration).length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-2 font-display text-[13px] font-semibold text-white">
                    {fa ? "نحوهٔ مصرف" : "Administration"}
                  </h3>
                  <dl className="grid gap-x-4 gap-y-2 text-[11.5px] sm:grid-cols-2">
                    {Object.entries(dossier.administration).map(([k, v]) => {
                      if (v === null || v === undefined || v === "") return null;
                      const text = typeof v === "object" ? JSON.stringify(v) : String(v);
                      const isSilence = /not specified/i.test(text);
                      return (
                        <div key={k} className="min-w-0">
                          <dt className="text-[10px] uppercase tracking-wider text-slate-600">{k.replace(/_/g, " ")}</dt>
                          <dd className={`mt-0.5 ${isSilence ? "text-slate-500 italic" : "text-slate-300"}`}>
                            {isSilence ? (fa ? "در برچسب ذکر نشده" : "not specified in the label") : text}
                          </dd>
                        </div>
                      );
                    })}
                  </dl>
                </div>
              )}

              {dossier.conflicts.length > 0 && (
                <div className="glass p-4">
                  <h3 className="mb-2 font-display text-[13px] font-semibold text-white">
                    {fa ? "تعارض پایگاه دانش و برچسب" : "KB vs label conflicts"}
                    <span className="ml-2 text-[10.5px] font-normal text-amber-400/80">
                      {dossier.conflicts.length} {fa ? "مورد" : "found"}
                    </span>
                  </h3>
                  <div className="space-y-2">
                    {dossier.conflicts.map((c, i) => (
                      <div key={`${c.field}-${i}`} className="rounded-md border border-amber-500/20 bg-amber-500/[0.04] p-2.5 text-[11px]">
                        <div className="mb-1 font-mono text-[10px] text-amber-300/80">{c.field}</div>
                        <p className="text-slate-400">
                          <span className="text-slate-500">KB:</span> {c.kb}
                        </p>
                        <p className="mt-0.5 text-slate-400">
                          <span className="text-slate-500">label:</span> {c.label}
                        </p>
                        <p className="mt-1 text-[10.5px] text-amber-400/70">{c.resolution_en}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div className="glass p-4">
                <h3 className="mb-2 flex items-center gap-2 font-display text-[13px] font-semibold text-white">
                  {fa ? "ایران" : "Iran"}
                  {!dossier.iran.available && <GapBadge kind="unreachable" />}
                </h3>
                <p className="text-[11.5px] leading-relaxed text-slate-400">
                  {fa ? dossier.iran.note_fa : dossier.iran.note_en}
                </p>
                {dossier.iran.brands.length === 0 && (
                  <p className="mt-1.5 text-[10.5px] text-slate-500">
                    {fa
                      ? "هیچ نام تجاری ایرانی نمایش داده نمی‌شود چون هیچ منبع ایرانی در دسترس نبود. فهرست خالی یعنی «نمی‌دانیم»، نه «وجود ندارد»."
                      : "No Iranian brand names are shown because no Iranian source was reachable. An empty list means “we do not know”, not “none exists”."}
                  </p>
                )}
              </div>
            </div>
          )}

          {!dossier && !loading && !error && (
            <EmptyState
              title={fa ? "دارویی انتخاب نشده" : "No medication selected"}
              description={fa ? "از فهرست کنار یکی را انتخاب کنید." : "Pick one from the list."}
            />
          )}
        </div>
      </div>

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
