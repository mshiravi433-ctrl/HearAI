"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { DrugSummary } from "@/lib/types";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconAlert, IconArrow, IconSearch } from "@/components/Icons";

export default function DrugsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<DrugSummary[]>([]);
  const [classes, setClasses] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [cls, setCls] = useState("");
  const [origin, setOrigin] = useState<"" | "herbal" | "synthetic">("");
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  const load = () => {
    setState("loading");
    api
      .drugs(lang)
      .then((r) => {
        setItems(r.items);
        setClasses(r.classes);
        setState("ready");
      })
      .catch(() => setState("error"));
  };
  useEffect(load, [lang]);

  const filtered = useMemo(() => {
    const n = q.trim().toLowerCase();
    return items.filter((d) => {
      if (cls && d.class_code !== cls) return false;
      const isHerbal = d.origin === "herbal" || d.origin === "supplement";
      if (origin === "herbal" && !isHerbal) return false;
      if (origin === "synthetic" && isHerbal) return false;
      if (!n) return true;
      return (
        d.name.toLowerCase().includes(n) ||
        d.slug.includes(n) ||
        (d.brand_names ?? []).some((b) => b.toLowerCase().includes(n))
      );
    });
  }, [items, q, cls, origin]);

  const herbalCount = items.filter((d) => d.origin === "herbal" || d.origin === "supplement").length;

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "داروها" : "Drugs" },
        ]}
        eyebrow={fa ? "فارماکولوژی" : "Pharmacology"}
        title={fa ? "بانک جامع داروها" : "Drug Library"}
        description={
          fa
            ? "مکانیسم اثر، دوز، تنظیم کلیوی و کبدی، پایش، سمیت و تداخل‌های هر دارو."
            : "Mechanism, dosing, renal/hepatic adjustment, monitoring, toxicity and interactions."
        }
      />

      <div className="mb-3">
        <Link
          href="/drugs/compare"
          className="inline-flex items-center gap-1.5 rounded-lg border border-brand-cyan/30 bg-brand-cyan/[0.07] px-3 py-1.5 text-[11.5px] text-brand-cyan transition hover:bg-brand-cyan/15"
        >
          {fa ? "مقایسه دو دارو" : "Compare two drugs"} →
        </Link>
      </div>

      <div className="mb-4 flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input className="field ps-9" placeholder={fa ? "جستجوی دارو…" : "Search drugs…"} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className="field sm:w-48" value={cls} onChange={(e) => setCls(e.target.value)}>
          <option value="">{fa ? "همه کلاس‌ها" : "All classes"}</option>
          {classes.map((c) => (
            <option key={c} value={c}>{c.replaceAll("-", " ")}</option>
          ))}
        </select>
        <div className="flex gap-1.5">
          {([
            ["", fa ? "همه" : "All"],
            ["synthetic", fa ? "دارویی" : "Conventional"],
            ["herbal", fa ? `گیاهی (${herbalCount})` : `Herbal (${herbalCount})`],
          ] as const).map(([key, label]) => (
            <button
              key={key}
              onClick={() => setOrigin(key)}
              className={`rounded-lg px-2.5 py-2 text-[11px] font-medium transition ${
                origin === key
                  ? "bg-mint-500/15 text-mint-300 ring-1 ring-mint-400/30"
                  : "text-slate-400 hover:bg-white/[0.04] hover:text-slate-200"
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {state === "loading" && <LoadingSkeleton rows={3} />}
      {state === "error" && (
        <EmptyState
          title={fa ? "خطا در دریافت داده" : "Failed to load drugs"}
          description={fa ? "اتصال به API برقرار نشد." : "The API could not be reached."}
          action={
            <button onClick={load} className="btn-ghost !py-1.5 !text-xs">
              {fa ? "تلاش دوباره" : "Try again"}
            </button>
          }
        />
      )}

      {state === "ready" && (
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((d) => (
            <Link key={d.slug} href={`/drugs/${d.slug}`} className="glass card-hover group p-4">
              <div className="flex items-start justify-between gap-2">
                <h2 className="text-[14px] font-semibold leading-snug text-white">{d.name}</h2>
                {d.high_alert && (
                  <span className="chip shrink-0 border-coral-500/30 bg-coral-500/10 text-coral-400">
                    <IconAlert className="h-3 w-3" />
                    {fa ? "پرخطر" : "High-alert"}
                  </span>
                )}
              </div>
              <p className="mt-1 line-clamp-2 text-[12px] text-slate-500">{d.drug_class}</p>
              {(d.origin === "herbal" || d.origin === "supplement") && (
                <span className="mt-1.5 inline-flex rounded bg-emerald-500/10 px-1.5 py-0.5 text-[9.5px] font-semibold uppercase tracking-wide text-emerald-300">
                  {d.origin === "herbal" ? (fa ? "گیاهی" : "Herbal") : fa ? "مکمل" : "Supplement"}
                </span>
              )}
              {d.brand_names?.length ? (
                <p className="mt-1 line-clamp-1 text-[10.5px] text-slate-600">
                  {fa ? "نام تجاری: " : "Brands: "}
                  {d.brand_names.slice(0, 3).join(" · ")}
                </p>
              ) : null}
              <span className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-medium text-mint-400/80 group-hover:text-mint-300">
                {fa ? "جزئیات دارو" : "Drug detail"}
                <IconArrow className="h-3.5 w-3.5 flip-rtl" />
              </span>
            </Link>
          ))}
        </div>
      )}
      {state === "ready" && filtered.length === 0 && (
        <div className="glass p-8 text-center text-sm text-slate-500">{fa ? "دارویی یافت نشد." : "No drugs found."}</div>
      )}
      <Disclaimer />
    </div>
  );
}
