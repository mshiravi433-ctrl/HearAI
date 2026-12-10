"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import type { Disease } from "@/lib/types";
import { PageHeader, Disclaimer } from "@/components/ui";
import { IconSearch, IconArrow, IconHeart } from "@/components/Icons";
import { EmptyState, GlassSearch, LoadingSkeleton, MedicalDataTable } from "@/components/design";
import { atlasFor } from "@/lib/atlas";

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
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "بیماری‌ها" : "Diseases" },
        ]}
        eyebrow={fa ? "پایگاه دانش" : "Knowledge base"}
        title={fa ? "اطلس بیماری‌های قلبی" : "Disease Atlas"}
        description={
          fa
            ? "پاتوفیزیولوژی، علائم، تشخیص و درمان هر بیماری با ارجاع به گایدلاین‌های ESC و AHA/ACC."
            : "Pathophysiology, symptoms, diagnosis and treatment with ESC and AHA/ACC guideline references."
        }
      />

      <div className="mb-4 flex flex-col gap-2.5 sm:flex-row">
        <GlassSearch
          value={q}
          onChange={setQ}
          placeholder={fa ? "جستجوی بیماری…" : "Search diseases…"}
          className="flex-1"
        />
        <select className="field sm:w-60" value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">{fa ? "همه دسته‌ها" : "All categories"}</option>
          {categories.map((c) => (
            <option key={c} value={c}>
              {c.replaceAll("-", " ")}
            </option>
          ))}
        </select>
      </div>

      {/* category chips double as filters and as a read on coverage */}
      {state === "ready" && categories.length > 1 && (
        <div className="mb-4 flex flex-wrap gap-1.5">
          <button
            onClick={() => setCat("")}
            className="chip transition"
            style={
              !cat
                ? { borderColor: "rgba(34,211,238,.4)", color: "var(--accent-cyan)", background: "rgba(34,211,238,.09)" }
                : undefined
            }
          >
            {fa ? "همه" : "All"} · {items.length}
          </button>
          {categories.map((c) => {
            const n = items.filter((d) => d.category === c).length;
            const on = cat === c;
            return (
              <button
                key={c}
                onClick={() => setCat(on ? "" : c)}
                className="chip transition"
                style={
                  on
                    ? { borderColor: "rgba(34,211,238,.4)", color: "var(--accent-cyan)", background: "rgba(34,211,238,.09)" }
                    : undefined
                }
              >
                {c.replaceAll("-", " ")} · {n}
              </button>
            );
          })}
        </div>
      )}

      {state === "loading" && <LoadingSkeleton rows={3} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" />}
      {state === "error" && (
        <EmptyState
          title={fa ? "داده دریافت نشد" : "Could not load"}
          description={fa ? "اتصال به API برقرار نشد." : "The API could not be reached."}
          icon={<IconHeart className="h-5 w-5 text-coral-400" />}
          action={
            <button onClick={load} className="btn-ghost !py-1.5 !text-xs">
              {fa ? "تلاش دوباره" : "Try again"}
            </button>
          }
        />
      )}

      {state === "ready" && (
        <>
          <p className="mb-3 text-[12px] text-slate-500">
            {filtered.length} {fa ? "بیماری" : "conditions"}
          </p>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {filtered.map((d) => {
              const in3d = Boolean(atlasFor(d.slug));
              return (
                <Link key={d.slug} href={`/diseases/${d.slug}`} className="glass card-hover group flex flex-col p-4">
                  <div className="flex items-center justify-between gap-2">
                    <span className="chip">{d.category.replaceAll("-", " ")}</span>
                    {d.icd10 && <span className="font-mono text-[10px] text-slate-600">{d.icd10}</span>}
                  </div>
                  <h2 className="mt-2.5 text-[14.5px] font-semibold leading-snug text-white">{d.name}</h2>
                  <p className="mt-1.5 line-clamp-3 flex-1 text-[12px] leading-relaxed text-slate-500">{d.summary}</p>
                  <div className="mt-3 flex items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1 text-[11px] font-medium text-mint-400/90 transition group-hover:text-mint-300">
                      {fa ? "مشاهده" : "Open"}
                      <IconArrow className="h-3.5 w-3.5 transition group-hover:translate-x-0.5 flip-rtl" />
                    </span>
                    {in3d && (
                      <span
                        className="rounded-full border px-1.5 py-0.5 text-[9px] font-medium"
                        style={{ borderColor: "rgba(34,211,238,.3)", color: "var(--accent-cyan)" }}
                        title={fa ? "نمایش روی قلب سه‌بعدی" : "Visualised on the 3D heart"}
                      >
                        3D
                      </span>
                    )}
                  </div>
                </Link>
              );
            })}
          </div>
          {filtered.length === 0 && (
            <EmptyState
              title={fa ? "نتیجه‌ای پیدا نشد" : "No results"}
              description={
                fa
                  ? "عبارت جستجو یا فیلتر دسته را تغییر دهید."
                  : "Try a different search term or clear the category filter."
              }
              icon={<IconSearch className="h-5 w-5 text-slate-500" />}
              action={
                <button
                  onClick={() => {
                    setQ("");
                    setCat("");
                  }}
                  className="btn-ghost !py-1.5 !text-xs"
                >
                  {fa ? "پاک کردن فیلترها" : "Clear filters"}
                </button>
              }
            />
          )}
        </>
      )}
      <Disclaimer />
    </div>
  );
}
