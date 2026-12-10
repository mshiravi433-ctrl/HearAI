"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

type Bi = { en: string; fa: string };

type PicoComponent = { present: boolean; markers: string[]; note_en: string; note_fa: string };

type PicoResult = {
  question: string;
  components: Record<string, PicoComponent>;
  missing: string[];
  complete: boolean;
  assessment: Bi;
  method: Bi;
  synthesis_performed: boolean;
  synthesis_statement: Bi;
};

type Design = {
  id: string;
  name: Bi;
  answers: Bi;
  statistics: { name: string; name_fa: string }[];
  when: Bi;
  fit: number;
};

type DesignsResult = { designs: Design[]; note_en: string; note_fa: string };

type Capabilities = {
  assists_with: Bi[];
  does_not: Bi[];
  reason: Bi;
};

const COMPONENT_ORDER = ["population", "intervention", "comparison", "outcome"] as const;
const COMPONENT_LABEL: Record<string, Bi> = {
  population: { en: "P", fa: "جمعیت" },
  intervention: { en: "I", fa: "مداخله" },
  comparison: { en: "C", fa: "مقایسه" },
  outcome: { en: "O", fa: "پیامد" },
};

const SAMPLE =
  "In adults with HFrEF, does sacubitril/valsartan versus enalapril reduce cardiovascular mortality?";

