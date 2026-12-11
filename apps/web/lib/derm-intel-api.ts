/**
 * Client for the dermatology intelligence modules.
 *
 * Same rules as `derm-api.ts`: relative URLs, uncached, and every type keeps the
 * fields that record absence. `status`, `declared_gaps`, `assessed: false`,
 * `review_required: true` are part of the contract, not error handling.
 */

const BASE = "/api/v1/dermatology";

async function get<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`dermatology ${path}: ${res.status} ${body.slice(0, 200)}`);
  }
  return (await res.json()) as T;
}

// --------------------------------------------------------------------------- //
// Profiles
// --------------------------------------------------------------------------- //

export type ProfileSummary = {
  slug: string;
  name_en: string;
  name_fa: string;
  icd10: string | null;
  authored: boolean;
  completeness: number;
  declared_gaps: number;
  images: number;
};

export type Claim = {
  text_en: string;
  text_fa: string;
  source: string | null;
  url: string | null;
  year: number | null;
  verified: boolean;
  evidence?: string | null;
  evidence_label_en?: string | null;
  evidence_label_fa?: string | null;
  caveat_en?: string | null;
  caveat_fa?: string | null;
  is_gap?: boolean;
  line_en?: string | null;
  line_fa?: string | null;
};

export type ProfileAudit = {
  slug: string;
  filled_fields: number;
  declared_gaps: number;
  gap_fields: string[];
  gap_labels_en: string[];
  gap_labels_fa: string[];
  total_claims: number;
  unsourced_claims: number;
  completeness: number;
};

export type Profile = {
  slug: string;
  authored: boolean;
  sections: Record<string, Record<string, unknown>>;
  images: Record<string, unknown>[];
  audit: ProfileAudit;
  sources: string[];
  meta: { version?: string; verification_note_en?: string; verification_note_fa?: string };
  policy_en: string;
  policy_fa: string;
};

export type TabInfo = {
  key: string;
  en: string;
  fa: string;
  status: "sourced" | "partial" | "gap";
  note_en: string;
  note_fa: string;
};

export type TreatmentRow = Claim & {
  line: string;
  recommendation_class: string;
  class_label_en: string;
  class_label_fa: string;
  class_basis_en: string;
};

export type TreatmentDetail = {
  slug: string;
  groups: Record<string, TreatmentRow[]>;
  coverage: Record<string, number>;
  not_covered: string[];
  declared_gaps: Claim[];
  classes_used: string[];
  policy_en: string;
  policy_fa: string;
};

// --------------------------------------------------------------------------- //
// Phytotherapy
// --------------------------------------------------------------------------- //

export type EvidenceLevel = {
  label_en: string;
  label_fa: string;
  count: number;
  present: boolean;
  items: {
    evidence: string;
    claim_en: string;
    claim_fa: string;
    citation: string;
    pmid?: string;
    doi?: string;
    year?: number;
  }[];
};

export type Plant = {
  slug: string;
  name_en: string;
  name_fa: string;
  name_latin: string;
  family: string;
  quality: string;
  quality_reason_en: string;
  quality_reason_fa: string;
  traditional_use_en: string;
  traditional_use_fa: string;
  contradictions_en: string;
  contradictions_fa: string;
  adverse_effects_en: string;
  adverse_effects_fa: string;
  acd_risk_en: string;
  acd_risk_fa: string;
  pregnancy_en: string;
  pregnancy_fa: string;
  breastfeeding_en: string;
  breastfeeding_fa: string;
  indications_studied: string[];
  evidence_by_level: Record<string, EvidenceLevel>;
  human_evidence_absent: boolean;
  /** Whatever the evidence rests on. A pooled RCT analysis counts; a review of
   *  formulation work does not. Declared in the seed, not guessed from prose. */
  human_evidence_basis: "individual_trials" | "pooled_analysis_of_trials" | "none";
  reviews_of_trials: number;
  reviews_unclassified: number;
  preclinical_only: boolean;
  review_without_trials: boolean;
  case_reports_of_harm: Record<string, unknown>[];
  standing_en: string;
  standing_fa: string;
  contradiction_present: boolean;
  safety_en: Record<string, string>;
  safety_fa: Record<string, string>;
};

