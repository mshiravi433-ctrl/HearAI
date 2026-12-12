/**
 * @cardioai/shared — cross-platform contracts.
 *
 * The web app imports these types directly. The Flutter client mirrors the
 * same JSON shapes in `apps/mobile/lib/core/api.dart`. Any change here must be
 * reflected in both places and in `docs/CARDIOAI_MASTER_SPEC.md` §10 (API).
 */

export type Lang = "en" | "fa";

export type Biome = {
  id: string;
  name_en: string;
  name_fa: string;
  category: string;
};

/** Severity ladder shared by the UI, the API and the PDF generator. */
export const SEVERITY_ORDER = ["minor", "moderate", "major", "contraindicated"] as const;
export type Severity = (typeof SEVERITY_ORDER)[number];

export function worstSeverity(list: Severity[]): Severity | null {
  let worst: Severity | null = null;
  for (const s of list) {
    if (!worst || SEVERITY_ORDER.indexOf(s) > SEVERITY_ORDER.indexOf(worst)) worst = s;
  }
  return worst;
}

export type TriageLevel = "routine" | "prompt" | "urgent" | "emergency";

/** Triage can only escalate: never return a lower level than an input. */
export function escalate(current: TriageLevel, next: TriageLevel): TriageLevel {
  const order: TriageLevel[] = ["routine", "prompt", "urgent", "emergency"];
  return order[Math.max(order.indexOf(current), order.indexOf(next))];
}

/** Confidence bands used for colour coding in every client. */
export function confidenceBand(value: number): "low" | "medium" | "high" {
  if (value < 0.4) return "low";
  if (value < 0.7) return "medium";
  return "high";
}

export const LOCALES: Lang[] = ["en", "fa"];

export function isRtl(lang: Lang): boolean {
  return lang === "fa";
}

/** Canonical symptom vocabulary — must match the API's SYMPTOM_ALIASES. */
export const SYMPTOM_KEYS = [
  "chest_pain",
  "radiating_pain",
  "dyspnoea",
  "palpitations",
  "syncope",
  "diaphoresis",
  "nausea",
  "orthopnoea",
  "pnd",
  "oedema",
  "leg_swelling",
  "fever",
  "exertional",
  "fatigue",
  "rest_pain",
  "severe_pain",
  "back_or_tearing_pain",
  "sudden_onset",
  "irregular_rr",
  "bradycardia",
] as const;
export type SymptomKey = (typeof SYMPTOM_KEYS)[number];

export const DISCLAIMER: Record<Lang, string> = {
  en: "CardioAI is a clinical decision-support and educational tool. It does not provide a diagnosis, prescription or treatment. All outputs must be reviewed by a qualified clinician, and in an emergency call your local emergency number.",
  fa: "CardioAI یک ابزار آموزشی و پشتیبان تصمیم بالینی است و تشخیص، نسخه یا درمان ارائه نمی‌دهد. همه خروجی‌ها باید توسط پزشک واجد شرایط بررسی شوند؛ در موارد اورژانسی با شماره اورژانس محلی تماس بگیرید.",
};
