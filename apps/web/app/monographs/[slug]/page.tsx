"use client";

import Link from "next/link";
import { use, useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Disclaimer, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconArrow, IconCheck, IconShield } from "@/components/Icons";
import { api } from "@/lib/api";

type Detail = Awaited<ReturnType<typeof api.monograph>>;

export default function MonographPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const { lang } = useLang();
  const fa = lang === "fa";
  const [data, setData] = useState<Detail | null>(null);
  const [error, setError] = useState(false);
  const [openQ, setOpenQ] = useState<number | null>(null);

  useEffect(() => {
    let alive = true;
    setData(null);
    setError(false);
    setOpenQ(null);
    api
      .monograph(slug, lang)
      .then((r) => alive && setData(r))
      .catch(() => alive && setError(true));
    return () => {
      alive = false;
    };
  }, [slug, lang]);

  const progress = useMemo(() => {
    if (typeof window === "undefined" || !data) return 0;
    const el = document.getElementById("mono-body");
    if (!el) return 0;
    const rect = el.getBoundingClientRect();
    const total = rect.height - window.innerHeight;
    if (total <= 0) return 100;
    return Math.min(100, Math.max(0, Math.round((-rect.top / total) * 100)));
  }, [data]);

  if (error) {
    return (
      <div className="animate-fade-up">
        <EmptyState
          title={fa ? "این جزوه یافت نشد." : "Monograph not found."}
          description={
            fa
              ? "این شناسه در فهرست جزوه‌ها نیست."
              : "That identifier is not in the monograph list."
          }
          action={
            <Link href="/monographs" className="btn-ghost !py-1.5 !text-xs">
              <IconArrow className="h-3.5 w-3.5 flip-rtl" />
              {fa ? "بازگشت به جزوه‌ها" : "Back to monographs"}
            </Link>
          }
        />
      </div>
    );
  }

  if (!data)
    return (
      <div className="space-y-3">
        <LoadingSkeleton rows={2} />
        <LoadingSkeleton rows={4} />
      </div>
    );

  return (
    <div className="animate-fade-up">
      <div className="fixed inset-x-0 top-0 z-40 h-0.5 bg-transparent">
        <div className="h-full bg-mint-400 transition-all" style={{ width: `${progress}%` }} />
      </div>

      <Link href="/monographs" className="mb-3 inline-flex items-center gap-1.5 text-[11.5px] text-slate-500 transition hover:text-mint-300">
        <IconArrow className="h-3.5 w-3.5 rotate-180 flip-rtl" />
        {fa ? "همه جزوه‌ها" : "All monographs"}
      </Link>

      <PageHeader
        eyebrow={`${data.topic.replace(/-/g, " ")} · ${data.level} · ${data.read_minutes}′`}
        title={data.title}
        description={data.summary}
        breadcrumb={[
          { label: fa ? "جزوه‌ها" : "Monographs", href: "/monographs" },
          { label: data.title },
        ]}
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <article id="mono-body" className="space-y-4 lg:col-span-8">
          {data.objectives.length > 0 && (
            <div className="glass border-mint-400/20 bg-mint-500/[0.04] p-5">
              <h2 className="text-[12px] font-semibold uppercase tracking-wider text-mint-300">
                {fa ? "اهداف یادگیری" : "Learning objectives"}
              </h2>
              <ul className="mt-2 space-y-1.5">
                {data.objectives.map((o, i) => (
                  <li key={i} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
                    <IconCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-mint-400" />
                    {o}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {data.sections.map((s, i) => (
            <section key={i} className="glass p-5">
              <div className="flex items-start gap-3">
                <span className="grid h-6 w-6 shrink-0 place-items-center rounded-lg bg-white/[0.06] text-[11px] font-semibold text-mint-300 tabular-nums">
                  {i + 1}
                </span>
                <div className="min-w-0 flex-1">
                  <h2 className="font-display text-[14.5px] font-semibold text-white">{s.heading}</h2>
                  <p className="mt-2 whitespace-pre-line text-[13px] leading-[1.85] text-slate-300">{s.body}</p>
                  {s.bullets?.length ? (
                    <ul className="mt-3 space-y-1.5 rounded-lg border border-white/[0.06] bg-white/[0.02] p-3">
                      {s.bullets.map((b, j) => (
                        <li key={j} className="flex gap-2 text-[12px] leading-relaxed text-slate-400">
                          <span className="mt-1.5 h-1 w-1 shrink-0 rounded-full bg-mint-400" />
                          {b}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              </div>
            </section>
          ))}

          {data.exam_questions?.length ? (
            <section className="glass p-5">
              <h2 className="text-[13px] font-semibold text-white">{fa ? "پرسش و پاسخ" : "Check yourself"}</h2>
              <div className="mt-3 space-y-2">
                {data.exam_questions.map((q, i) => (
                  <div key={i} className="rounded-lg border border-white/[0.06] bg-white/[0.02]">
                    <button
                      onClick={() => setOpenQ(openQ === i ? null : i)}
                      className="flex w-full items-start gap-2 p-3 text-start text-[12.5px] leading-relaxed text-slate-200"
                    >
                      <span className="mt-0.5 text-mint-400">Q{i + 1}</span>
                      <span className="flex-1">{fa ? q.q_fa : q.q_en}</span>
                      <IconArrow className={`mt-0.5 h-3.5 w-3.5 shrink-0 transition ${openQ === i ? "rotate-90" : ""}`} />
                    </button>
                    {openQ === i && (
                      <p className="border-t border-white/[0.06] p-3 text-[12px] leading-relaxed text-mint-200/90">
                        {fa ? q.a_fa : q.a_en}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </section>
          ) : null}
        </article>

        <aside className="space-y-3 lg:col-span-4">
          <div className="glass p-5 lg:sticky lg:top-4">
            <h3 className="flex items-center gap-1.5 text-[12px] font-semibold text-white">
              <IconShield className="h-4 w-4 text-mint-400" />
              {fa ? "نکات کلیدی" : "Key points"}
            </h3>
            <ul className="mt-2.5 space-y-2.5">
              {data.key_points.map((k, i) => (
                <li key={i} className="text-[12px] leading-relaxed text-slate-300">
                  <span className="me-1.5 font-semibold text-mint-400">{i + 1}.</span>
                  {k}
                </li>
              ))}
            </ul>
            {data.references?.length ? (
              <>
                <hr className="my-4 border-white/[0.07]" />
                <h4 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {fa ? "منابع" : "References"}
                </h4>
                <ul className="mt-2 space-y-1 text-[11px] text-slate-500">
                  {data.references.map((r, i) => (
                    <li key={i}>
                      {r.source} <span className="text-slate-600">· {r.year}</span>
                    </li>
                  ))}
                </ul>
              </>
            ) : null}
          </div>
        </aside>
      </div>

      <p className="mt-4 rounded-xl border border-white/[0.06] bg-white/[0.02] p-3 text-[11px] leading-relaxed text-slate-500">
        {data.disclaimer}
      </p>
      <Disclaimer />
    </div>
  );
}
