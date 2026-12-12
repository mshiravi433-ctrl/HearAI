"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { Disclaimer, ErrorBox, PageHeader, Spinner } from "@/components/ui";
import { EmptyState, LoadingSkeleton } from "@/components/design";
import { IconArrow, IconBook, IconGrad } from "@/components/Icons";
import { api } from "@/lib/api";

type Item = Awaited<ReturnType<typeof api.monographs>>["items"][number];

const TOPIC_EN: Record<string, string> = {
  ecg: "ECG", "heart-failure": "Heart failure", acs: "Acute coronary syndrome",
  arrhythmia: "Arrhythmia", pharmacology: "Pharmacology", valve: "Valvular disease",
  emergency: "Emergency", prevention: "Prevention", nursing: "Nursing",
  "special-population": "Special populations",
};

const TOPIC_FA: Record<string, string> = {
  ecg: "نوار قلب", "heart-failure": "نارسایی قلبی", acs: "سندرم کرونری حاد",
  arrhythmia: "آریتمی", pharmacology: "داروشناسی", valve: "بیماری دریچه‌ای",
  emergency: "اورژانس", prevention: "پیشگیری", nursing: "پرستاری",
  "special-population": "گروه‌های خاص",
};

const LEVEL_FA: Record<string, string> = {
  foundation: "پایه", intermediate: "متوسط", advanced: "پیشرفته",
};

export default function MonographsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [items, setItems] = useState<Item[]>([]);
  const [topics, setTopics] = useState<string[]>([]);
  const [topic, setTopic] = useState<string | null>(null);
  const [state, setState] = useState<"loading" | "ready" | "error">("loading");

  useEffect(() => {
    let alive = true;
    setState("loading");
    api
      .monographs(lang)
      .then((r) => {
        if (!alive) return;
        setItems(r.items);
        setTopics(r.topics);
        setState("ready");
      })
      .catch(() => alive && setState("error"));
    return () => {
      alive = false;
    };
  }, [lang]);

  const shown = topic ? items.filter((i) => i.topic === topic) : items;
  const totalMinutes = items.reduce((a, i) => a + (i.read_minutes ?? 0), 0);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "جزوه‌ها" : "Monographs" },
        ]}
        eyebrow={fa ? "جزوه آموزشی" : "Study monographs"}
        title={fa ? "جزوه‌های دقیق قلب" : "Detailed Cardiac Monographs"}
        description={
          fa
            ? "یازده جزوه‌ی ساختارمند با اهداف یادگیری، بخش‌های تفصیلی، نکات کلیدی، پرسش‌های آزمون و منابع. مناسب مطالعه عمیق."
            : "Eleven structured monographs with learning objectives, detailed sections, key points, exam questions and references. Built for deep study."
        }
      />

      {state === "ready" && (
        <div className="mb-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <Kpi value={items.length} label={fa ? "جزوه" : "Monographs"} />
          <Kpi value={topics.length} label={fa ? "موضوع" : "Topics"} />
          <Kpi value={`${totalMinutes}′`} label={fa ? "زمان مطالعه" : "Reading time"} />
          <Kpi value={items.reduce((a, i) => a + i.sections, 0)} label={fa ? "بخش" : "Sections"} />
        </div>
      )}

      <div className="mb-4 flex flex-wrap gap-1.5">
        <button
          onClick={() => setTopic(null)}
          className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition ${
            topic === null ? "bg-mint-500/15 text-mint-300 ring-1 ring-mint-400/30" : "text-slate-400 hover:text-slate-200"
          }`}
        >
          {fa ? "همه موضوعات" : "All topics"}
        </button>
        {topics.map((t) => (
          <button
            key={t}
            onClick={() => setTopic(t)}
            className={`rounded-lg px-2.5 py-1.5 text-[11px] font-medium transition ${
              topic === t ? "bg-mint-500/15 text-mint-300 ring-1 ring-mint-400/30" : "text-slate-400 hover:text-slate-200"
            }`}
          >
            {fa ? (TOPIC_FA[t] ?? t) : (TOPIC_EN[t] ?? t)}
          </button>
        ))}
      </div>

      {state === "loading" && <LoadingSkeleton rows={3} />}
      {state === "error" && (
        <EmptyState
          title={fa ? "بارگذاری جزوه‌ها ناموفق بود." : "Could not load monographs."}
          description={fa ? "اتصال به API برقرار نشد." : "The API could not be reached."}
          action={
            <button onClick={() => setTopic((t) => t)} className="btn-ghost !py-1.5 !text-xs">
              {fa ? "تلاش دوباره" : "Try again"}
            </button>
          }
        />
      )}

      {state === "ready" && (
        <div className="grid gap-3 md:grid-cols-2">
          {shown.map((m) => (
            <Link
              key={m.slug}
              href={`/monographs/${m.slug}`}
              className="glass group flex flex-col p-5 transition hover:border-mint-400/30"
            >
              <div className="flex items-start justify-between gap-2">
                <span className="rounded-md bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-300">
                  {fa ? (TOPIC_FA[m.topic] ?? m.topic) : (TOPIC_EN[m.topic] ?? m.topic)}
                </span>
                <span className="text-[10px] text-slate-500">
                  {fa ? (LEVEL_FA[m.level ?? ""] ?? m.level) : m.level}
                </span>
              </div>
              <h3 className="mt-2 font-display text-[16px] font-semibold leading-snug text-white">{m.title}</h3>
              <p className="mt-1.5 line-clamp-3 text-[12px] leading-relaxed text-slate-400">{m.summary}</p>
              <div className="mt-auto flex items-center gap-3 pt-3 text-[10.5px] text-slate-500">
                <span className="inline-flex items-center gap-1">
                  <IconBook className="h-3 w-3" />
                  {m.sections} {fa ? "بخش" : "sections"}
                </span>
                <span>⏱ {m.read_minutes}′</span>
                <IconArrow className="ms-auto h-3.5 w-3.5 flip-rtl transition group-hover:text-mint-400" />
              </div>
            </Link>
          ))}
        </div>
      )}

      <div className="glass mt-4 flex items-start gap-3 p-4">
        <IconGrad className="mt-0.5 h-4 w-4 shrink-0 text-mint-400" />
        <p className="text-[11.5px] leading-relaxed text-slate-400">
          {fa
            ? "این جزوه‌ها برای مطالعه و مرور ساخته شده‌اند و جایگزین گایدلاین رسمی یا آموزش تحت نظارت نیستند. هر عدد و آستانه باید با نسخه روز گایدلاین شما تطبیق داده شود."
            : "These monographs are study aids. They do not replace the official guideline text or supervised training; verify every threshold against the current edition of your local guideline."}
        </p>
      </div>
      <Disclaimer />
    </div>
  );
}

function Kpi({ value, label }: { value: string | number; label: string }) {
  return (
    <div className="glass p-3.5">
      <p className="font-display text-xl font-semibold text-mint-300 tabular-nums">{value}</p>
      <p className="mt-0.5 text-[10.5px] uppercase tracking-wider text-slate-500">{label}</p>
    </div>
  );
}