export type PlantSummary = {
  slug: string;
  name_en: string;
  name_fa: string;
  name_latin: string;
  family: string;
  quality: string;
  human_trials: number;
  systematic_reviews: number;
  has_contradictions: boolean;
  acd_documented: boolean;
  indications_studied: string[];
};

// --------------------------------------------------------------------------- //
// Compounding
// --------------------------------------------------------------------------- //

export type FormulaSummary = {
  slug: string;
  name_en: string;
  name_fa: string;
  type: string;
  status: "established" | "experimental" | "refused";
  dispensable: boolean;
  components: number;
  has_stability: boolean;
};

export type Formula = FormulaSummary & {
  status_reason_en: string;
  status_reason_fa: string;
  meaning_en: string;
  meaning_fa: string;
  components: { name_en: string; name_fa: string; role: string; concentration?: string }[];
  concentration: string | null;
  preparation_en: string | null;
  preparation_fa: string | null;
  preparation_withheld_reason_en: string | null;
  preparation_withheld_reason_fa: string | null;
  stability_en: string;
  stability_fa: string;
  bud_block: {
    bud: string | null;
    stated_in_source: string | null;
    basis: "measured" | "convention" | "unverified";
    basis_note_en: string;
    basis_note_fa: string;
  };
  storage_en: string;
  storage_fa: string;
  contraindications_en: string;
  contraindications_fa: string;
  evidence: string;
};

export type CompatibilityResult = {
  ingredients: string[];
  assessed: boolean;
  verdict: "incompatible" | "requires_review" | "no_rule_triggered" | "not_assessed";
  worst: string | null;
  findings: { rule: string; ingredients: string[]; en: string; fa: string; severity: string }[];
  unknown_ingredients: string[];
  en: string;
  fa: string;
};

// --------------------------------------------------------------------------- //
// Labs
// --------------------------------------------------------------------------- //

/** The catalogue row. Deliberately thin — `/labs/{slug}` carries the dossier. */
export type LabSummary = {
  slug: string;
  name_en: string;
  name_fa: string;
  category: string;
  invasiveness: string;
  turnaround: string;
  performance_known: boolean;
  limits_negative: boolean;
  conditions: string[];
};

export type LabTest = LabSummary & {
  indication_en: string;
  indication_fa: string;
  when_to_order_en: string;
  when_to_order_fa: string;
  sample_en: string;
  sample_fa: string;
  preparation_en: string;
  preparation_fa: string;
  performance: unknown;
  performance_note_en: string;
  performance_note_fa: string;
  positive_en: string;
  negative_en: string;
  false_positive_en: string;
  false_negative_en: string;
  invalid_sample_en: string;
  does_not_exclude: { en: string; fa: string }[];
  negative_is_not_exclusion: boolean;
  performance_known: boolean;
  escalate_en: string;
};

export type LabInterpretation = {
  test: string;
  result: string;
  reading_en: string;
  reading_fa: string;
  weakened_by: string[];
  does_not_exclude: { en: string; fa: string }[];
  next_step: {
    test: string;
    result: string;
    defined: boolean;
    next_en: string;
    next_fa: string;
    because_en?: string;
    because_fa?: string;
    reminder_en?: string | null;
    escalate_en?: string | null;
  };
};

// --------------------------------------------------------------------------- //
// Histopathology
// --------------------------------------------------------------------------- //

export type BiopsyProcedure = {
  slug: string;
  name_en: string;
  name_fa: string;
  diameter: string;
  indication_en: string;
  indication_fa: string;
  location_en: string;
  location_fa: string;
  sampling_en: string;
  sampling_fa: string;
  handling_en: string;
  handling_fa: string;
  limitations_en: string;
  limitations_fa: string;
  anaesthesia_en: string;
  anaesthesia_fa: string;
  closure_en: string;
  closure_fa: string;
};

