"use client";

/**
 * The provider registry, as a page.
 *
 * This exists because "we support 30 specialties" is only credible if a reader can
 * see *what* supports them and in what state. So the page leads with the counts of
 * what is actually connected, then the section coverage, then the providers
 * grouped by layer — with the gated ones included and named, because a missing
 * point-of-care database is a finding, not something to hide.
 *
 * Every status word is spelled out. Colour is decoration; the word is the signal.
 */

import { useCallback, useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { LoadingSkeleton } from "@/components/design";
import { providersApi } from "@/lib/providers-api";
import type { Provider, ProviderCoverage, ProviderRegistry, ProviderStatus } from "@/lib/types";

const STATUS_TONE: Record<ProviderStatus, string> = {
  CONNECTED: "border-emerald-500/30 bg-emerald-500/10 text-emerald-700 dark:text-emerald-400",
  AVAILABLE: "border-sky-500/30 bg-sky-500/10 text-sky-700 dark:text-sky-400",
  REQUIRES_API_KEY: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400",
  REQUIRES_SUBSCRIPTION: "border-amber-500/30 bg-amber-500/10 text-amber-700 dark:text-amber-400",
  WEB_ONLY: "border-violet-500/30 bg-violet-500/10 text-violet-700 dark:text-violet-400",
  LICENSE_RESTRICTED: "border-rose-500/30 bg-rose-500/10 text-rose-700 dark:text-rose-400",
  UNAVAILABLE: "border-neutral-500/30 bg-neutral-500/10 text-neutral-600 dark:text-neutral-400",
  ERROR: "border-rose-600/40 bg-rose-600/10 text-rose-700 dark:text-rose-400",
};

const STATUS_FA: Record<ProviderStatus, string> = {
  CONNECTED: "متصل",
  AVAILABLE: "در دسترس",
  REQUIRES_API_KEY: "نیازمند کلید",
  REQUIRES_SUBSCRIPTION: "نیازمند اشتراک",
  WEB_ONLY: "فقط وب",
  LICENSE_RESTRICTED: "محدودیت مجوز",
  UNAVAILABLE: "ناموجود",
  ERROR: "خطا",
};

export default function ProvidersPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [reg, setReg] = useState<ProviderRegistry | null>(null);
  const [cov, setCov] = useState<ProviderCoverage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [layer, setLayer] = useState<string>("");

  const load = useCallback(async () => {
    try {
      setError(null);
      const [r, c] = await Promise.all([
        providersApi.list(layer ? { layer } : undefined),
        providersApi.coverage(),
      ]);
      setReg(r);
      setCov(c);
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    }
  }, [layer]);

  useEffect(() => {
    void load();
  }, [load]);

  const grouped = (reg?.providers ?? []).reduce<Record<string, Provider[]>>((acc, p) => {
    (acc[p.layer] ??= []).push(p);
    return acc;
  }, {});

  const layerNames = reg?.summary.by_layer ?? {};

  return (
    <div className="mx-auto max-w-5xl px-4 py-6">
      <PageHeader
        title={fa ? "ثبت منابع" : "Provider registry"}
        description={
          fa
            ? "چه منبعی، در چه حالتی، برای کدام بخش — و چرا."
            : "Which source, in what state, for which section — and why."
        }
      />

      {error && <ErrorBox message={error} />}

      {!reg && !error && <LoadingSkeleton />}

      {reg && (
        <>
          {/* The headline numbers. Deliberately "connected", not "available". */}
          <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
            <Stat label={fa ? "منابع" : "Providers"} value={reg.summary.total} />
            <Stat
              label={fa ? "متصل" : "Connected"}
              value={reg.summary.by_status.CONNECTED ?? 0}
              tone="text-emerald-600 dark:text-emerald-400"
            />
            <Stat
              label={fa ? "محدودشده" : "Gated"}
              value={
                (reg.summary.by_status.REQUIRES_SUBSCRIPTION ?? 0) +
                (reg.summary.by_status.REQUIRES_API_KEY ?? 0) +
                (reg.summary.by_status.LICENSE_RESTRICTED ?? 0)
              }
              tone="text-amber-600 dark:text-amber-400"
            />
            <Stat
              label={fa ? "ناموجود" : "Unavailable"}
              value={reg.summary.by_status.UNAVAILABLE ?? 0}
              tone="text-neutral-500"
            />
          </div>

          {reg.summary.verified_on && (
            <p className="mb-3 font-mono text-[10px] opacity-40">
              {fa ? "آخرین بازبینی: " : "registry verified "}
              {reg.summary.verified_on}
            </p>
          )}

          {/* Section coverage — the honest answer to "two resource levels". */}
          {cov && (
            <section className="mb-5">
              <h2 className="mb-1.5 text-[12px] font-semibold tracking-wide uppercase opacity-55">
                {fa ? "پوشش هفت بخش" : "Coverage by section"}
              </h2>
              <div className="space-y-1">
                {cov.section_order.map((key) => {
                  const s = cov.sections[key];
                  const tone =
                    s.verdict === "sourced"
                      ? "bg-emerald-500"
                      : s.verdict === "partial"
                        ? "bg-amber-500"
                        : "bg-rose-500";
                  return (
                    <div
                      key={key}
                      className="flex items-center gap-2 rounded-md border border-black/10 px-2 py-1 text-[11px] dark:border-white/10"
                    >
                      <span className={`h-1.5 w-1.5 shrink-0 rounded-full ${tone}`} aria-hidden />
                      <span className="w-40 shrink-0 font-medium">{key}</span>
                      <span className="flex-1 opacity-55">
                        {s.connected_count} {fa ? "منبع متصل" : "connected"}
                        {s.usable_count > s.connected_count &&
                          ` · ${s.usable_count - s.connected_count} ${fa ? "در دسترس" : "available"}`}
                      </span>
                      <span className="font-mono text-[9.5px] opacity-40">{s.verdict}</span>
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {/* Layer filter */}
          <div className="mb-2 flex flex-wrap gap-1">
            <button
              onClick={() => setLayer("")}
              className={`rounded-full border px-2 py-0.5 text-[10.5px] ${
                layer === ""
                  ? "border-sky-500/40 bg-sky-500/10 text-sky-700 dark:text-sky-400"
                  : "border-black/10 opacity-60 dark:border-white/10"
              }`}
            >
              {fa ? "همه" : "All"}
            </button>
            {Object.entries(layerNames).map(([k, v]) => (
              <button
                key={k}
                onClick={() => setLayer(layer === k ? "" : k)}
                className={`rounded-full border px-2 py-0.5 text-[10.5px] ${
                  layer === k
                    ? "border-sky-500/40 bg-sky-500/10 text-sky-700 dark:text-sky-400"
                    : "border-black/10 opacity-60 dark:border-white/10"
                }`}
              >
                L{k} · {fa ? v.name_fa : v.name_en}{" "}
                <span className="opacity-50">
                  {v.connected}/{v.providers}
                </span>
              </button>
            ))}
          </div>

          {/* Providers, by layer */}
          {Object.entries(grouped)
            .sort(([a], [b]) => Number(a) - Number(b))
            .map(([l, items]) => (
              <section key={l} className="mb-4">
                <h2 className="mb-1 text-[12px] font-semibold tracking-wide uppercase opacity-55">
                  {`L${l} · `}
                  {fa ? layerNames[l]?.name_fa : layerNames[l]?.name_en}
                </h2>
                <div className="space-y-1.5">
                  {items.map((p) => (
                    <article
                      key={p.id}
                      className="rounded-lg border border-black/10 p-2 dark:border-white/10"
                    >
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[12px] font-semibold">{p.name}</span>
                        <span
                          className={`rounded-full border px-1.5 py-px text-[9px] font-medium ${STATUS_TONE[p.status]}`}
                        >
                          {fa ? STATUS_FA[p.status] : p.status}
                        </span>
                        <span className="font-mono text-[9px] opacity-35">{p.id}</span>
                      </div>

                      <p className="mt-0.5 text-[10.5px] leading-relaxed opacity-70">
                        {fa ? p.note_fa : p.note_en}
                      </p>

                      <dl className="mt-1 grid grid-cols-2 gap-x-3 gap-y-0.5 text-[9.5px] sm:grid-cols-4">
                        <Field k={fa ? "بخش‌ها" : "sections"} v={p.sections.join(", ") || "—"} />
                        <Field
                          k={fa ? "مجوز" : "licence"}
                          v={p.licence}
                          title={p.licence}
                        />
                        <Field k={fa ? "محدودیت نرخ" : "rate"} v={p.rate_limit} />
                        <Field
                          k={fa ? "تازگی" : "freshness"}
                          v={p.freshness}
                        />
                        {p.endpoint && (
                          <Field
                            k={fa ? "نقطهٔ پایانی" : "endpoint"}
                            v={p.endpoint.replace(/^https?:\/\//, "")}
                            title={p.endpoint}
                          />
                        )}
                        <Field k={fa ? "احراز" : "auth"} v={p.auth} />
                        <Field
                          k={fa ? "آخرین همگام‌سازی" : "last sync"}
                          v={p.last_sync ?? "—"}
                        />
                        <Field
                          k={fa ? "پایش خطا" : "errors"}
                          v={p.error_monitoring}
                        />
                      </dl>
                    </article>
                  ))}
                </div>
              </section>
            ))}

          <p className="mt-3 text-[10.5px] leading-relaxed opacity-50">
            {fa ? reg.note_fa : reg.note_en}
          </p>
        </>
      )}

      <p className="mt-3 rounded-lg border border-amber-500/25 bg-amber-500/5 p-2 text-[10.5px] leading-relaxed opacity-70">
        {fa
          ? "این صفحه منابع داده را توصیف می‌کند، نه محتوای بالینی. متصل‌بودن یک منبع یعنی سیستم می‌تواند آن را بخواند؛ دربارهٔ قوت شواهد آن چیزی نمی‌گوید. تصمیم درمانی بر پایهٔ قوی‌ترین شاهد در دسترس است، نه بر پایهٔ در دسترس‌ترین منبع."
          : "This page describes data sources, not clinical content. A source being connected means the system can read it; it says nothing about whether the evidence it carries is strong. A treatment decision rests on the strongest available evidence, not on the most reachable source."}
      </p>
      <Disclaimer />
    </div>
  );
}

function Stat({ label, value, tone }: { label: string; value: number; tone?: string }) {
  return (
    <div className="rounded-lg border border-black/10 p-2 dark:border-white/10">
      <p className={`text-[20px] font-bold leading-none ${tone ?? ""}`}>{value}</p>
      <p className="mt-0.5 text-[10px] opacity-50">{label}</p>
    </div>
  );
}

function Field({ k, v, title }: { k: string; v: string; title?: string }) {
  return (
    <div className="min-w-0" title={title ?? v}>
      <dt className="text-[8.5px] tracking-wide uppercase opacity-35">{k}</dt>
      <dd className="truncate opacity-70">{v}</dd>
    </div>
  );
}
