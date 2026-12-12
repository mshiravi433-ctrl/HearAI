"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Spinner, ErrorBox, Disclaimer } from "@/components/ui";
import { GlassCard } from "@/components/design";
import { api } from "@/lib/api";

/* ---------------------------------------------------------------- types */

type DrugSide = { slug: string; name: string; class: string; high_alert: boolean };

type ContraDiff = {
  only_a: string[];
  only_b: string[];
  shared: string[];
  has_differences: boolean;
  note_en: string;
  note_fa: string;
};

type InteractionItem = {
  partner: string;
  severity: string;
  management_en: string;
  management_fa: string;
};

type InteractionDiff = {
  only_a: InteractionItem[];
  only_b: InteractionItem[];
  shared: string[];
  counts: { a: number; b: number; shared: number };
  note_en: string;
  note_fa: string;
};

type SetDiff = {
  field: string;
  label: string;
  only_a: string[];
  only_b: string[];
  shared_count: number;
  recorded_a: boolean;
  recorded_b: boolean;
};

type ScalarEntry = {
  field: string;
  label: string;
  a: string | null;
  b: string | null;
  same: boolean;
  recorded_a: boolean;
  recorded_b: boolean;
};

type Comparison = {
  same_drug: boolean;
  message_en?: string;
  message_fa?: string;
  a: DrugSide;
  b: DrugSide;
  same_class: boolean;
  contraindication_differences: ContraDiff;
  interaction_differences: InteractionDiff;
  set_differences: SetDiff[];
  scalar_comparison: ScalarEntry[];
  clinically_important: SetDiff[];
  not_recorded: { fields: unknown[]; count: number; note_en: string; note_fa: string };
  intended_use: { en: string; fa: string };
};

const SEVERITY_STYLE: Record<string, string> = {
  contraindicated: "border-rose-400/40 bg-rose-500/10 text-rose-300",
  major: "border-orange-400/35 bg-orange-400/[0.08] text-orange-300",
  moderate: "border-amber-400/30 bg-amber-400/[0.07] text-amber-300",
  minor: "border-slate-400/25 bg-slate-400/[0.05] text-slate-400",
};

/* ---------------------------------------------------------- components */