export type DraftReport = {
  status: "draft";
  provisional_impression: string | null;
  is_final_diagnosis: false;
  review_required: true;
  signed_by: null;
  sections: Record<string, unknown>;
  missing_for_review: { field: string; en: string; fa: string }[];
  disclaimer_en: string;
  disclaimer_fa: string;
  signature_block: Record<string, unknown>;
};

// --------------------------------------------------------------------------- //
// Image intelligence
// --------------------------------------------------------------------------- //

export type ImageAnalysis = {
  ok: boolean;
  diagnosis_available: false;
  diagnosis_unavailable_reason_en: string;
  diagnosis_unavailable_reason_fa: string;
  quality?: {
    width: number;
    height: number;
    short_side: number;
    megapixels: number;
    brightness: number;
    contrast: number;
    sharpness: number;
    colour_cast: number;
    usable_for_review: boolean;
    method_en: string;
    method_fa: string;
  };
  issues?: { code: string; severity: string; en: string; fa: string; fix_en: string; fix_fa: string }[];
  blocking_issues?: number;
  advice_en?: string;
  advice_fa?: string;
  privacy_en?: string;
  error_en?: string;
};

// --------------------------------------------------------------------------- //
// Interactions & decisions
// --------------------------------------------------------------------------- //

export type InteractionLevel = { id: string; en: string; fa: string };

export type InteractionCheck = {
  requested: string[];
  verdict: string;
  verdict_label_en: string;
  verdict_label_fa: string;
  verdict_basis_en: string;
  verdict_basis_fa: string;
  levels: InteractionLevel[];
  axes: {
    drug_drug: { found: Record<string, unknown>[]; count: number; pairs_asked: number; pairs_answerable_by_dataset: number; pairs_unanswerable: string[][] };
    drug_food: { found: { drug: string; food_en: string; food_fa: string; basis_en: string }[]; count: number; note_en: string };
    drug_herb: { found: unknown[]; count: number; coverage_en: string; coverage_fa: string };
    duplicate_therapy: { found: Record<string, string[]>; count: number; note_en: string };
    pregnancy_paediatric: { rows: Record<string, unknown>[]; count: number; note_en: string };
  };
  coverage: { drugs_known_to_dataset: string[]; drugs_absent_from_dataset: string[]; coverage_ratio: number; can_claim_safety: boolean };
  caveat_en: string;
  caveat_fa: string;
};

export type DecisionResult = {
  condition: string | null;
  recommendations: {
    rule: string;
    trigger_en: string;
    action_en: string;
    action_fa: string;
    because_en: string;
    because_fa: string;
    priority: "emergency" | "urgent" | "routine";
    source_en: string | null;
  }[];
  blocked_rules: { rule: string; missing_fact_en: string; needs_en: string }[];
  missing_information: { field: string; label_en: string; label_fa: string; unblocks_rules: number }[];
  differential: Record<string, unknown> | null;
  treatment_plan: TreatmentDetail | null;
  audit: { rules_evaluated: number; fired: number; blocked_for_missing_fact: number; rule_ids: string[] };
};

export type SafetyCheck = {
  id: string;
  en: string;
  fa: string;
  what_en: string;
  what_fa: string;
};

export type SafetyFinding = {
  check: string;
  check_label_en: string;
  check_label_fa: string;
  verdict: "pass" | "flag" | "blocked";
  severity: string;
  finding_en: string;
  finding_fa: string;
  because_en: string;
  because_fa: string;
  needs: string[];
};

export type SafetyResult = {
  checks: SafetyFinding[];
  checks_run: number;
  flagged: string[];
  blocked: string[];
  passed: string[];
  /** True only when every check ran and found nothing. */
  clear: boolean;
  overall: "emergency" | "contraindicated" | "major" | "moderate" | "unverified" | "none_identified";
  may_proceed_unqualified: boolean;
  needs: string[];
  human_approval_required: true;
  must_review_en: string;
  must_review_fa: string;
  audit: { checks_declared: number; checks_run: number; policy: string };
};

