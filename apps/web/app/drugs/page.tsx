"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { DrugSummary } from "@/lib/types";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { IconAlert, IconArrow, IconSearch } from "@/components/Icons";

export default function DrugsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<DrugSummary[]>([]);
  const [classes, setClasses] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [cls, setCls] = useState("");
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
    return items.filter(
      (d) => (!cls || d.class_code === cls) && (!n || d.name.toLowerCase().includes(n) || d.slug.includes(n)),
    );
  }, [items, q, cls]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "فارماکولوژی" : "Pharmacology"}
        title={fa ? "بانک جامع داروها" : "Drug Library"}
        description={
          fa
            ? "مکانیسم اثر، دوز، تنظیم کلیوی و کبدی، پایش، سمیت و تداخل‌های هر دارو."
            : "Mechanism, dosing, renal/hepatic adjustment, monitoring, toxicity and interactions."
        }
      />

      <div className="mb-4 flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input className="field ps-9" placeholder={fa ? "جستجوی دارو…" : "Search drugs…"} value={q} onChange={(e) => setQ(e.target.value)} />
        </div>
        <select className="field sm:w-56" value={cls} onChange={(e) => setCls(e.target.value)}>
          <option value="">{fa ? "همه کلاس‌ها" : "All classes"}</option>
          {classes.map((c) => (
            <option key={c} value={c}>{c.replaceAll("-", " ")}</option>
          ))}
        </select>
      </div>

      {state === "loading" && <Spinner />}
      {state === "error" && <ErrorBox message={fa ? "خطا در دریافت داده" : "Failed to load drugs"} onRetry={load} />}

      {state === "ready" && (
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((d) => (
            <Link key={d.slug} href={`/drugs/${d.slug}`} className="card card-hover group p-4">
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
              <span className="mt-2.5 inline-flex items-center gap-1 text-[11px] font-medium text-mint-400/80 group-hover:text-mint-300">
                {fa ? "جزئیات دارو" : "Drug detail"}
                <IconArrow className="h-3.5 w-3.5 flip-rtl" />
              </span>
            </Link>
          ))}
        </div>
      )}
      {state === "ready" && filtered.length === 0 && (
        <div className="card p-8 text-center text-sm text-slate-500">{fa ? "دارویی یافت نشد." : "No drugs found."}</div>
      )}
      <Disclaimer />
    </div>
  );
}
