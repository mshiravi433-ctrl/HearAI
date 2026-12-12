"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Disclaimer, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconArrow, IconCube, IconSearch, IconShield } from "@/components/Icons";
import { api } from "@/lib/api";

type Item = Awaited<ReturnType<typeof api.procedures>>["items"][number];

const CATEGORY_FA: Record<string, string> = {
  "coronary-revascularisation": "بازگشایی کرونر",
  "valve-intervention": "مداخله دریچه",
  "structural-heart": "قلب ساختاری",
  electrophysiology: "الکتروفیزیولوژی",
  diagnostic: "تشخیصی",
  "mechanical-support": "حمایت مکانیکی",
  emergency: "اورژانسی",
};

const CATEGORY_EN: Record<string, string> = {
  "coronary-revascularisation": "Coronary revascularisation",
  "valve-intervention": "Valve intervention",
  "structural-heart": "Structural heart",
  electrophysiology: "Electrophysiology",
  diagnostic: "Diagnostic",
  "mechanical-support": "Mechanical support",
  emergency: "Emergency",
};

export default function ProceduresPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<Item[]>([]);
  const [categories, setCategories] = useState<string[]>([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState<string | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    let alive = true;
    setState("loading");
    api
      .procedures(lang)
      .then((r) => {
        if (!alive) return;
        setItems(r.items);
        setCategories(r.categories);
        setState("ready");
      })
      .catch(() => alive && setState("error"));
    return () => {
      alive = false;
    };
  }, [lang]);

  const filtered = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return items.filter((i) => {
      if (cat && i.category !== cat) return false;
      if (!needle) return true;
      return (
        i.name.toLowerCase().includes(needle) ||
        i.name_en.toLowerCase().includes(needle) ||
        i.name_fa.includes(q.trim())
      );
    });
  }, [items, q, cat]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "عمل‌ها" : "Procedures" },
        ]}
        eyebrow={fa ? "قلب و عروق" : "Cardiovascular"}
        title={fa ? "عمل‌ها و پروسیجرها" : "Surgeries & Procedures"}
        description={
          fa
            ? "شانزده پروسیجر قلبی با اندیکاسیون، رویکرد، مدت، بستری، عوارض، پیگیری، داروها و بیماری‌های مرتبط."
            : "Sixteen cardiac procedures with indications, approach, duration, length of stay, complications, follow-up, and linked drugs and diseases."
        }
      />

      <div className="glass mb-4 p-4">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
          <div className="relative flex-1">
            <IconSearch className="pointer-events-none absolute start-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder={fa ? "جستجوی پروسیجر…" : "Search procedures…"}
              className="w-full rounded-xl border border-white/10 bg-white/[0.03] py-2.5 ps-9 pe-3 text-sm text-slate-200 outline-none placeholder:text-slate-600 focus:border-mint-400/40"
            />
          </div>
          <div className="flex flex-wrap gap-1.5">
            <button
              onClick={() => setCat(null)}
              className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition ${
                cat === null ? "bg-mint-500/15 text-mint-300 ring-1 ring-mint-400/30" : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {fa ? "همه" : "All"}
            </button>
            {categories.map((c) => (
              <button
                key={c}
                onClick={() => setCat(c)}
                className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition ${
                  cat === c ? "bg-mint-500/15 text-mint-300 ring-1 ring-mint-400/30" : "text-slate-400 hover:text-slate-200"
                }`}
              >
                {fa ? (CATEGORY_FA[c] ?? c) : (CATEGORY_EN[c] ?? c)}
              </button>
            ))}
          </div>
        </div>
      </div>

      {state === "loading" && <LoadingSkeleton rows={3} />}
      {state === "error" && (
        <EmptyState
          title={fa ? "بارگذاری پروسیجرها ناموفق بود." : "Could not load procedures."}
          description={fa ? "اتصال به API برقرار نشد." : "The API could not be reached."}
          action={
            <button onClick={() => setCat((c) => c)} className="btn-ghost !py-1.5 !text-xs">
              {fa ? "تلاش دوباره" : "Try again"}
            </button>
          }
        />
      )}

      {state === "ready" && (
        <>
          <p className="mb-3 text-[11px] text-slate-500">
            {fa ? `${filtered.length} پروسیجر` : `${filtered.length} procedures`}
          </p>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {filtered.map((p) => (
              <Link
                key={p.slug}
                href={`/procedures/${p.slug}`}
                className="glass group flex flex-col p-4 transition hover:border-mint-400/30"
              >
                <div className="flex items-start justify-between gap-2">
                  <span className="rounded-md bg-mint-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-mint-300">
                    {fa ? (CATEGORY_FA[p.category] ?? p.category) : (CATEGORY_EN[p.category] ?? p.category)}
                  </span>
                  <IconCube className="h-4 w-4 text-slate-600 transition group-hover:text-mint-400" />
                </div>
                <h3 className="mt-2 font-display text-[15px] font-semibold leading-snug text-white">{p.name}</h3>
                <p className="mt-1.5 line-clamp-3 text-[12px] leading-relaxed text-slate-400">{p.summary}</p>
                <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 pt-3 text-[10.5px] text-slate-500">
                  {p.duration_min ? <span>⏱ {p.duration_min} {fa ? "دقیقه" : "min"}</span> : null}
                  {p.hospital_days != null ? (
                    <span>🏥 {p.hospital_days === 0 ? (fa ? "سرپایی" : "day case") : `${p.hospital_days} ${fa ? "روز" : "d"}`}</span>
                  ) : null}
                  {p.icd9 ? <span className="tabular-nums">ICD-9 {p.icd9}</span> : null}
                  <IconArrow className="ms-auto h-3.5 w-3.5 flip-rtl" />
                </div>
              </Link>
            ))}
          </div>

          <div className="glass mt-4 flex items-start gap-3 p-4">
            <IconShield className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <p className="text-[11.5px] leading-relaxed text-slate-400">
              {fa
                ? "این صفحات آموزشی‌اند. انتخاب و زمان‌بندی پروسیجر نیازمند تصمیم تیم قلب و بررسی موارد فردی است. اعداد مرگ‌ومیر و عوارض حدود مرکزی هستند و به مرکز و بیمار بستگی دارند."
                : "These pages are educational. Choosing and timing a procedure is a heart-team decision for the individual patient. Mortality and complication figures are centre-level approximations and vary by operator and patient."}
            </p>
          </div>
        </>
      )}
      <Disclaimer />
    </div>
  );
}
