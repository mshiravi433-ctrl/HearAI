"use client";

import { useEffect, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, ErrorBox, Disclaimer } from "@/components/ui";
import { dermIntel, type SafetyResult } from "@/lib/derm-intel-api";

/**
 * Safety & validation.
 *
 * Blocked checks are the same size as flagged ones. A screen where "could not
 * check" looks quieter than "checked and clear" teaches the reader to skip it,
 * and skipping it is the failure mode this whole layer exists to prevent. The
 * overall verdict is rendered as a sentence, not a colour.
 */

const VERDICT_TONE: Record<string, string> = {
  pass: "border-emerald-500/30 bg-emerald-500/[0.07] text-emerald-300",
  flag: "border-rose-500/35 bg-rose-500/[0.08] text-rose-300",
  blocked: "border-amber-500/35 bg-amber-500/[0.07] text-amber-300",
};

const VERDICT_GLYPH: Record<string, string> = { pass: "✓", flag: "!", blocked: "∅" };

const VERDICT_WORD: Record<string, { en: string; fa: string }> = {
  pass: { en: "checked, nothing found", fa: "بررسی شد، چیزی یافت نشد" },
  flag: { en: "checked, finding to review", fa: "بررسی شد، موردی برای بازبینی" },
  blocked: { en: "could not check", fa: "امکان بررسی نبود" },
};

const OVERALL: Record<string, { en: string; fa: string }> = {
  emergency: { en: "Emergency features present", fa: "نشانه‌های اورژانسی موجود" },
  contraindicated: { en: "A contraindication was found", fa: "یک منع مصرف یافت شد" },
  major: { en: "A major safety finding was found", fa: "یک یافتهٔ ایمنی عمده یافت شد" },
  moderate: { en: "A moderate finding was found", fa: "یک یافتهٔ متوسط یافت شد" },
  unverified: { en: "Not verified — at least one check could not run", fa: "تأیید نشد — دست‌کم یک بررسی اجرا نشد" },
  none_identified: { en: "Nothing identified, with every check having run", fa: "چیزی یافت نشد، با اجرای همهٔ بررسی‌ها" },
};

