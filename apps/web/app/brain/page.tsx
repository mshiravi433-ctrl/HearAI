"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Disclaimer } from "@/components/ui";
import { IconAlert, IconArrow, IconSearch, IconShield } from "@/components/Icons";
import type { AiStatus, BrainAnswer, BrainCitation } from "@/lib/types";

const EXAMPLES: { en: string; fa: string }[] = [
  { en: "Mechanism and monitoring of amiodarone", fa: "مکانیسم و پایش آمیودارون" },
  { en: "First-line therapy for HFrEF", fa: "درمان خط اول HFrEF" },
  { en: "Warfarin interactions that raise INR", fa: "تداخل‌های وارفارین که INR را بالا می‌برند" },
  { en: "Digoxin toxicity features", fa: "تظاهرات مسمومیت با دیگوکسین" },
];

const KIND_STYLE: Record<string, string> = {
  disease: "border-sky-400/30 bg-sky-400/10 text-sky-300",
  drug: "border-mint-400/30 bg-mint-400/10 text-mint-300",
  interaction: "border-amberish-500/30 bg-amberish-500/10 text-amberish-400",
  procedure: "border-violet-400/30 bg-violet-400/10 text-violet-300",
  monograph: "border-teal-400/30 bg-teal-400/10 text-teal-300",
  calculator: "border-white/15 bg-white/5 text-slate-300",
};

