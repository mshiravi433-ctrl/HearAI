"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import dynamic from "next/dynamic";
import { useSearchParams } from "next/navigation";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Disclaimer } from "@/components/ui";
import { Spinner } from "@/components/ui";
import { EmptyState, GlassSearch, LoadingSkeleton } from "@/components/design";
import { atlasFor, DISEASE_ATLAS } from "@/lib/atlas";
import { AtlasPanel, atlasStructureList } from "@/components/AtlasPanel";
import type { Disease } from "@/lib/types";

const HeartModel = dynamic(() => import("@/components/HeartModel").then((m) => m.HeartModel), {
  ssr: false,
  loading: () => (
    <div className="glass grid h-[480px] place-items-center">
      <div className="flex flex-col items-center gap-3">
        <Spinner />
        <p className="text-xs text-fg-muted">
          Preparing 3D scene… / آماده‌سازی صحنهٔ سه‌بعدی…
        </p>
      </div>
    </div>
  ),
});

export default function AnatomyPage() {
  // useSearchParams must sit under a Suspense boundary or the static export
  // fails at build time.
  return (
    <Suspense
      fallback={
        <div className="glass grid h-[480px] place-items-center">
          <Spinner />
        </div>
      }
    >
      <AnatomyView />
    </Suspense>
  );
}

