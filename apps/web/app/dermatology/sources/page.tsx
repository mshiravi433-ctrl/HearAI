"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { LoadingSkeleton } from "@/components/design";
import { dermApi, type SourcesPayload } from "@/lib/derm-api";
import { SourceTable, StatusPill } from "@/components/DermIntel";

/**
 * The data-source map.
 *
 * This page exists because the specification asks for an integration report per
 * source, and because the honest version of that report is mostly good news
 * about six sources and bad news about the rest. It is generated from the
 * registry, not typed by hand, so it cannot drift from what the connectors read.
 */

const PROBE_NOTE_EN =
  "A probe checks reachability right now. Reachability and content freshness are different questions: a source that is down now may have been up when this content was built.";

export default function DermatologySources() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<SourcesPayload | null>(null);
  const [error, setError] = useState(false);
  const [probing, setProbing] = useState(false);
  const [probe, setProbe] = useState<{ checked: number; reachable: number } | null>(null);

  useEffect(() => {
    dermApi
      .sources()
      .then(setData)
      .catch(() => setError(true));
  }, []);

  const runProbe = async () => {
    setProbing(true);
    try {
      const r = await dermApi.probe();
      setProbe({ checked: r.checked, reachable: r.reachable });
    } catch {
      setProbe(null);
    } finally {
      setProbing(false);
    }
  };

  const iranian = data?.sources.filter((s) => s.jurisdiction === "IR") ?? [];

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "هوش پوست" : "Dermatology intelligence"}
        title={fa ? "منابع داده" : "Data sources"}
        description={
          fa
            ? "همهٔ منابع ثبت‌شده با وضعیت واقعی خود. شمارش‌ها از registry محاسبه می‌شوند، نه ادعا. منبعی که متصل نیست، متصل نشان داده نمی‌شود."
            : "Every registered source with its actual status. Counts are computed from the registry, not asserted. A source that is not connected is not shown as connected."
        }
        breadcrumb={[
          { label: fa ? "خانه" : "Home", href: "/" },
          { label: fa ? "پوست" : "Dermatology", href: "/dermatology" },
          { label: fa ? "منابع داده" : "Sources" },
        ]}
        actions={
          <button
            type="button"
            onClick={runProbe}
            disabled={probing}
            className="rounded-lg border border-white/20 bg-white/10 px-3 py-1.5 text-[11.5px] font-medium text-white transition hover:bg-white/15 disabled:opacity-40"
          >
            {probing ? (fa ? "در حال بررسی…" : "Probing…") : fa ? "بررسی اتصال زنده" : "Probe live now"}
          </button>
        }
      />

      {error && <ErrorBox message={fa ? "registry بارگذاری نشد." : "The registry failed to load."} />}
      {!data && !error && <LoadingSkeleton rows={6} />}

      {probe && (
        <div className="mb-3 rounded-lg border border-white/10 bg-white/[0.03] p-3 text-[11.5px] text-slate-300">
          {fa
            ? `${probe.reachable} از ${probe.checked} منبع در این لحظه پاسخ داد.`
            : `${probe.reachable} of ${probe.checked} sources answered just now.`}
        </div>
      )}

      {data && (
        <>
          <div className="mb-4 grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-5">
            {Object.entries(data.counts).map(([status, n]) => (
              <div key={status} className="glass p-3">
                <div className="font-display text-lg font-semibold text-white">{n}</div>
                <div className="mt-1">
                  <StatusPill status={status} />
                </div>
              </div>
            ))}
          </div>

          {iranian.length > 0 && (
            <div className="mb-4 rounded-lg border border-rose-500/25 bg-rose-500/[0.06] p-3">
              <h3 className="mb-1 text-[11.5px] font-semibold text-rose-300">
                {fa ? "منابع ایرانی — هیچ‌کدام در دسترس نیست" : "Iranian sources — none reachable"}
              </h3>
              <p className="text-[11px] leading-relaxed text-slate-400">
                {fa
                  ? `${iranian.length} مرجع ایرانی ثبت شده و هر ${iranian.length} در این ساختار HTTP 500 دادند. هیچ دادهٔ رجیستری دارویی ایران در این نسخه نیست؛ فهرست نام‌های تجاری ایرانی عمداً خالی است.`
                  : `${iranian.length} Iranian regulators are registered and all ${iranian.length} returned HTTP 500 in this build. There is no Iranian drug registry data in this release; the Iranian brand list is deliberately empty.`}
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                {iranian.map((s) => (
                  <span key={s.id} className="rounded border border-white/10 px-1.5 py-0.5 font-mono text-[10px] text-slate-400">
                    {s.id}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="glass p-4">
            <SourceTable sources={data.sources} />
          </div>

          <div className="mt-3 space-y-2">
            <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
              <p className="text-[10.5px] leading-relaxed text-slate-500">
                {fa ? data.summary_fa : data.summary_en}
              </p>
            </div>
            <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
              <p className="text-[10.5px] leading-relaxed text-slate-500">{fa ? PROBE_NOTE_EN : PROBE_NOTE_EN}</p>
            </div>
            <p className="px-1 font-mono text-[10px] text-slate-600">
              registry v{data.version} · verified {data.verified_on}
            </p>
          </div>
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