function DrugPicker({
  label,
  value,
  slug,
  onChange,
  options,
  fa,
}: {
  label: string;
  value: string;
  slug: string;
  onChange: (slug: string) => void;
  options: { slug: string; name: string }[];
  fa: boolean;
}) {
  const [query, setQuery] = useState(value);

  useEffect(() => {
    setQuery(value);
  }, [value]);

  const matches = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle || needle === value.toLowerCase()) return options.slice(0, 0);
    return options
      .filter((option) => option.name.toLowerCase().includes(needle) || option.slug.includes(needle))
      .slice(0, 7);
  }, [query, options, value]);

  return (
    <div className="relative">
      <span className="mb-1 block text-[9.5px] uppercase tracking-wider text-slate-600">{label}</span>
      <input
        value={query}
        onChange={(e) => {
          setQuery(e.target.value);
          const exact = options.find(
            (option) => option.name.toLowerCase() === e.target.value.toLowerCase(),
          );
          if (exact) onChange(exact.slug);
        }}
        className="w-full rounded-lg border bg-black/25 px-2.5 py-1.5 text-[12px] text-slate-200 outline-none focus:border-brand-cyan/50"
        style={{ borderColor: "var(--glass-border)" }}
        placeholder={fa ? "نام دارو…" : "drug name…"}
      />
      {slug && (
        <span className="mt-0.5 block font-mono text-[9px] text-slate-600">{slug}</span>
      )}
      {matches.length > 0 && (
        <ul
          className="absolute z-20 mt-1 w-full overflow-hidden rounded-lg border bg-ink-950/95 backdrop-blur"
          style={{ borderColor: "var(--glass-border)" }}
        >
          {matches.map((option) => (
            <li key={option.slug}>
              <button
                onClick={() => {
                  onChange(option.slug);
                  setQuery(option.name);
                }}
                className="block w-full px-2.5 py-1.5 text-start text-[11px] text-slate-300 transition hover:bg-brand-cyan/10 hover:text-white"
              >
                {option.name}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function InteractionList({ items, fa }: { items: InteractionItem[]; fa: boolean }) {
  if (items.length === 0) {
    return (
      <p className="text-[10.5px] text-slate-600">
        {fa ? "هیچ تداخل منحصربه‌فردی ثبت نشده." : "No unique interactions recorded."}
      </p>
    );
  }
  return (
    <ul className="space-y-1">
      {items.map((item) => (
        <li
          key={item.partner}
          className={`rounded-lg border px-2 py-1.5 ${SEVERITY_STYLE[item.severity] ?? SEVERITY_STYLE.minor}`}
        >
          <div className="flex items-center gap-1.5">
            <span className="font-mono text-[9px] uppercase tracking-wider">{item.severity}</span>
            <span className="text-[11px] text-slate-200">{item.partner}</span>
          </div>
          <p className="mt-0.5 text-[10px] leading-relaxed text-slate-400">
            {fa ? item.management_fa : item.management_en}
          </p>
        </li>
      ))}
    </ul>
  );
}

/* ----------------------------------------------------------------- page */

export default function CompareDrugsPage() {
  const { lang } = useLang();
  const fa = lang === "fa";

  const [options, setOptions] = useState<{ slug: string; name: string }[]>([]);
  const [a, setA] = useState("metoprolol");
  const [b, setB] = useState("bisoprolol");
  const [nameA, setNameA] = useState("metoprolol");
  const [nameB, setNameB] = useState("bisoprolol");
  const [data, setData] = useState<Comparison | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .drugs()
      .then((result) =>
        setOptions(
          result.items.map((drug) => ({
            slug: drug.slug,
            name: drug.name || drug.slug,
          })),
        ),
      )
      .catch(() => setOptions([]));
  }, []);

  const load = useCallback(() => {
    if (!a || !b) return;
    setBusy(true);
    setError(null);
    api
      .compareDrugs(a, b)
      .then((result) => setData(result as unknown as Comparison))
      .catch(() =>
        setError(fa ? "مقایسه انجام نشد. نام دارو را بررسی کنید." : "Comparison failed. Check the drug names."),
      )
      .finally(() => setBusy(false));
  }, [a, b, fa]);

  useEffect(() => {
    load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [a, b]);

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6 sm:px-6">
      <PageHeader
        eyebrow={fa ? "مقایسه دارویی" : "Drug comparison"}
        title={fa ? "دو دارو، تفاوت‌های واقعی" : "Two drugs, the differences that matter"}
        description={
          fa
            ? "منع مصرف‌ها اول، سپس تداخل‌ها با شدت حفظ‌شده، سپس بقیه. فیلد خالی یعنی «ثبت‌نشده»، نه «یکسان»."
            : "Contraindications first, then interactions with severity preserved, then the rest. A blank field means not recorded — not identical."
        }
        breadcrumb={[
          { label: fa ? "میزکار" : "Workspace", href: "/" },
          { label: fa ? "داروها" : "Drugs", href: "/drugs" },
          { label: fa ? "مقایسه" : "Compare" },
        ]}
      />

      <GlassCard className="mb-4 !p-4">
        <div className="grid gap-3 sm:grid-cols-[1fr_auto_1fr] sm:items-end">
          <DrugPicker label={fa ? "داروی الف" : "Drug A"} value={nameA} slug={a} onChange={(slug) => { setA(slug); setNameA(options.find((o) => o.slug === slug)?.name ?? slug); }} options={options} fa={fa} />
          <button
            onClick={() => {
              setA(b);
              setB(a);
              setNameA(nameB);
              setNameB(nameA);
            }}
            className="mb-1 rounded-lg border border-white/12 px-2.5 py-1.5 text-[11px] text-slate-400 transition hover:border-brand-cyan/40 hover:text-white"
            title={fa ? "جابه‌جایی" : "Swap"}
          >
            ⇄
          </button>
          <DrugPicker label={fa ? "داروی ب" : "Drug B"} value={nameB} slug={b} onChange={(slug) => { setB(slug); setNameB(options.find((o) => o.slug === slug)?.name ?? slug); }} options={options} fa={fa} />
        </div>
      </GlassCard>

      {error && <ErrorBox message={error} onRetry={load} />}
      {busy && !data && (
        <div className="grid h-32 place-items-center">
          <Spinner label={fa ? "در حال مقایسه…" : "Comparing…"} />
        </div>
      )}

      {data && data.same_drug && (
        <p className="rounded-xl border border-amber-400/25 bg-amber-400/[0.05] px-3.5 py-2.5 text-[11.5px] text-amber-200/85">
          {fa ? data.message_fa : data.message_en}
        </p>
      )}

      {data && !data.same_drug && (
        <>
          {/* header */}
          <div className="mb-3 grid gap-2 sm:grid-cols-2">
            {[data.a, data.b].map((side) => (
              <div
                key={side.slug}
                className="rounded-xl border px-3 py-2"
                style={{ borderColor: "var(--glass-border)" }}
              >
                <div className="flex items-center gap-2">
                  <span className="text-[13px] font-semibold text-white">{side.name}</span>
                  {side.high_alert && (
                    <span className="rounded border border-rose-400/40 px-1 py-px font-mono text-[8.5px] uppercase tracking-wider text-rose-300">
                      {fa ? "هشدار بالا" : "high alert"}
                    </span>
                  )}
                </div>
                <div className="mt-0.5 text-[10.5px] text-slate-500">{side.class}</div>
              </div>
            ))}
          </div>

          {data.same_class && (
            <p className="mb-3 font-mono text-[10px] text-slate-600">
              {fa ? "هر دو در یک کلاس دارویی هستند" : "both in the same drug class"}
            </p>
          )}

          {/* 1 — contraindications */}
          <GlassCard
            className={`mb-3 !p-3.5 ${data.contraindication_differences.has_differences ? "!border-rose-400/25" : ""}`}
          >
            <h2 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-rose-300">
              {fa ? "۱. تفاوت منع مصرف" : "1. Contraindication differences"}
            </h2>
            <p className="mb-2.5 text-[10.5px] leading-relaxed text-slate-400">
              {fa ? data.contraindication_differences.note_fa : data.contraindication_differences.note_en}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <div className="mb-1 font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                  {fa ? `فقط ${data.a.name}` : `only ${data.a.name}`}
                </div>
                {data.contraindication_differences.only_a.length === 0 ? (
                  <p className="text-[10.5px] text-slate-600">—</p>
                ) : (
                  <ul className="space-y-1">
                    {data.contraindication_differences.only_a.map((item) => (
                      <li key={item} className="rounded border border-rose-400/25 bg-rose-500/[0.06] px-2 py-1 text-[10.5px] text-rose-200/85">
                        {item}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <div className="mb-1 font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                  {fa ? `فقط ${data.b.name}` : `only ${data.b.name}`}
                </div>
                {data.contraindication_differences.only_b.length === 0 ? (
                  <p className="text-[10.5px] text-slate-600">—</p>
                ) : (
                  <ul className="space-y-1">
                    {data.contraindication_differences.only_b.map((item) => (
                      <li key={item} className="rounded border border-rose-400/25 bg-rose-500/[0.06] px-2 py-1 text-[10.5px] text-rose-200/85">
                        {item}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
            {data.contraindication_differences.shared.length > 0 && (
              <p className="mt-2 text-[10px] leading-relaxed text-slate-500">
                {fa ? "منع مصرف مشترک: " : "Shared: "}
                {data.contraindication_differences.shared.join(" · ")}
              </p>
            )}
          </GlassCard>

          {/* 2 — interactions */}
          <GlassCard className="mb-3 !p-3.5">
            <div className="mb-1.5 flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-[10.5px] font-semibold uppercase tracking-[0.12em] text-amber-300">
                {fa ? "۲. تفاوت تداخل‌ها" : "2. Interaction differences"}
              </h2>
              <span className="font-mono text-[9.5px] text-slate-600">
                {data.a.name} {data.interaction_differences.counts.a} · {data.b.name}{" "}
                {data.interaction_differences.counts.b} · {fa ? "مشترک" : "shared"}{" "}
                {data.interaction_differences.counts.shared}
              </span>
            </div>
            <p className="mb-2.5 text-[10.5px] leading-relaxed text-slate-400">
              {fa ? data.interaction_differences.note_fa : data.interaction_differences.note_en}
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <div className="mb-1 font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                  {fa ? `فقط ${data.a.name}` : `only ${data.a.name}`}
                </div>
                <InteractionList items={data.interaction_differences.only_a} fa={fa} />
              </div>
              <div>
                <div className="mb-1 font-mono text-[9.5px] uppercase tracking-wider text-slate-500">
                  {fa ? `فقط ${data.b.name}` : `only ${data.b.name}`}
                </div>
                <InteractionList items={data.interaction_differences.only_b} fa={fa} />
              </div>
            </div>
          </GlassCard>

          {/* 3 — other set differences */}
          <div className="mb-3 space-y-2">
            {data.set_differences
              .filter((d) => d.field !== "contraindications")
              .map((diff) => (
                <GlassCard key={diff.field} className="!p-3">
                  <h3 className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                    {diff.label}
                  </h3>
                  {!diff.recorded_a && !diff.recorded_b ? (
                    <p className="text-[10.5px] text-amber-300/70">
                      {fa ? "برای هیچ‌کدام ثبت نشده" : "not recorded for either drug"}
                    </p>
                  ) : (
                    <div className="grid gap-2 sm:grid-cols-2">
                      <ul className="space-y-0.5">
                        {diff.only_a.map((item) => (
                          <li key={item} className="text-[10.5px] text-sky-300/85">+ {item}</li>
                        ))}
                      </ul>
                      <ul className="space-y-0.5">
                        {diff.only_b.map((item) => (
                          <li key={item} className="text-[10.5px] text-violet-300/85">+ {item}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {diff.shared_count > 0 && (
                    <p className="mt-1 font-mono text-[9.5px] text-slate-600">
                      {diff.shared_count} {fa ? "مشترک" : "shared"}
                    </p>
                  )}
                </GlassCard>
              ))}
          </div>

          {/* 4 — scalars */}
          <GlassCard className="mb-3 !p-3">
            <h2 className="mb-2 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-slate-400">
              {fa ? "۴. مقایسه فیلدهای دیگر" : "4. Other fields"}
            </h2>
            <div className="space-y-1">
              {data.scalar_comparison.map((entry) => (
                <div
                  key={entry.field}
                  className="grid gap-1 rounded border px-2 py-1.5 sm:grid-cols-[130px_1fr_1fr]"
                  style={{ borderColor: "var(--glass-border)" }}
                >
                  <span className="text-[10px] uppercase tracking-wider text-slate-600">
                    {entry.label}
                  </span>
                  <span className={`text-[10.5px] ${entry.recorded_a ? "text-slate-300" : "text-amber-300/60"}`}>
                    {entry.recorded_a ? entry.a : fa ? "ثبت‌نشده" : "not recorded"}
                  </span>
                  <span className={`text-[10.5px] ${entry.recorded_b ? "text-slate-300" : "text-amber-300/60"}`}>
                    {entry.recorded_b ? entry.b : fa ? "ثبت‌نشده" : "not recorded"}
                  </span>
                </div>
              ))}
            </div>
          </GlassCard>

          {/* 5 — what is not recorded */}
          <div className="rounded-xl border border-amber-400/20 bg-amber-400/[0.04] px-3.5 py-2.5">
            <h2 className="mb-1 text-[10.5px] font-semibold uppercase tracking-[0.12em] text-amber-300">
              {fa ? "۵. آنچه ثبت نشده" : "5. What is not recorded"}
            </h2>
            <p className="text-[10.5px] leading-relaxed text-slate-400">
              {fa ? data.not_recorded.note_fa : data.not_recorded.note_en}
            </p>
          </div>

          <p className="mt-3 text-[10.5px] leading-relaxed text-slate-600">
            {fa ? data.intended_use.fa : data.intended_use.en}
          </p>
        </>
      )}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}
