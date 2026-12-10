export type Lang = "en" | "fa";

export type Disease = {
  slug: string;
  name: string;
  name_en: string;
  name_fa: string;
  category: string;
  icd10?: string | null;
  summary: string;
};

export type DiseaseDetail = Disease & {
  pathophysiology: string;
  symptoms: { en: string; fa: string; key: boolean }[];
  red_flags: string[];
  diagnostics: { test: string; finding: string; class: string }[];
  treatment: { line: string; items: string[] }[];
  guidelines: { source: string; year: number; ref: string }[];
  related_drugs: string[];
  prognosis: string;
  pearls: string[];
  disclaimer: string;
};

export type DrugSummary = {
  slug: string;
  name: string;
  drug_class: string;
  class_code: string;
  high_alert: boolean;
  origin?: "synthetic" | "herbal" | "supplement";
  brand_names?: string[];
};

export type DrugInteraction = {
  interaction_id: string;
  slug: string;
  name: string;
  severity: "contraindicated" | "major" | "moderate" | "minor";
  summary_en: string;
  summary_fa: string;
  management_en: string;
  management_fa: string;
};

export type DrugDetail = DrugSummary & {
  brand_names: string[];
  origin?: "synthetic" | "herbal" | "supplement";
  otc?: boolean;
  herbal_name?: string | null;
  pregnancy_risk?: string | null;
  cost_tier?: string | null;
  mechanism: string;
  indications: string[];
  contraindications: string[];
  adult_dosage: string;
  pediatric_dosage: string;
  renal_adjustment: string;
  hepatic_adjustment: string;
  adverse_effects: string[];
  pregnancy: string;
  monitoring: string[];
  toxicity: string;
  overdose: string;
  interactions: DrugInteraction[];
  disclaimer: string;
};

export type CalcResult = {
  key: string;
  score: number;
  display_score: string;
  risk_label: string;
  risk_label_fa: string;
  interpretation: string;
  interpretation_fa: string;
  components: { label: string; label_fa: string; value: unknown; points: number }[];
  warnings: string[];
  source: string;
  source_url: string;
  source_status: "standard-of-care" | "demo-unvalidated";
  valid: boolean;
  disclaimer?: Record<Lang, string>;
  note?: string;
};

export type AgentResult = {
  task: string;
  routed_agents: string[];
  engine: string;
  llm_used: boolean;
  confidence: number;
  confidence_type: string;
  emergency: boolean;
  contradictions: { type: string; message_en: string; message_fa: string }[];
  agents: {
    agent: string;
    task: string;
    content_en: string;
    content_fa: string;
    confidence: number;
    confidence_type: string;
    evidence: { source: string; detail: string; url: string; kind: string }[];
    safety: Record<string, unknown>;
    engine: string;
    latency_ms: number;
    data: Record<string, unknown>;
  }[];
  evidence: { source: string; detail: string; url: string; kind: string }[];
  disclaimer: Record<Lang, string>;
  limitations_en: string;
  limitations_fa: string;
};

export type Patient = {
  id: string;
  name: string;
  age: number;
  sex: "male" | "female";
  conditions: string[];
  medications: string[];
  allergies: string[];
  notes: string;
  created_at: string;
  updated_at: string;
};

export type TriageResult = {
  level: "emergency" | "urgent" | "prompt" | "routine";
  level_fa: string;
  fired_rules: { rule_id: string; severity: string; message_en: string; message_fa: string }[];
  advice_en: string;
  advice_fa: string;
  differential_candidates: { slug: string; matched_symptoms: number }[];
  limitations_en: string;
  limitations_fa: string;
  engine: string;
};

export type ECGAnalysis = {
  status: string;
  engine: string;
  confidence: number;
  heart_rate?: number | null;
  rhythms: { code: string; en: string; fa: string }[];
  findings: { code: string; en: string; fa: string; severity?: string }[];
  intervals: Record<string, number | null>;
  quality: { score: number; grade: string };
  flags: string[];
  next_steps_en: string;
  next_steps_fa: string;
  disclaimer_en: string;
  disclaimer_fa: string;
};

export type DifferentialResult = {
  engine: string;
  disclaimer_en: string;
  disclaimer_fa: string;
  input: Record<string, unknown>;
  differential: {
    slug: string;
    name_en: string;
    name_fa: string;
    category: string;
    raw_score: number;
    supporting_evidence: string[];
    conflicting_evidence: string[];
    missing_data: string[];
    rank: number;
    heuristic_confidence: number;
    confidence_type: string;
  }[];
  missing_information: string[];
  next_steps_en: string[];
  next_steps_fa: string[];
};


// ---------------------------------------------------------- prescription
export type PrescriptionLine = {
  drug: string;
  slug: string;
  drug_class: string;
  brand_examples: string[];
  origin: "synthetic" | "herbal" | "supplement";
  dose: string;
  dose_translated: boolean;
  routes: string[];
  high_alert: boolean;
  renal_adjustment: string;
  hepatic_adjustment: string;
  monitoring: string[];
  pregnancy_note: string;
  pregnancy_risk?: string | null;
  cost_tier?: string | null;
  egfr?: number;
  ckd_stage?: string;
  warnings: {
    type: "renal" | "pregnancy" | "allergy" | "weight_based";
    severity: "critical" | "major" | "info";
    en: string;
    fa: string;
  }[];
};

export type PrescriptionDraft = {
  status: "draft" | "insufficient_input";
  requires_clinician_signature?: boolean;
  message_en?: string;
  message_fa?: string;
  prescription?: {
    indication: string;
    patient: {
      age?: number | null;
      sex?: string | null;
      weight_kg?: number | null;
      egfr?: number | null;
      ckd_stage?: string | null;
      pregnant: boolean;
      allergies: string[];
    };
    lines: PrescriptionLine[];
    interaction_summary: {
      max_severity: string | null;
      counts: Record<string, number>;
      all: {
        id: string;
        drug_a: string;
        drug_b: string;
        severity: string;
        mechanism_en: string;
        mechanism_fa: string;
        management_en: string;
        management_fa: string;
      }[];
    };
    duplication_and_safety_warnings: { type: string; severity: string; en: string; fa: string }[];
    blocking_issues: { drug_a: string; drug_b: string; en: string; fa: string }[];
    unknown_drugs: string[];
    translation_gaps: string[];
  };
  safety_checklist_en?: string[];
  safety_checklist_fa?: string[];
  limitations_en?: string;
  limitations_fa?: string;
  disclaimer_global?: string;
};