export default function BrainPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState<BrainAnswer | null>(null);
  const [status, setStatus] = useState<AiStatus | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<number | null>(null);

  useEffect(() => {
    api.aiStatus().then(setStatus).catch(() => setStatus(null));
  }, []);

  const ask = useCallback(
    async (q: string) => {
      const trimmed = q.trim();
      if (trimmed.length < 3 || busy) return;
      setBusy(true);
      setError(null);
      setAnswer(null);
      const started = Date.now();
      try {
        const res = await api.ask(trimmed, lang);
        // Keep a short minimum so the loading state does not flicker.
        const wait = Math.max(0, 320 - (Date.now() - started));
        if (timer.current) window.clearTimeout(timer.current);
        timer.current = window.setTimeout(() => setAnswer(res), wait);
      } catch {
        setError(fa ? "پاسخ دریافت نشد. دوباره تلاش کنید." : "Could not get an answer. Try again.");
      } finally {
        setBusy(false);
      }
    },
    [busy, fa, lang],
  );

  const emergency = answer?.safety.emergency;

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "مغز پزشکی" : "Medical Brain" },
        ]}
        eyebrow={fa ? "مغز پزشکی" : "Medical brain"}
        title={fa ? "پرسش بالینی با استناد" : "Clinical question, with citations"}
        description={
          fa
            ? "پرسش خود را بپرسید. پاسخ فقط از پایگاه دانش مدون CardioAI ساخته می‌شود و هر جمله به منبع شماره‌دار ارجاع دارد. اگر منبعی نباشد، سیستم صریحاً می‌گوید نمی‌داند."
            : "Ask a question. Answers are assembled only from the curated CardioAI knowledge base, and every claim carries a numbered source. If nothing relevant is found, the system says so instead of guessing."
        }
      />

      {/* engine badge — never overstate what is running */}
      {status && (
        <div className="mb-4 flex flex-wrap items-center gap-2">
          <span
            className={`chip ${
              status.enabled
                ? "border-mint-400/30 text-mint-300"
                : "border-amberish-500/30 text-amberish-400"
            }`}
          >
            {status.enabled
              ? fa
                ? "موتور: مدل زبانی متصل"
                : "Engine: language model connected"
              : fa
                ? "موتور: بازیابی استنادی (بدون مدل زبانی)"
                : "Engine: evidence retrieval (no language model)"}
          </span>
          <span className="chip">
            {status.corpus.passages} {fa ? "گذر متن قابل بازیابی" : "retrievable passages"}
          </span>
        </div>
      )}

      {/* input */}
      <div className="glass p-4">
        <label className="mb-2 block text-[12px] font-medium text-slate-400">
          {fa ? "پرسش بالینی" : "Clinical question"}
        </label>
        <div className="flex flex-col gap-2 sm:flex-row">
          <input
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && ask(question)}
            placeholder={
              fa ? "مثلاً: مکانیسم و پایش آمیودارون" : "e.g. mechanism and monitoring of amiodarone"
            }
            className="input flex-1"
            maxLength={1000}
            aria-label={fa ? "پرسش بالینی" : "Clinical question"}
          />
          <button
            onClick={() => ask(question)}
            disabled={busy || question.trim().length < 3}
            className="btn shrink-0 disabled:opacity-40"
          >
            {busy ? (fa ? "در حال جست‌وجو…" : "Searching…") : fa ? "بپرس" : "Ask"}
          </button>
        </div>
        <div className="mt-2.5 flex flex-wrap gap-1.5">
          {EXAMPLES.map((e) => (
            <button
              key={e.en}
              onClick={() => {
                setQuestion(fa ? e.fa : e.en);
                ask(fa ? e.fa : e.en);
              }}
              className="chip hover:border-mint-400/40 hover:text-mint-300"
            >
              {fa ? e.fa : e.en}
            </button>
          ))}
        </div>
      </div>

      {error && <p className="mt-3 text-[12.5px] text-coral-400">{error}</p>}

      {busy && (
        <div className="mt-4 space-y-2">
          <div className="skeleton h-4 w-1/3" />
          <div className="skeleton h-20 w-full" />
          <div className="skeleton h-4 w-2/3" />
        </div>
      )}

      {answer && (
        <div className="mt-4 space-y-4">
          {/* EMERGENCY FIRST — before any content. */}
          {emergency && (
            <div className="glass border-coral-500/50 bg-coral-500/[0.12] p-4">
              <div className="flex items-start gap-3">
                <IconAlert className="mt-0.5 h-5 w-5 shrink-0 text-coral-400" />
                <div>
                  <p className="text-[13.5px] font-bold text-coral-300">
                    {fa ? "علائم هشدار — ارزیابی فوری" : "Red flag — emergency assessment"}
                  </p>
                  <p className="mt-1 text-[12.5px] leading-relaxed text-slate-200">
                    {fa ? answer.safety.advice_fa : answer.safety.advice_en}
                  </p>
                  {answer.safety.symptoms_recognised.length > 0 && (
                    <p className="mt-1.5 font-mono text-[10.5px] text-coral-400/70">
                      {answer.safety.symptoms_recognised.join(" · ")}
                    </p>
                  )}
                </div>
              </div>
            </div>
          )}

          {answer.sources_used === 0 ? (
            <div className="glass border-amberish-500/25 bg-amberish-500/[0.05] p-5 text-center">
              <p className="text-[13.5px] font-semibold text-amberish-400">
                {fa ? "منبعی یافت نشد" : "No source found"}
              </p>
              <p className="mx-auto mt-1.5 max-w-lg text-[12.5px] leading-relaxed text-slate-400">
                {fa
                  ? "پایگاه دانش CardioAI این موضوع را پوشش نمی‌دهد. هیچ پاسخی ساخته نشد — به‌جای حدس زدن، صریحاً اعلام می‌کنیم."
                  : "The CardioAI knowledge base does not cover this topic. No answer was generated — rather than guess, we say so explicitly."}
              </p>
            </div>
          ) : (
            <>
              {/* answer body */}
              <div className="glass p-5">
                <div className="mb-3 flex flex-wrap items-center gap-2">
                  <span className="chip border-mint-400/25 text-mint-300">
                    {answer.engine === "llm"
                      ? fa
                        ? "ترکیب با مدل زبانی"
                        : "Synthesised by LLM"
                      : fa
                        ? "بازیابی مستقیم منبع"
                        : "Direct source retrieval"}
                  </span>
                  <span className="chip">
                    {answer.sources_used} {fa ? "منبع" : "sources"}
                  </span>
                  <span className="chip">
                    {fa ? "اطمینان" : "Confidence"} {Math.round(answer.confidence * 100)}%
                  </span>
                  {answer.provider && (
                    <span className="chip font-mono text-[10px]">{answer.provider.model}</span>
                  )}
                </div>
                <Markdown text={answer.answer_markdown} />
                {answer.engine === "deterministic" && (
                  <p className="mt-3 border-t border-white/[0.06] pt-2.5 text-[11px] leading-relaxed text-slate-500">
                    {fa
                      ? "این متن مستقیماً از قطعات منبع ساخته شده است، نه تولید مدل. هیچ جمله‌ای خارج از منابع ساخته نشده."
                      : "This text is assembled from the source passages themselves, not generated by a model. Nothing outside the sources was written."}
                  </p>
                )}
              </div>

              {/* citations */}
              <div className="glass p-5">
                <h2 className="mb-3 font-display text-base font-semibold text-white">
                  {fa ? "منابع" : "Sources"}
                </h2>
                <ol className="space-y-2">
                  {answer.citations.map((c) => (
                    <Citation key={c.n} c={c} />
                  ))}
                </ol>
              </div>
            </>
          )}

          {/* safety + limits */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="glass p-4">
              <div className="flex items-center gap-2">
                <IconShield className="h-4 w-4 text-slate-400" />
                <h2 className="text-[13px] font-semibold text-white">
                  {fa ? "محدودیت‌ها" : "Limitations"}
                </h2>
              </div>
              <ul className="mt-2 space-y-1.5">
                {answer.limitations.map((l) => (
                  <li key={l} className="flex gap-2 text-[11.5px] leading-relaxed text-slate-400">
                    <span className="text-slate-600">•</span>
                    {l}
                  </li>
                ))}
                {(fa ? answer.safety.limitations_fa : answer.safety.limitations_en) && (
                  <li className="flex gap-2 text-[11.5px] leading-relaxed text-slate-400">
                    <span className="text-slate-600">•</span>
                    {fa ? answer.safety.limitations_fa : answer.safety.limitations_en}
                  </li>
                )}
              </ul>
            </div>
            <div className="glass p-4">
              <h2 className="text-[13px] font-semibold text-white">
                {fa ? "اطلاعات بالینی ناقص" : "Missing clinical information"}
              </h2>
              {answer.missing_information.length ? (
                <ul className="mt-2 space-y-1.5">
                  {answer.missing_information.map((m) => (
                    <li key={m} className="flex gap-2 text-[11.5px] leading-relaxed text-slate-400">
                      <span className="text-amberish-400/70">?</span>
                      {m}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="mt-2 text-[11.5px] text-slate-500">
                  {fa ? "موردی گزارش نشده است." : "None reported."}
                </p>
              )}
              <p className="mt-2.5 text-[11px] leading-relaxed text-slate-500">
                {fa
                  ? "اطمینان نشان‌داده‌شده، همپوشانی منابع را می‌سنجد، نه صحت بالینی را."
                  : "The confidence shown measures source coverage, not clinical correctness."}
              </p>
            </div>
          </div>
        </div>
      )}

      <Disclaimer />
    </div>
  );
}

/** Minimal markdown: bold, blockquote, headings, lists, [S#] chips. */
function Markdown({ text }: { text: string }) {
  const lines = text.split("\n");
  return (
    <div className="space-y-1.5">
      {lines.map((raw, i) => {
        const line = raw.trimEnd();
        if (!line.trim()) return <div key={i} className="h-1" />;
        if (line.startsWith("> ")) {
          return (
            <blockquote
              key={i}
              className="border-s-2 border-mint-400/40 bg-white/[0.02] px-3 py-1.5 text-[12.5px] leading-relaxed text-slate-300"
            >
              {inline(line.slice(2))}
            </blockquote>
          );
        }
        if (line.startsWith("#")) {
          return (
            <p key={i} className="pt-1 text-[13px] font-semibold text-white">
              {inline(line.replace(/^#+\s*/, ""))}
            </p>
          );
        }
        return (
          <p key={i} className="text-[12.5px] leading-relaxed text-slate-300">
            {inline(line)}
          </p>
        );
      })}
    </div>
  );
}

function inline(text: string) {
  const parts = text.split(/(\*\*[^*]+\*\*|\[S\d+\])/g);
  return parts.map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**")) {
      return (
        <strong key={i} className="font-semibold text-white">
          {p.slice(2, -2)}
        </strong>
      );
    }
    if (/^\[S\d+\]$/.test(p)) {
      return (
        <span
          key={i}
          className="mx-0.5 inline-flex h-4 items-center rounded bg-mint-400/15 px-1 font-mono text-[9.5px] font-semibold text-mint-300"
        >
          {p.slice(1, -1)}
        </span>
      );
    }
    return <span key={i}>{p}</span>;
  });
}

function Citation({ c }: { c: BrainCitation }) {
  const style = KIND_STYLE[c.kind] ?? KIND_STYLE.calculator;
  return (
    <li>
      <Link
        href={c.route}
        className="group flex items-start gap-2.5 rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5 transition hover:border-mint-400/30 hover:bg-white/[0.04]"
      >
        <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded bg-white/[0.06] font-mono text-[10px] font-semibold text-slate-300">
          S{c.n}
        </span>
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-center gap-1.5">
            <span className={`chip border ${style} text-[9.5px] uppercase tracking-wide`}>
              {c.kind}
            </span>
            <span className="text-[12.5px] font-medium text-slate-200">{c.title}</span>
          </span>
          <span className="mt-0.5 block font-mono text-[10px] text-slate-500">{c.doc_id}</span>
        </span>
        <IconArrow className="mt-1 h-3.5 w-3.5 shrink-0 text-slate-600 transition group-hover:text-mint-400" />
      </Link>
    </li>
  );
}