export type BenchmarkResult = {
  total_cases: number;
  passed: number;
  failed: number;
  by_category: Record<string, { total: number; passed: number; rate: number }>;
  failures: Record<string, unknown>[];
  what_this_measures_en: string;
  what_this_measures_fa: string;
  what_this_does_not_measure_en: string;
  what_this_does_not_measure_fa: string;
  absences: { en: string; fa: string; status: string }[];
};

// --------------------------------------------------------------------------- //
// Calls
// --------------------------------------------------------------------------- //

export const dermIntel = {
  profiles: () => get<{ count: number; authored: number; items: ProfileSummary[]; thin_note_en: string }>("/profiles"),
  profile: (slug: string) => get<Profile | Record<string, unknown>>(`/profiles/${encodeURIComponent(slug)}`),
  tabs: (slug: string) => get<{ slug: string; tabs: TabInfo[] }>(`/profiles/${encodeURIComponent(slug)}/tabs`),
  treatmentDetail: (slug: string) => get<TreatmentDetail>(`/profiles/treatment/${encodeURIComponent(slug)}`),

  phytotherapy: () =>
    get<{ count: number; with_human_trials: number; with_contradictions: number; with_documented_sensitisation: number; items: PlantSummary[]; separation_en: string }>(
      "/phytotherapy",
    ),
  plant: (slug: string) => get<Plant>(`/phytotherapy/${encodeURIComponent(slug)}`),

  compounding: () =>
    get<{ count: number; dispensable: number; by_status: Record<string, number>; items: FormulaSummary[]; gate_en: string; vehicles: number; compatibility_rules: number }>(
      "/compounding",
    ),
  formula: (slug: string) => get<Formula>(`/compounding/${encodeURIComponent(slug)}`),
  compatibility: (ingredients: string[]) =>
    get<CompatibilityResult>("/compounding/compatibility", { method: "POST", body: JSON.stringify({ ingredients }) }),

  labs: () =>
    get<{ count: number; with_published_performance: number; with_negative_limits: number; items: LabSummary[]; principle_en: string }>("/labs"),
  labTest: (slug: string) => get<LabTest>(`/labs/${encodeURIComponent(slug)}`),
  interpretLab: (slug: string, result: string, context: Record<string, unknown> = {}) =>
    get<LabInterpretation>(`/labs/${encodeURIComponent(slug)}/interpret`, {
      method: "POST",
      body: JSON.stringify({ result, context }),
    }),

  biopsy: () =>
    get<{ procedures: BiopsyProcedure[]; stains: { slug: string; name_en: string; name_fa: string; purpose_en: string; purpose_fa: string }[]; rule_en: string }>(
      "/biopsy",
    ),
  draftReport: (payload: Record<string, unknown>) =>
    get<DraftReport>("/biopsy/draft-report", { method: "POST", body: JSON.stringify(payload) }),

  imageReferences: (slug?: string) =>
    get<{ count: number; items: Record<string, unknown>[]; policy_en: string }>(`/images${slug ? `?slug=${encodeURIComponent(slug)}` : ""}`),
  analyseImage: async (file: File): Promise<ImageAnalysis> => {
    const res = await fetch(`${BASE}/images/analyse`, {
      method: "POST",
      headers: { "Content-Type": file.type || "application/octet-stream" },
      body: file,
    });
    return (await res.json()) as ImageAnalysis;
  },

  interactionLevels: () => get<{ levels: InteractionLevel[]; note_en: string }>("/interactions/levels"),
  checkInteractions: (drugs: string[]) =>
    get<InteractionCheck>("/interactions/check", { method: "POST", body: JSON.stringify({ drugs }) }),

  decide: (summary: Record<string, unknown>) =>
    get<DecisionResult>("/decide", { method: "POST", body: JSON.stringify(summary) }),
  safetyChecks: () => get<{ checks: SafetyCheck[]; policy_en: string; policy_fa: string }>("/safety/checks"),
  safetyValidate: (summary: Record<string, unknown>, proposed_drugs: string[]) =>
    get<SafetyResult>("/safety/validate", { method: "POST", body: JSON.stringify({ summary, proposed_drugs }) }),

  benchmark: () => get<BenchmarkResult>("/benchmark"),
};