function AnatomyView() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const params = useSearchParams();

  // Deep link from a disease page: /anatomy?disease=af — the binding comes from
  // lib/atlas.ts, so the 3D view shows the anatomy that disease actually damages.
  const linkedSlug = params.get("disease");
  // The user can also pick a disease in-page; that choice wins until the URL changes.
  const [pickedSlug, setPickedSlug] = useState<string | null>(null);
  // The structure whose atlas spread is open. Defaulting to the LV is deliberate:
  // it is the chamber every other structure is described relative to.
  const [plateId, setPlateId] = useState<string>(() => params.get("structure") ?? "lv");
  const [query, setQuery] = useState("");
  const [diseases, setDiseases] = useState<Disease[]>([]);
  const [loadingList, setLoadingList] = useState(true);

  useEffect(() => {
    setPickedSlug(null);
  }, [linkedSlug]);

  const diseaseSlug = pickedSlug ?? linkedSlug;
  const binding = diseaseSlug ? atlasFor(diseaseSlug) : undefined;

  const [label, setLabel] = useState<string | null>(null);

  useEffect(() => {
    if (!diseaseSlug) {
      setLabel(null);
      return;
    }
    // Prefer the disease's own name from the API; fall back to the slug.
    let cancelled = false;
    import("@/lib/api")
      .then(({ api }) => api.disease(diseaseSlug, lang))
      .then((d) => !cancelled && setLabel(d.name))
      .catch(() => !cancelled && setLabel(diseaseSlug.replaceAll("-", " ")));
    return () => {
      cancelled = true;
    };
  }, [diseaseSlug, lang]);

  // The selectable list is driven by the atlas, not the API: a disease that has
  // no anatomical binding must never appear as a selectable target.
  useEffect(() => {
    let cancelled = false;
    import("@/lib/api")
      .then(({ api }) => api.diseases(lang))
      .then((r) => !cancelled && setDiseases(r.items))
      .catch(() => !cancelled && setDiseases([]))
      .finally(() => !cancelled && setLoadingList(false));
    return () => {
      cancelled = true;
    };
  }, [lang]);

  const selectable = useMemo(() => {
    const q = query.trim().toLowerCase();
    return diseases
      .filter((d) => DISEASE_ATLAS[d.slug])
      .filter((d) => !q || d.name.toLowerCase().includes(q) || d.slug.includes(q));
  }, [diseases, query]);

  const hasDeepLink = Boolean(linkedSlug);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "اطلس سه‌بعدی" : "3D atlas" },
        ]}
        eyebrow={fa ? "اطلس سه‌بعدی" : "3D atlas"}
        title={fa ? "قلب تعاملی" : "Interactive Heart"}
        description={
          binding
            ? lang === "fa"
              ? binding.rationale_fa
              : binding.rationale_en
            : fa
              ? "چرخش، انتخاب ساختار، پنهان‌سازی و نمای مقطعی. یک بیماری انتخاب کنید تا ساختارهای آسیب‌دیده در مدل روشن شوند."
              : "Rotate, select structures, hide layers and switch to a section view. Pick a disease to light up the structures it damages."
        }
      />

      {binding && (
        <div className="glass mb-4 flex flex-wrap items-center gap-3 p-3">
          <span className="chip border-accent/40 bg-accent/10 text-accent-soft">
            {label ?? diseaseSlug}
          </span>
          <span className="text-xs text-fg-muted">
            {fa ? "ساختارهای هایلایت‌شده:" : "Highlighted structures:"}
          </span>
          <span className="flex flex-wrap gap-1.5">
            {binding.focus.map((id) => (
              <code
                key={id}
                className="rounded-md border border-white/10 bg-white/5 px-1.5 py-0.5 text-[11px] text-fg"
              >
                {id}
              </code>
            ))}
          </span>
          {pickedSlug && (
            <button
              onClick={() => setPickedSlug(null)}
              className="btn-ghost ml-auto !py-1 !text-[11px]"
            >
              {fa ? "نمای پایه" : "Clear selection"}
            </button>
          )}
        </div>
      )}

      <HeartModel
        key={diseaseSlug ?? "default"}
        lang={lang}
        initialScenario={binding?.scenario ?? null}
        initialFocus={binding?.focus ?? null}
        initialLabel={label}
        selected={plateId}
        onSelect={(id) => id && setPlateId(id)}
      />

      {/* EVERY STRUCTURE HAS ITS OWN PLATE.
          The 3D scene is one way to explore; this is the other, and it does not
          need a GPU. Selecting a plate also focuses the model, so the two views
          stay in step. */}
      <section className="mt-6" aria-labelledby="atlas-plates">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="atlas-plates" className="text-sm font-semibold text-fg-strong">
              {fa ? "اطلس ساختارها" : "Structure atlas"}
            </h2>
            <p className="mt-0.5 text-xs text-fg-muted">
              {fa
                ? "برای هر ساختار یک صفحهٔ کامل: اجزا، پیوستگی، ابعاد، شرح و کاربرد بالینی."
                : "A full page for every structure: parts, continuity, dimensions, description, and clinical use."}
            </p>
          </div>
          <label className="w-full sm:w-56">
            <span className="sr-only">{fa ? "انتخاب ساختار" : "Choose a structure"}</span>
            <select
              value={plateId}
              onChange={(e) => setPlateId(e.target.value)}
              className="input !py-1.5 !text-[11px]"
            >
              {atlasStructureList().map((s, i) => (
                <option key={s.id} value={s.id}>
                  {String(i + 1).padStart(2, "0")} — {fa ? s.name_fa : s.name_en}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px] xl:grid-cols-[minmax(0,1fr)_380px]">
          <AtlasPanel structureId={plateId} lang={lang} onSwitch={setPlateId} />
          <div className="glass h-fit p-3">
            <h3 className="text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
              {fa ? "همهٔ نوزده ساختار" : "All nineteen structures"}
            </h3>
            <ol className="mt-2 space-y-0.5">
              {atlasStructureList().map((s, i) => (
                <li key={s.id}>
                  <button
                    onClick={() => setPlateId(s.id)}
                    aria-current={s.id === plateId ? "true" : undefined}
                    className={`flex w-full items-baseline gap-2 rounded px-1.5 py-1 text-left text-[11px] transition ${
                      s.id === plateId
                        ? "bg-accent/12 text-accent-soft"
                        : "text-fg hover:bg-white/5"
                    }`}
                  >
                    <span className="font-mono text-[10px] tabular-nums opacity-45">
                      {String(i + 1).padStart(2, "0")}
                    </span>
                    <span className="truncate">{fa ? s.name_fa : s.name_en}</span>
                  </button>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </section>

      {/* Disease-driven highlighting, discoverable without a deep link. */}
      <section className="mt-6" aria-labelledby="atlas-picker">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="atlas-picker" className="text-sm font-semibold text-fg-strong">
              {fa ? "کدام بیماری را ببینم؟" : "See a disease in the model"}
            </h2>
            <p className="mt-0.5 text-xs text-fg-muted">
              {fa
                ? "هر بیماری فقط ساختارهایی را روشن می‌کند که واقعاً آسیب می‌زند."
                : "Each disease lights up only the structures it actually damages."}
            </p>
          </div>
          <div className="w-full sm:w-64">
            <GlassSearch
              value={query}
              onChange={setQuery}
              placeholder={fa ? "جست‌وجوی بیماری…" : "Search a disease…"}
            />
          </div>
        </div>

        {loadingList ? (
          <LoadingSkeleton rows={2} />
        ) : selectable.length === 0 ? (
          <EmptyState
            title={fa ? "بیماری‌ای یافت نشد" : "No disease found"}
            description={
              fa
                ? "عبارت دیگری را امتحان کنید."
                : "Try a different search term."
            }
            action={
              <button onClick={() => setQuery("")} className="btn-ghost !py-1.5 !text-xs">
                {fa ? "پاک کردن جست‌وجو" : "Clear search"}
              </button>
            }
          />
        ) : (
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {selectable.map((d) => {
              const active = d.slug === diseaseSlug;
              return (
                <button
                  key={d.slug}
                  onClick={() => setPickedSlug(active ? null : d.slug)}
                  aria-pressed={active}
                  className={`glass card-hover p-3 text-start transition ${
                    active ? "!border-accent/50 !bg-accent/10" : ""
                  }`}
                >
                  <span className="block text-sm font-medium text-fg-strong">{d.name}</span>
                  <span className="mt-0.5 block text-[11px] text-fg-muted">
                    {DISEASE_ATLAS[d.slug].focus.length}{" "}
                    {fa ? "ساختار" : "structures"}
                    {DISEASE_ATLAS[d.slug].scenario ? (fa ? " · نمای آسیب" : " · lesion overlay") : ""}
                  </span>
                </button>
              );
            })}
          </div>
        )}
      </section>

      {hasDeepLink && (
        <p className="mt-3 text-[11px] text-fg-muted">
          {fa
            ? "این نما از صفحهٔ بیماری باز شده است."
            : "This view was opened from a disease page."}
        </p>
      )}

      <Disclaimer />
    </div>
  );
}
