"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { LoadingSkeleton } from "@/components/design";
import { dermIntel, type BiopsyProcedure, type CompatibilityResult, type Formula, type FormulaSummary, type LabTest } from "@/lib/derm-intel-api";
import { GapBadge } from "@/components/DermIntel";

/**
 * Biopsy & histopathology, plus compounding.
 *
 * Both halves share a shape: a procedure (take tissue / make a mixture) and a
 * gate that refuses to output a definitive product. The report is always a draft
 * awaiting a pathologist; the formula is only dispensable when its stability and
 * compatibility are established.
 */

const STATUS_TONE: Record<string, string> = {
  established: "border-emerald-500/30 bg-emerald-500/10 text-emerald-300",
  experimental: "border-violet-500/30 bg-violet-500/10 text-violet-300",
  refused: "border-rose-500/30 bg-rose-500/10 text-rose-300",
};
const STATUS_LABEL: Record<string, { en: string; fa: string }> = {
  established: { en: "established", fa: "تثبیت‌شده" },
  experimental: { en: "experimental", fa: "آزمایشی" },
  refused: { en: "withheld", fa: "امتناع" },
};

export default function BiopsyCompoundingPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [tab, setTab] = useState<"biopsy" | "compounding">("biopsy");

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "پاتولوژی و ترکیب‌سازی" : "Pathology & compounding"}
        title={fa ? "بیوپسی و فرمولاسیون" : "Biopsy & formulation"}
        description={
          fa
            ? "تکنیک نمونه‌گیری، آماده‌سازی بافت و گزارش ساختاریافته؛ و در کنارش فرمول‌های ترکیبی با دروازهٔ تجویز."
            : "Sampling technique, tissue handling and structured reporting; alongside compounded formulas behind a dispensing gate."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "پاتولوژی" : "Pathology" }]}
      />

      <div className="mb-4 flex gap-1">
        {(
          [
            ["biopsy", fa ? "بیوپسی و هیستوپاتولوژی" : "Biopsy & histopathology"],
            ["compounding", fa ? "ترکیب‌سازی" : "Compounding"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded-md border px-3 py-1.5 text-[11.5px] transition ${
              tab === id ? "border-white/25 bg-white/10 text-white" : "border-white/10 text-slate-400 hover:border-white/20"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "biopsy" ? <BiopsyPanel /> : <CompoundingPanel />}

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

function BiopsyPanel() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [procedures, setProcedures] = useState<BiopsyProcedure[] | null>(null);
  const [stains, setStains] = useState<{ slug: string; name_en: string; name_fa: string; purpose_en: string; purpose_fa: string }[]>([]);
  const [rule, setRule] = useState("");
  const [slug, setSlug] = useState<string | null>(null);
  const [draft, setDraft] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    dermIntel
      .biopsy()
      .then((r) => {
        setProcedures(r.procedures);
        setStains(r.stains);
        setRule(r.rule_en);
        if (r.procedures.length) setSlug(r.procedures[0].slug);
      })
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    if (!slug) return;
    setDraft(null);
    dermIntel.draftReport({ procedure: slug }).then(setDraft).catch(() => setDraft(null));
  }, [slug]);

  if (error) return <ErrorBox message="Biopsy catalogue failed to load." />;
  if (!procedures) return <LoadingSkeleton rows={4} />;

  const p = procedures.find((x) => x.slug === slug);

  return (
    <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
      <div className="space-y-1">
        {procedures.map((x) => (
          <button
            key={x.slug}
            type="button"
            onClick={() => setSlug(x.slug)}
            className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
              slug === x.slug ? "border-white/25 bg-white/[0.07]" : "border-white/5 bg-white/[0.015] hover:border-white/15"
            }`}
          >
            <div className="text-[11.5px] font-medium text-slate-100">{fa ? x.name_fa : x.name_en}</div>
            <div className="text-[9px] text-slate-600">{x.diameter}</div>
          </button>
        ))}
        <div className="mt-3 rounded-md border border-white/5 bg-white/[0.015] p-2">
          <div className="mb-1 text-[9px] uppercase tracking-wider text-slate-600">{fa ? "رنگ‌آمیزی‌ها" : "Stains"}</div>
          {stains.map((s) => (
            <div key={s.slug} className="mb-1">
              <span className="text-[10px] text-slate-300">{fa ? s.name_fa : s.name_en}</span>
              <span className="block text-[9px] text-slate-600">{fa ? s.purpose_fa : s.purpose_en}</span>
            </div>
          ))}
        </div>
      </div>

      <div className="min-w-0 space-y-2.5">
        {rule && (
          <div className="rounded-lg border border-rose-500/25 bg-rose-500/[0.05] p-3">
            <p className="text-[10.5px] leading-relaxed text-rose-200/80">{rule}</p>
          </div>
        )}

        {p && (
          <div className="glass p-4">
            <h2 className="font-display text-[15px] font-semibold text-white">{fa ? p.name_fa : p.name_en}</h2>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {[
                [fa ? "اندیکاسیون" : "Indication", fa ? p.indication_fa : p.indication_en],
                [fa ? "محل نمونه" : "Site", fa ? p.location_fa : p.location_en],
                [fa ? "روش" : "Sampling", fa ? p.sampling_fa : p.sampling_en],
                [fa ? "نگهداری" : "Handling", fa ? p.handling_fa : p.handling_en],
                [fa ? "بی‌حسی" : "Anaesthesia", fa ? p.anaesthesia_fa : p.anaesthesia_en],
                [fa ? "بستن" : "Closure", fa ? p.closure_fa : p.closure_en],
                [fa ? "محدودیت" : "Limitations", fa ? p.limitations_fa : p.limitations_en],
              ].map(([label, value]) => (
                <div key={String(label)}>
                  <div className="text-[9px] uppercase tracking-wider text-slate-600">{label}</div>
                  <p className="text-[10.5px] leading-relaxed text-slate-400">{String(value)}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {draft && (
          <div className="glass p-4">
            <div className="mb-2 flex items-center gap-2">
              <span className="rounded border border-amber-500/40 bg-amber-500/10 px-1.5 py-0.5 text-[9.5px] text-amber-300">
                {fa ? "پیش‌نویس" : "draft"}
              </span>
              <span className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-400">
                {fa ? "نیازمند بازبینی" : "review required"}
              </span>
              <span className="rounded border border-white/10 px-1.5 py-0.5 text-[9.5px] text-slate-500">
                {fa ? "امضاشده: خیر" : "signed: none"}
              </span>
            </div>
            <p className="text-[10.5px] leading-relaxed text-slate-400">{String(fa ? draft.disclaimer_fa : draft.disclaimer_en)}</p>
            {Array.isArray(draft.missing_for_review) && (draft.missing_for_review as { en: string; fa: string }[]).length > 0 && (
              <div className="mt-2 rounded-md border border-amber-500/20 bg-amber-500/[0.04] p-2">
                <div className="mb-1 text-[9.5px] uppercase tracking-wider text-amber-300/80">
                  {fa ? "پیش از بازبینی لازم است" : "Required before review"}
                </div>
                {(draft.missing_for_review as { en: string; fa: string }[]).map((m, i) => (
                  <p key={i} className="text-[10px] text-amber-200/70">
                    • {fa ? m.fa : m.en}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

function CompoundingPanel() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [list, setList] = useState<FormulaSummary[] | null>(null);
  const [gate, setGate] = useState("");
  const [slug, setSlug] = useState<string | null>(null);
  const [formula, setFormula] = useState<Formula | null>(null);
  const [check, setCheck] = useState("");
  const [result, setResult] = useState<CompatibilityResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(false);

  useEffect(() => {
    dermIntel
      .compounding()
      .then((r) => {
        setList(r.items);
        setGate(r.gate_en);
        if (r.items.length) setSlug(r.items[0].slug);
      })
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    if (!slug) return;
    setFormula(null);
    dermIntel.formula(slug).then(setFormula).catch(() => setFormula(null));
  }, [slug]);

  async function runCheck() {
    const ingredients = check
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    if (!ingredients.length) return;
    setBusy(true);
    try {
      setResult(await dermIntel.compatibility(ingredients));
    } catch {
      setResult(null);
    } finally {
      setBusy(false);
    }
  }

  if (error) return <ErrorBox message="Compounding catalogue failed to load." />;
  if (!list) return <LoadingSkeleton rows={4} />;

  return (
    <div className="space-y-4">
      {gate && (
        <div className="rounded-lg border border-white/10 bg-white/[0.02] p-3">
          <p className="text-[10.5px] leading-relaxed text-slate-400">{gate}</p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[220px_1fr]">
        <div className="space-y-1">
          {list.map((f) => (
            <button
              key={f.slug}
              type="button"
              onClick={() => setSlug(f.slug)}
              className={`w-full rounded-md border px-2.5 py-2 text-left transition ${
                slug === f.slug ? "border-white/25 bg-white/[0.07]" : "border-white/5 bg-white/[0.015] hover:border-white/15"
              }`}
            >
              <div className="truncate text-[11.5px] font-medium text-slate-100">{fa ? f.name_fa : f.name_en}</div>
              <div className="mt-0.5 flex items-center gap-1">
                <span className={`rounded border px-1 py-0.5 text-[8.5px] ${STATUS_TONE[f.status]}`}>
                  {fa ? STATUS_LABEL[f.status]?.fa : STATUS_LABEL[f.status]?.en}
                </span>
                {!f.dispensable && <span className="text-[8.5px] text-rose-400">∅</span>}
              </div>
            </button>
          ))}
        </div>

        {formula && (
          <div className="min-w-0 space-y-2.5">
            <div className="glass p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h2 className="font-display text-[15px] font-semibold text-white">{fa ? formula.name_fa : formula.name_en}</h2>
                <span className={`rounded border px-2 py-0.5 text-[9.5px] ${STATUS_TONE[formula.status]}`}>
                  {fa ? STATUS_LABEL[formula.status]?.fa : STATUS_LABEL[formula.status]?.en}
                </span>
              </div>
              <p className="mt-1 text-[10.5px] leading-relaxed text-slate-400">{fa ? formula.status_reason_fa : formula.status_reason_en}</p>
              <div className="mt-2 space-y-1">
                {formula.components.map((c, i) => (
                  <div key={i} className="flex items-baseline justify-between gap-2 rounded border border-white/5 bg-white/[0.015] px-2 py-1">
                    <span className="text-[10.5px] text-slate-300">{fa ? c.name_fa : c.name_en}</span>
                    <span className="font-mono text-[9px] text-slate-600">
                      {c.concentration ?? ""} {c.role !== "active" ? `· ${c.role}` : ""}
                    </span>
                  </div>
                ))}
              </div>
            </div>

            {/* Preparation is gated. */}
            {formula.preparation_en ? (
              <div className="glass p-4">
                <h3 className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {fa ? "روش ساخت" : "Preparation"}
                </h3>
                <p className="whitespace-pre-wrap text-[11px] leading-relaxed text-slate-300">
                  {fa ? formula.preparation_fa : formula.preparation_en}
                </p>
              </div>
            ) : (
              <div className="rounded-lg border border-rose-500/25 bg-rose-500/[0.06] p-3">
                <div className="mb-1 text-[9.5px] uppercase tracking-wider text-rose-300/80">
                  {fa ? "روش ساخت منتشر نمی‌شود" : "Preparation withheld"}
                </div>
                <p className="text-[10.5px] leading-relaxed text-rose-200/70">
                  {fa ? formula.preparation_withheld_reason_fa : formula.preparation_withheld_reason_en}
                </p>
              </div>
            )}

            {/* BUD */}
            <div className="glass p-4">
              <h3 className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                {fa ? "ماندگاری" : "Beyond-use date"}
              </h3>
              <div className="flex items-center gap-2">
                <span className="font-mono text-[13px] text-slate-200">{formula.bud_block.bud ?? "—"}</span>
                <span className={`rounded border px-1.5 py-0.5 text-[8.5px] ${
                  formula.bud_block.basis === "measured"
                    ? "border-emerald-500/30 text-emerald-300"
                    : formula.bud_block.basis === "convention"
                      ? "border-amber-500/30 text-amber-300"
                      : "border-slate-500/30 text-slate-400"
                }`}>
                  {formula.bud_block.basis}
                </span>
              </div>
              <p className="mt-1 text-[10px] leading-relaxed text-slate-500">{fa ? formula.bud_block.basis_note_fa : formula.bud_block.basis_note_en}</p>
            </div>

            {/* Storage / contraindications */}
            <div className="glass p-3">
              <div className="grid gap-2 sm:grid-cols-2">
                <div>
                  <div className="text-[9px] uppercase tracking-wider text-slate-600">{fa ? "نگهداری" : "Storage"}</div>
                  <p className="text-[10.5px] leading-relaxed text-slate-400">{fa ? formula.storage_fa : formula.storage_en}</p>
                </div>
                <div>
                  <div className="text-[9px] uppercase tracking-wider text-slate-600">{fa ? "موارد منع" : "Contraindications"}</div>
                  <p className="text-[10.5px] leading-relaxed text-slate-400">{fa ? formula.contraindications_fa : formula.contraindications_en}</p>
                </div>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Compatibility check */}
      <div className="glass p-4">
        <h3 className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
          {fa ? "بررسی سازگاری" : "Compatibility check"}
        </h3>
        <div className="flex flex-wrap gap-1.5">
          <input
            value={check}
            onChange={(e) => setCheck(e.target.value)}
            placeholder={fa ? "مواد را با کاما جدا کنید" : "ingredients, comma separated"}
            className="min-w-[220px] flex-1 rounded-md border border-white/10 bg-white/[0.03] px-2.5 py-1.5 text-[11.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none"
          />
          <button
            type="button"
            onClick={runCheck}
            disabled={busy}
            className="rounded-md border border-white/20 px-3 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
          >
            {busy ? "…" : fa ? "بررسی" : "Check"}
          </button>
        </div>

        {result && (
          <div className="mt-2 space-y-1.5">
            <div className="flex items-center gap-2">
              <span
                className={`rounded border px-1.5 py-0.5 text-[9.5px] ${
                  result.verdict === "incompatible"
                    ? "border-rose-500/40 bg-rose-500/10 text-rose-300"
                    : result.verdict === "requires_review"
                      ? "border-amber-500/40 bg-amber-500/10 text-amber-300"
                      : result.verdict === "not_assessed"
                        ? "border-slate-500/40 text-slate-400"
                        : "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                }`}
              >
                {result.verdict}
              </span>
              <span className="font-mono text-[9px] text-slate-600">
                assessed: {String(result.assessed)}
              </span>
            </div>
            <p className="text-[10.5px] leading-relaxed text-slate-400">{fa ? result.fa : result.en}</p>
            {result.findings.map((f, i) => (
              <div key={i} className="rounded border border-white/5 bg-white/[0.015] p-2">
                <p className="text-[10.5px] leading-relaxed text-slate-300">{fa ? f.fa : f.en}</p>
                <p className="mt-0.5 font-mono text-[8.5px] text-slate-600">
                  {f.rule} · {f.severity} · {f.ingredients.join(" + ")}
                </p>
              </div>
            ))}
            {result.unknown_ingredients.length > 0 && (
              <p className="text-[10px] text-amber-300/70">
                {fa ? "بدون اطلاعات برای:" : "No property data for:"} {result.unknown_ingredients.join(", ")}
              </p>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