export default function ResearchPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [question, setQuestion] = useState(SAMPLE);
  const [pico, setPico] = useState<PicoResult | null>(null);
  const [designs, setDesigns] = useState<DesignsResult | null>(null);
  const [caps, setCaps] = useState<Capabilities | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .researchCapabilities()
      .then((data) => setCaps(data as unknown as Capabilities))
      .catch((err: Error) => setError(err.message));
    api
      .researchDesigns(SAMPLE)
      .then((data) => setDesigns(data as unknown as DesignsResult))
      .catch(() => undefined);
  }, []);

  async function structure() {
    setBusy(true);
    setError(null);
    try {
      const [structured, proposed] = await Promise.all([
        api.researchPico(question),
        api.researchDesigns(question),
      ]);
      setPico(structured as unknown as PicoResult);
      setDesigns(proposed as unknown as DesignsResult);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl">
      <PageHeader
        title={fa ? "مرکز پژوهش" : "Research centre"}
        description={
          fa
            ? "ساختاردهی پرسش بالینی، انتخاب طرح مطالعه و فهرست آماره‌هایی که آن طرح گزارش می‌کند."
            : "Structure a clinical question, choose a study design, and list the statistics that design reports."
        }
      />

      {/* the refusal, stated before any tool */}
      <div className="mb-4 rounded-xl border border-amber-400/30 bg-amber-500/[0.06] px-3.5 py-3">
        <h2 className="mb-1 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-amber-300">
          {fa ? "هیچ سنتزی انجام نمی‌شود" : "No synthesis is performed here"}
        </h2>
        <p className="text-[11.5px] leading-relaxed text-amber-100/85">
          {fa
            ? "این مرکز پرسش را ساختار می‌دهد و طرح را نام می‌برد. اثر تجمیع‌شده، I²، فاصله اطمینان یا داوری خطر سوگیری تولید نمی‌کند، زیرا داده سطح کارآزمایی ندارد."
            : "This centre structures the question and names the design. It does not produce a pooled effect, an I², a confidence interval or a risk-of-bias judgement, because it holds no trial-level data."}
        </p>
      </div>

      {error && <ErrorBox message={error} onRetry={() => window.location.reload()} />}

      {/* the two halves of the requirement */}
      {caps && (
        <div className="mb-4 grid gap-2 sm:grid-cols-2">
          <GlassCard className="!p-3.5">
            <h3 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-emerald-300">
              {fa ? "کمک می‌کند با" : "Assists with"}
            </h3>
            <ul className="space-y-1">
              {caps.assists_with.map((item, index) => (
                <li key={index} className="flex gap-1.5 text-[11px] leading-relaxed text-slate-400">
                  <span className="text-emerald-400/60">+</span>
                  {fa ? item.fa : item.en}
                </li>
              ))}
            </ul>
          </GlassCard>
          <GlassCard className="!p-3.5">
            <h3 className="mb-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-rose-300">
              {fa ? "انجام نمی‌دهد" : "Does not"}
            </h3>
            <ul className="space-y-1">
              {caps.does_not.map((item, index) => (
                <li key={index} className="flex gap-1.5 text-[11px] leading-relaxed text-slate-400">
                  <span className="text-rose-400/60">−</span>
                  {fa ? item.fa : item.en}
                </li>
              ))}
            </ul>
          </GlassCard>
          <p className="text-[10.5px] leading-relaxed text-slate-600 sm:col-span-2">
            {fa ? caps.reason.fa : caps.reason.en}
          </p>
        </div>
      )}

      {/* input */}
      <GlassCard className="mb-4 !p-3.5">
        <label className="mb-1.5 block text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
          {fa ? "پرسش بالینی" : "Clinical question"}
        </label>
        <textarea
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          rows={2}
          className="w-full resize-none rounded-lg border bg-black/20 px-2.5 py-2 text-[12px] leading-relaxed text-slate-200 outline-none focus:border-brand-cyan/40"
          style={{ borderColor: "var(--glass-border)" }}
        />
        <div className="mt-2 flex items-center gap-2">
          <button
            onClick={structure}
            disabled={busy || !question.trim()}
            className="rounded-lg border border-brand-cyan/30 bg-brand-cyan/10 px-3 py-1.5 text-[11px] font-medium text-brand-cyan transition hover:bg-brand-cyan/15 disabled:opacity-40"
          >
            {busy ? (fa ? "در حال ساختاردهی…" : "Structuring…") : fa ? "ساختاردهی PICO" : "Structure as PICO"}
          </button>
          <span className="text-[10px] text-slate-600">
            {fa
              ? "از نشانه‌های کلیدواژه‌ای استفاده می‌شود، نه تجزیه معنایی"
              : "Keyword markers, not semantic parsing"}
          </span>
        </div>
      </GlassCard>

      {/* PICO */}
      {pico && (
        <div className="mb-4">
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {fa ? "اجزای PICO" : "PICO components"}
          </h2>
          <div className="mb-2 grid gap-2 sm:grid-cols-4">
            {COMPONENT_ORDER.map((name) => {
              const component = pico.components[name];
              if (!component) return null;
              return (
                <div
                  key={name}
                  className={`rounded-xl border px-2.5 py-2 ${
                    component.present
                      ? "border-emerald-400/25 bg-emerald-400/[0.04]"
                      : "border-rose-400/25 bg-rose-500/[0.04]"
                  }`}
                >
                  <div className="mb-1 flex items-center justify-between">
                    <span className="text-[9px] uppercase tracking-wider text-slate-600">
                      {fa ? COMPONENT_LABEL[name].fa : COMPONENT_LABEL[name].en}
                    </span>
                    <span
                      className={`font-mono text-[9px] ${
                        component.present ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {component.present ? (fa ? "موجود" : "present") : fa ? "غایب" : "absent"}
                    </span>
                  </div>
                  <p className="text-[10.5px] leading-relaxed text-slate-500">
                    {fa ? component.note_fa : component.note_en}
                  </p>
                </div>
              );
            })}
          </div>
          <GlassCard className="!p-3">
            <p className="text-[11.5px] leading-relaxed text-slate-300">
              {fa ? pico.assessment.fa : pico.assessment.en}
            </p>
            <p className="mt-1.5 text-[10px] leading-relaxed text-slate-600">
              {fa ? pico.method.fa : pico.method.en}
            </p>
          </GlassCard>
        </div>
      )}

      {/* designs */}
      {designs && (
        <div className="mb-4">
          <h2 className="mb-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
            {fa ? "طرح‌هایی که می‌توانند پاسخ دهند" : "Designs that could answer this"}
          </h2>
          <div className="space-y-2">
            {designs.designs.map((design) => (
              <div
                key={design.id}
                className="rounded-xl border px-3 py-2.5"
                style={{ borderColor: "var(--glass-border)" }}
              >
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="text-[12px] font-medium text-slate-200">
                    {fa ? design.name.fa : design.name.en}
                  </h3>
                  <span className="font-mono text-[9px] uppercase tracking-wider text-slate-600">
                    {design.id}
                  </span>
                </div>
                <p className="mt-0.5 text-[10.5px] leading-relaxed text-slate-500">
                  {fa ? design.answers.fa : design.answers.en}
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1">
                  {design.statistics.map((statistic, index) => (
                    <span
                      key={index}
                      className="rounded border border-white/10 bg-white/[0.03] px-1.5 py-0.5 font-mono text-[9px] text-slate-500"
                    >
                      {fa ? statistic.name_fa : statistic.name}
                    </span>
                  ))}
                </div>
                <p className="mt-1.5 text-[10px] leading-relaxed text-slate-600">
                  {fa ? design.when.fa : design.when.en}
                </p>
              </div>
            ))}
          </div>
          <p className="mt-1.5 text-[10px] leading-relaxed text-slate-600">
            {fa ? designs.note_fa : designs.note_en}
          </p>
        </div>
      )}

      {!pico && !designs && !caps && !error && (
        <div className="grid h-40 place-items-center">
          <Spinner label={fa ? "در حال بارگذاری…" : "Loading…"} />
        </div>
      )}

      <div className="flex flex-wrap gap-3 text-[11.5px]">
        <Link href="/cases" className="text-brand-cyan transition hover:underline">
          {fa ? "کتابخانه موارد" : "Case library"} →
        </Link>
        <Link href="/governance" className="text-brand-cyan transition hover:underline">
          {fa ? "حاکمیت" : "Governance"} →
        </Link>
      </div>
    </div>
  );
}