export default function SafetyPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [checks, setChecks] = useState<{ id: string; en: string; fa: string; what_en: string; what_fa: string }[] | null>(null);
  const [policy, setPolicy] = useState<{ en: string; fa: string } | null>(null);
  const [result, setResult] = useState<SafetyResult | null>(null);
  const [error, setError] = useState(false);
  const [busy, setBusy] = useState(false);

  const [age, setAge] = useState("");
  const [weight, setWeight] = useState("");
  const [pregnancy, setPregnancy] = useState<"unset" | "yes" | "no">("unset");
  const [lactation, setLactation] = useState<"unset" | "yes" | "no">("unset");
  const [allergies, setAllergies] = useState("");
  const [drugs, setDrugs] = useState("");
  const [renal, setRenal] = useState<"unset" | "yes" | "no">("unset");
  const [hepatic, setHepatic] = useState<"unset" | "yes" | "no">("unset");
  const [mucosal, setMucosal] = useState(false);
  const [detachment, setDetachment] = useState(false);
  const [confirmed, setConfirmed] = useState<"unset" | "yes" | "no">("unset");

  useEffect(() => {
    dermIntel
      .safetyChecks()
      .then((r) => {
        setChecks(r.checks);
        setPolicy({ en: r.policy_en, fa: r.policy_fa });
      })
      .catch(() => setError(true));
  }, []);

  const tri = (v: "unset" | "yes" | "no") => (v === "unset" ? null : v === "yes");

  async function run() {
    setBusy(true);
    try {
      const summary: Record<string, unknown> = {
        age_years: age.trim() === "" ? null : Number(age),
        weight_kg: weight.trim() === "" ? null : Number(weight),
        pregnancy: tri(pregnancy),
        lactation: tri(lactation),
        allergies: allergies.split(",").map((s) => s.trim()).filter(Boolean),
        renal_impairment: tri(renal),
        hepatic_impairment: tri(hepatic),
        mucosal_involvement: mucosal,
        skin_detachment: detachment,
        microbiology_confirmed: tri(confirmed),
      };
      const proposed = drugs.split(",").map((s) => s.trim()).filter(Boolean);
      setResult(await dermIntel.safetyValidate(summary, proposed));
    } catch {
      setError(true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="animate-fade-up">
      <PageHeader
        eyebrow={fa ? "ایمنی" : "Safety"}
        title={fa ? "لایهٔ ایمنی و اعتبارسنجی" : "Safety & validation layer"}
        description={
          fa
            ? "هشت بررسی پیش از هر توصیه. بررسی‌ای که نمی‌تواند اجرا شود، مسدود گزارش می‌شود، نه تأییدشده."
            : "Eight checks before any recommendation. A check that cannot run is reported as blocked, never as passed."
        }
        breadcrumb={[{ label: fa ? "پوست" : "Dermatology", href: "/dermatology" }, { label: fa ? "ایمنی" : "Safety" }]}
      />

      {error && <ErrorBox message={fa ? "بارگذاری لایهٔ ایمنی ناموفق بود." : "Safety layer failed to load."} />}

      {policy && (
        <div className="mb-4 rounded-lg border border-amber-500/20 bg-amber-500/[0.04] p-3">
          <p className="text-[10.5px] leading-relaxed text-amber-200/75">{fa ? policy.fa : policy.en}</p>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <div className="glass space-y-2 p-4">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {fa ? "فکت‌های بیمار" : "Patient facts"}
          </h3>
          <p className="text-[9.5px] leading-relaxed text-slate-600">
            {fa ? "هر فیلد خالی، بررسی مربوط را مسدود می‌کند." : "Every empty field blocks its check. That is the design."}
          </p>

          <Row label={fa ? "سن" : "Age (years)"}>
            <input value={age} onChange={(e) => setAge(e.target.value)} inputMode="numeric" className={IN} placeholder="—" />
          </Row>
          <Row label={fa ? "وزن (کیلوگرم)" : "Weight (kg)"}>
            <input value={weight} onChange={(e) => setWeight(e.target.value)} inputMode="numeric" className={IN} placeholder="—" />
          </Row>
          <Row label={fa ? "بارداری" : "Pregnancy"}>
            <Tri value={pregnancy} onChange={setPregnancy} fa={fa} />
          </Row>
          <Row label={fa ? "شیردهی" : "Lactation"}>
            <Tri value={lactation} onChange={setLactation} fa={fa} />
          </Row>
          <Row label={fa ? "حساسیت‌ها" : "Allergies"}>
            <input value={allergies} onChange={(e) => setAllergies(e.target.value)} className={IN} placeholder="penicillin, lanolin" />
          </Row>
          <Row label={fa ? "داروهای پیشنهادی" : "Proposed agents"}>
            <input value={drugs} onChange={(e) => setDrugs(e.target.value)} className={IN} placeholder="methotrexate, ibuprofen" />
          </Row>
          <Row label={fa ? "نارسایی کلیوی" : "Renal impairment"}>
            <Tri value={renal} onChange={setRenal} fa={fa} />
          </Row>
          <Row label={fa ? "نارسایی کبدی" : "Hepatic impairment"}>
            <Tri value={hepatic} onChange={setHepatic} fa={fa} />
          </Row>
          <Row label={fa ? "تأیید میکروبی" : "Microbiology confirmed"}>
            <Tri value={confirmed} onChange={setConfirmed} fa={fa} />
          </Row>

          <div className="space-y-1 pt-1">
            <Toggle checked={mucosal} onChange={setMucosal} fa={fa} en="Mucosal involvement" faLabel="درگیری مخاطی" />
            <Toggle checked={detachment} onChange={setDetachment} fa={fa} en="Skin detachment" faLabel="جداشدن پوست" />
          </div>

          <button
            type="button"
            onClick={run}
            disabled={busy}
            className="mt-1 w-full rounded-md border border-white/20 py-1.5 text-[11.5px] text-slate-200 transition hover:bg-white/10 disabled:opacity-40"
          >
            {busy ? "…" : fa ? "اجرای هشت بررسی" : "Run all eight checks"}
          </button>
        </div>

        <div className="min-w-0 space-y-2.5">
          {result && (
            <div className="glass p-4">
              <div className="flex flex-wrap items-baseline justify-between gap-2">
                <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                  {fa ? "نتیجهٔ کلی" : "Overall"}
                </h3>
                <span className="font-mono text-[9.5px] text-slate-600">
                  {result.checks_run}/{result.audit.checks_declared} run
                </span>
              </div>
              <p
                className={`mt-1.5 rounded-md border px-2.5 py-2 text-[12px] leading-relaxed ${
                  result.overall === "none_identified"
                    ? "border-emerald-500/30 bg-emerald-500/[0.07] text-emerald-200"
                    : result.overall === "emergency" || result.overall === "contraindicated"
                      ? "border-rose-500/40 bg-rose-500/[0.09] text-rose-200"
                      : "border-amber-500/30 bg-amber-500/[0.07] text-amber-200"
                }`}
              >
                {fa ? OVERALL[result.overall]?.fa : OVERALL[result.overall]?.en}
              </p>
              {result.needs.length > 0 && (
                <p className="mt-1.5 text-[10px] text-slate-500">
                  {fa ? "پاسخ لازم برای اجرای بررسی‌ها:" : "Needed to run the blocked checks:"}{" "}
                  <span className="font-mono text-slate-400">{result.needs.join(", ")}</span>
                </p>
              )}
              <p className="mt-1.5 text-[9.5px] leading-relaxed text-slate-600">
                {fa ? result.must_review_fa : result.must_review_en}
              </p>
            </div>
          )}

          <div className="space-y-1.5">
            {(checks ?? []).map((c) => {
              const r = result?.checks.find((x) => x.check === c.id);
              const verdict = r?.verdict;
              return (
                <div
                  key={c.id}
                  className={`rounded-lg border p-2.5 ${
                    verdict ? VERDICT_TONE[verdict] : "border-white/8 bg-white/[0.015] text-slate-500"
                  }`}
                >
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="flex h-4 w-4 items-center justify-center rounded-sm border border-current text-[9px] font-bold">
                      {verdict ? VERDICT_GLYPH[verdict] : "·"}
                    </span>
                    <span className="text-[11px] font-medium">{fa ? c.fa : c.en}</span>
                    <span className="text-[9px] opacity-70">
                      {verdict ? (fa ? VERDICT_WORD[verdict].fa : VERDICT_WORD[verdict].en) : fa ? "اجرا نشده" : "not run"}
                    </span>
                    {r && r.severity !== "info" && r.severity !== "blocked" && (
                      <span className="rounded bg-black/20 px-1 py-0.5 font-mono text-[8.5px]">{r.severity}</span>
                    )}
                  </div>

                  {!r && <p className="mt-1 text-[10px] leading-relaxed opacity-70">{fa ? c.what_fa : c.what_en}</p>}

                  {r && (
                    <>
                      <p className="mt-1 text-[10.5px] leading-relaxed">{fa ? r.finding_fa : r.finding_en}</p>
                      <p className="mt-0.5 text-[9.5px] leading-relaxed opacity-70">{fa ? r.because_fa : r.because_en}</p>
                      {r.needs.length > 0 && (
                        <p className="mt-1 font-mono text-[8.5px] opacity-70">
                          needs: {r.needs.join(", ")}
                        </p>
                      )}
                    </>
                  )}
                </div>
              );
            })}
          </div>

          {!result && checks && (
            <p className="text-[10.5px] text-slate-500">
              {fa ? "فکت‌ها را پر کنید و بررسی‌ها را اجرا کنید." : "Fill the facts and run the checks."}
            </p>
          )}
        </div>
      </div>

      <div className="mt-6">
        <Disclaimer />
      </div>
    </div>
  );
}

const IN =
  "w-full rounded-md border border-white/10 bg-white/[0.03] px-2 py-1 text-[11.5px] text-slate-200 placeholder:text-slate-600 focus:border-white/25 focus:outline-none";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block">
      <span className="mb-0.5 block text-[9.5px] uppercase tracking-wider text-slate-600">{label}</span>
      {children}
    </label>
  );
}

function Tri({
  value,
  onChange,
  fa,
}: {
  value: "unset" | "yes" | "no";
  onChange: (v: "unset" | "yes" | "no") => void;
  fa: boolean;
}) {
  const opts: { id: "unset" | "yes" | "no"; label: string }[] = [
    { id: "unset", label: "—" },
    { id: "yes", label: fa ? "بله" : "yes" },
    { id: "no", label: fa ? "خیر" : "no" },
  ];
  return (
    <div className="flex gap-1">
      {opts.map((o) => (
        <button
          key={o.id}
          type="button"
          onClick={() => onChange(o.id)}
          className={`flex-1 rounded border px-1 py-0.5 text-[10.5px] transition ${
            value === o.id ? "border-white/30 bg-white/10 text-slate-100" : "border-white/10 text-slate-500 hover:border-white/20"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

function Toggle({
  checked,
  onChange,
  en,
  faLabel,
  fa,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  en: string;
  faLabel: string;
  fa: boolean;
}) {
  return (
    <button
      type="button"
      onClick={() => onChange(!checked)}
      className={`flex w-full items-center gap-2 rounded-md border px-2 py-1 text-left text-[10.5px] transition ${
        checked ? "border-rose-500/40 bg-rose-500/10 text-rose-200" : "border-white/10 text-slate-400 hover:border-white/20"
      }`}
    >
      <span className={`flex h-3 w-3 items-center justify-center rounded-sm border text-[8px] ${checked ? "border-current" : "border-white/20"}`}>
        {checked ? "!" : ""}
      </span>
      {fa ? faLabel : en}
    </button>
  );
}
