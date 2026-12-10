"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { Disease } from "@/lib/types";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { IconSearch, IconArrow } from "@/components/Icons";

export default function DiseasesPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<Disease[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<string>("");
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  const load = () => {
    setState("loading");
    api
      .diseases(lang)
      .then((r) => {
        setItems(r.items);
        setCategories(r.categories);
        setState("ready");
      })
      .catch(() => setState("error"));
  };

  useEffect(load, [lang]);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return items.filter(
      (d) =>
        (!cat || d.category === cat) &&
        (!needle || d.name.toLowerCase().includes(needle) || d.slug.includes(needle)),
    );
  }, [items, q, cat]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "پایگاه دانش" : "Knowledge base"}
        title={fa ? "اطلس بیماری‌های قلبی" : "Disease Atlas"}
        description={
          fa
            ? "پاتوفیزیولوژی، علائم، تشخیص و درمان هر بیماری با ارجاع به گایدلاین‌های ESC و AHA/ACC."
            : "Pathophysiology, symptoms, diagnosis and treatment with ESC and AHA/ACC guideline references."
        }
      />

      <div className="mb-4 flex flex-col gap-2.5 sm:flex-row">
        <div className="relative flex-1">
          <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
          <input
            className="field ps-9"
            placeholder={fa ? "جستجوی بیماری…" : "Search diseases…"}
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <select className="field sm:w-56" value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">{fa ? "همه دسته‌ها" : "All categories"}</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c.replaceAll("-", " ")}
            </option>
          ))}
        </select>
      </div>

      {state === "loading" && <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />}
      {state === "error" && <ErrorBox message={fa ? "خطا در دریافت داده" : "Failed to load diseases"} onRetry={load} />}

      {state === "ready" && (
        <>
          <p className="mb-3 text-[12px] text-slate-500">
            {filtered.length} {fa ? "بیماری" : "conditions"}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map((d) => (
              <Link key={d.slug} href={`/diseases/${d.slug}`} className="card card-hover group flex flex-col p-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="chip">{d.category.replaceAll("-", " ")}</span>
                  {d.icd10 && <span className="text-[10px] font-mono text-slate-600">{d.icd10}</span>}
                </div>
                <h2 className="mt-2.5 text-[15px] font-semibold leading-snug text-white">{d.name}</h2>
                <p className="mt-1.5 line-clamp-3 flex-1 text-[12px] leading-relaxed text-slate-500">{d.summary}</p>
                <span className="mt-3 inline-flex items-center gap-1 text-[11px] font-medium text-mint-400/80 group-hover:text-mint-300">
                  {fa ? "مشاهده جزئیات" : "Open"}
                  <IconArrow className="h-3.5 w-3.5 flip-rtl" />
                </span>
              </Link>
            ))}
          </div>
          {filtered.length === 0 && (
            <div className="card p-8 text-center text-sm text-slate-500">
              {fa ? "نتیجه‌ای پیدا نشد." : "No results."}
            </div>
          )}
        </>
      )}
      <Disclaimer />
    </div>
  );
}
