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
  related_drugs: { slug: string; name: string }[];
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

// --- Medical brain -------------------------------------------------------

export type BrainCitation = {
  n: number;
  doc_id: string;
  kind: "disease" | "drug" | "interaction" | "procedure" | "monograph" | "calculator";
  title: string;
  route: string;
  relevance: number;
};

export type BrainSafety = {
  requires_clinician: boolean;
  triage_level: "emergency" | "urgent" | "routine" | string;
  emergency: boolean;
  matched_signals: string[];
  symptoms_recognised: string[];
  advice_en: string;
  advice_fa: string;
  emergency_notice: string;
  limitations_en: string;
  limitations_fa: string;
};

export type BrainAnswer = {
  agent: string;
  task: string;
  question: string;
  language: "en" | "fa";
  answer_markdown: string;
  grounded: boolean;
  sources_used: number;
  citations: BrainCitation[];
  safety: BrainSafety;
  reliability: { confidence: number; confidence_type: string } | number;
  confidence: number;
  confidence_type: string;
  missing_information: string[];
  caveats: string[];
  engine: "llm" | "deterministic" | string;
  fallback_reason: string;
  provider: { name: string; model: string } | null;
  limitations: string[];
  latency_ms: number;
  disclaimer: string;
};

export type MedGemmaModelInfo = {
  id: string;
  recognised: boolean;
  label_en?: string;
  label_fa?: string;
  params?: string;
  context?: number;
  modalities_en?: string;
  modalities_fa?: string;
  note_en: string;
  note_fa: string;
};

/**
 * The MedGemma provider block.
 *
 * Every field here exists because one of them alone would let the UI overstate
 * what is running. `configured` is not `enabled`, `enabled` is not `verified`,
 * and the limits and role text describe what the model may and may not do.
 */
export type MedGemmaStatus = {
  provider: string;
  configured: boolean;
  enabled: boolean;
  model: MedGemmaModelInfo;
  sampling: { temperature: number; top_p: number; top_k: number };
  max_new_tokens: number;
  vision_enabled: boolean;
  vision_reason_en: string;
  vision_reason_fa: string;
  intended_use_en: string;
  intended_use_fa: string;
  limits_en: string[];
  limits_fa: string[];
  citation_en: string;
  citation_fa: string;
  role_en: string;
  role_fa: string;
};

export type AiStatus = {
  engine: string;
  enabled: boolean;
  providers: { name: string; base_url: string; model: string; has_key: boolean; configured: boolean }[];
  vision_enabled: boolean;
  note: string;
  corpus: { passages: number; kinds: string[] };
  capabilities: Record<string, boolean>;
  disclaimer: string;
  /** Present once the API reports provider capabilities; absent on older builds. */
  medgemma?: MedGemmaStatus;
};

// --- Labs ----------------------------------------------------------------

export type LabFlag = "normal" | "low" | "high" | "critical-low" | "critical-high";

export type LabFinding = {
  analyte: string;
  name_en: string;
  name_fa: string;
  value: number;
  unit: string;
  reference_low: number | null;
  reference_high: number | null;
  reference_source: string;
  flag: LabFlag;
};

export type LabPattern = {
  id: string;
  severity: "critical" | "major" | "info" | string;
  title_en: string;
  title_fa: string;
  detail_en: string;
  detail_fa: string;
  actions_en: string[];
  actions_fa: string[];
  citations: string[];
};

export type LabResult = {
  findings: LabFinding[];
  critical: LabFinding[];
  abnormal: LabFinding[];
  derived: { name: string; name_fa: string; value: number | null; unit: string; note: string }[];
  patterns: LabPattern[];
  drug_correlations: { analyte: string; drug: string; effect_en: string; effect_fa: string; action: string }[];
  unit_conversions: { analyte: string; supplied: string; used: string }[];
  unknown_analytes: string[];
  recommended_tests: string[];
  summary_en: string;
  summary_fa: string;
  reference_note: string;
  limitations: string[];
  disclaimer: string;
};

export type LabCatalogue = {
  count: number;
  analytes: {
    key: string;
    name_en: string;
    name_fa: string;
    unit: string;
    alt_units: string[];
    reference_low: number | null;
    reference_high: number | null;
  }[];
};

// --- ECG image -----------------------------------------------------------

export type EcgUpload = {
  filename: string;
  sha256: string;
  bytes: number;
  accepted: boolean;
  quality: string;
  interprets_signals: false;
  method: string;
  dimensions?: { width: number; height: number };
  aspect_ratio?: number;
  contrast?: number;
  sharpness?: number;
  pink_grid_ratio?: number;
  grid_calibration: {
    small_square_px: number;
    paper_speed_mm_s: number;
    ms_per_small_square: number;
    mv_per_10mm: number;
    note: string;
  } | null;
  layout_guess?: string;
  leads_visible?: string[];
  problems_en: string[];
  problems_fa: string[];
  reason_en: string;
  reason_fa: string;
  next_steps_en: string[];
  next_steps_fa: string[];
  not_assessed: string[];
  why_not_assessed: string;
  disclaimer: string;
};

// --- knowledge statistics (dashboard charts) -------------------------------

export type Dist = { label: string; count: number };

export type KnowledgeStats = {
  totals: {
    diseases: number;
    drugs: number;
    interactions: number;
    calculators: number;
    procedures: number;
    monographs: number;
    herbal_drugs: number;
  };
  drug_classes: Dist[];
  drug_classes_all: number;
  interaction_severity: Dist[];
  pregnancy_risk: Dist[];
  herbal: number;
  high_alert_drugs: number;
  otc_drugs: number;
  disease_categories: Dist[];
  procedure_categories: Dist[];
  monograph_topics: Dist[];
  source_note: string;
};

/* ---------------------------------------------------------------- knowledge graph */

export type GraphNode = {
  id: string;
  kind: string;
  en: string;
  fa: string;
  slug: string;
  seed_ref: string;
};

export type GraphEvidenceDoc = {
  id: string;
  type: string;
  society: string;
  title_en: string;
  title_fa: string;
  short_en: string;
  short_fa: string;
  journal: string;
  year: number;
  volume: string;
  issue: string;
  pages: string;
  doi: string | null;
  pmid: string | null;
  url: string;
  first_author: string;
  access: string;
  verified_on: string | null;
  topics: string[];
  notes_en: string;
  notes_fa: string;
  has_corrigendum: boolean;
  corrigendum_doi: string | null;
  is_guideline: boolean;
};

export type GraphEdge = {
  source: string;
  target: string;
  kind: string;
  tier: string;
  certainty: string;
  sources: string[];
  reversed: boolean;
  evidence?: GraphEvidenceDoc[];
};

export type GraphStats = {
  version: string;
  review_status: string;
  last_reviewed: string | null;
  nodes: number;
  edges: number;
  node_kinds: Record<string, number>;
  edge_tiers: Record<string, number>;
  edge_certainty: Record<string, number>;
  documents: number;
  documents_with_doi: number;
  documents_with_pmid: number;
  guidelines: number;
  gaps: number;
  avg_out_degree: number;
};

export type GraphSchema = {
  node_kinds: Record<string, { en: string; fa: string }>;
  edge_kinds: Record<string, { en: string; fa: string; inverse?: string }>;
  evidence_tiers: Record<string, { en: string; fa: string; definition: string; definition_fa: string }>;
  certainty_levels: Record<string, { en: string; fa: string; definition: string; definition_fa: string }>;
  version: string;
  review_status: string;
};

export type GraphFocus = {
  focus: GraphNode;
  nodes: GraphNode[];
  edges: GraphEdge[];
  truncated: boolean;
};

export type GraphPathStep = {
  from: GraphNode;
  to: GraphNode;
  relationship_en: string;
  relationship_fa: string;
  tier: string;
  certainty: string;
  reversed: boolean;
  evidence: GraphEvidenceDoc[];
};

export type GraphPathResult = {
  found: boolean;
  start?: GraphNode;
  goal?: GraphNode;
  steps?: GraphPathStep[];
  hops?: number;
  weakest_tier?: string;
  weakest_certainty?: string;
  caveat_en?: string;
  caveat_fa?: string;
  message_en?: string;
  message_fa?: string;
};

export type GraphEvidenceList = {
  count: number;
  documents: GraphEvidenceDoc[];
  gaps: { id: string; en: string; fa: string }[];
  registry_note_en: string;
  registry_note_fa: string;
};

/* ------------------------------------------------- precision cardiology */

export type ObservationInterpretation = {
  position:
    | "not_recorded"
    | "no_reference"
    | "within"
    | "above"
    | "below"
    | "critical_high"
    | "critical_low";
  en: string;
  fa: string;
  reference_flagged?: boolean;
};

export type Observation = {
  id: string;
  kind: string;
  label: string;
  value: number | string | null;
  unit: string;
  recorded_at: string;
  source: string;
  reference_low: number | null;
  reference_high: number | null;
  reference_source: string;
  note: string;
  interpretation: ObservationInterpretation;
};

export type Trend = {
  direction: "rising" | "falling" | "stable" | "insufficient";
  label: { en: string; fa: string };
  n: number;
  first?: Observation;
  last?: Observation;
  absolute_change?: number;
  percent_change?: number;
  reason_en?: string;
  reason_fa?: string;
  threshold_note_en?: string;
  threshold_note_fa?: string;
  not_recorded?: boolean;
  unit: string;
};

export type PrecisionView = {
  patient_id: string;
  observation_count: number;
  kinds_present: string[];
  timeline: { date: string; count: number; kinds: string[]; observations: Observation[] }[];
  trends: Record<string, Trend>;
  critical_values: Observation[];
  coverage: {
    expected: number;
    recorded: number;
    recorded_labels: string[];
    absent_labels: string[];
    statement_en: string;
    statement_fa: string;
  } | null;
  rule: { en: string; fa: string };
  limits: { en: string; fa: string };
};

/* ------------------------------------------- eight-part answer format */

export type AnswerPart = {
  key: string;
  label: { en: string; fa: string };
  purpose: { en: string; fa: string };
  status: "filled" | "partial" | "not_available" | "not_applicable";
  content_en: string;
  content_fa: string;
  reason_en: string;
  reason_fa: string;
};

export type StructuredAnswer = {
  format_version: string;
  parts: { key: string; label: { en: string; fa: string }; purpose_en: string; purpose_fa: string }[];
  sections: AnswerPart[];
  summary: {
    filled: number;
    partial: number;
    not_available: string[];
    note_en: string;
    note_fa: string;
  };
  language: string;
  question: string;
};

// ---------------------------------------------------------------------------
// Orchestrator / chat
//
// These mirror app/routers/orchestrator.py. They are deliberately explicit about
// provenance: `engine`, `steps_ran` and `not_available` are the fields the UI
// needs to avoid implying a capability ran when it did not.
// ---------------------------------------------------------------------------

export type IntentShape = "answer" | "analysis" | "alert" | "document" | "explain";

export interface ChatIntent {
  intent: string;
  intent_label: string;
  intent_label_fa: string;
  shape: IntentShape;
  specialty: string;
  specialty_candidates: { id: string; score: number }[];
  confidence: number;
  matched_terms: string[];
  tool_candidates: string[];
  missing: string[];
  emergency_signal: boolean;
  language: Lang;
  references_attachment: boolean;
  is_followup: boolean;
  understood_en: string;
  understood_fa: string;
}

export interface ChatSafety {
  level: "routine" | "prompt" | "urgent" | "emergency";
  emergency: boolean;
  matched_signals: unknown[];
  recognised_symptoms: string[];
  fired_rules: string[];
  advice_en: string;
  advice_fa: string;
  non_reassurance_en: string;
  non_reassurance_fa: string;
  mandatory_actions: string[];
}

export interface ChatStep {
  kind: string;
  label_en: string;
  label_fa: string;
  tool: string;
  why_en: string;
  why_fa: string;
  ran: boolean;
  ok: boolean;
}

export interface ChatRoute {
  model_id: string;
  model_name: string;
  data_regime: string;
  constrained: boolean;
  deterministic: boolean;
  reason_en: string;
  reason_fa: string;
  rejected: { model: string; why: string }[];
  blocked_en: string;
  blocked_fa: string;
}

export interface ChatComputedEntry {
  result: Record<string, unknown> | null;
  source_en: string;
  source_fa: string;
  limitations_en: string[];
  limitations_fa: string[];
}

export interface ChatCitation {
  n: number;
  doc_id: string;
  kind: string;
  title: string;
  route: string;
  relevance: number;
  snippet: string;
}

export interface ChatNotAvailable {
  capability: string;
  reason_en: string;
  reason_fa: string;
}

export interface ExternalEvidenceRecord {
  source: string;
  identifier: string;
  title: string;
  date: string;
  journal: string;
  authors: string;
  abstract: string;
  doi: string;
  pub_type: string;
  evidence_grade: number;
  evidence_grade_en: string;
  evidence_grade_fa: string;
  full_text_available: boolean;
  full_text_kind: "abstract_only" | "open_access" | "publisher";
  url: string;
}

export interface ChatResponse {
  answer_markdown: string;
  engine: "deterministic" | "llm";
  language: Lang;
  conversation_id: string | null;
  intent: ChatIntent;
  plan: {
    intent: ChatIntent;
    safety: ChatSafety;
    route: ChatRoute;
    specialty: string;
    steps: ChatStep[];
    computed: Record<string, unknown>;
    clarify_en: string;
    clarify_fa: string;
  };
  steps: ChatStep[];
  steps_ran: string[];
  route: ChatRoute;
  computed: Record<string, ChatComputedEntry>;
  citations: ChatCitation[];
  external_evidence: ExternalEvidenceRecord[];
  external_status: {
    failures?: { source: string; reason: string }[];
    note_en?: string;
    note_fa?: string;
  };
  abstained: boolean;
  safety: ChatSafety;
  missing: string[];
  clarify_en: string;
  clarify_fa: string;
  not_available: ChatNotAvailable[];
  /** The disease this turn named, if any. */
  disease?: ChatDiseaseMatch | null;
  /** The seven-section dossier for that disease, or null when none was named. */
  dossier?: ChatDossier | null;
  /** How the dossier was built: which providers were asked and what each step did. */
  dossier_route?: DossierRoute | null;
  model: { provider?: string; model?: string; ok?: boolean; error?: string | null; latency_ms?: number };
  latency_ms: number;
  disclaimer: { en: string; fa: string };
  note_en: string;
  note_fa: string;
}

export interface ChatDiseaseMatch {
  identifier: string;
  name_en: string;
  name_fa: string | null;
  icd10: string | null;
  matched_term: string;
  /** "authored" carries curated content; "alias"/"catalogue" are live-only. */
  source: "authored" | "alias" | "catalogue";
  dossier_error?: string;
}

export interface DossierReason {
  code: string;
  en: string;
  fa: string;
}

export interface DossierSection {
  key:
    | "summary"
    | "epidemiology"
    | "treatment"
    | "histopathology"
    | "laboratory"
    | "special_populations"
    | "images";
  order: number;
  title_fa: string;
  title_en: string;
  icon: string;
  status: "sourced" | "partial" | "not_available";
  sources: string[];
  retrieved_at: string;
  curated: Record<string, unknown>[];
  live: Record<string, unknown>[];
  rows: Record<string, unknown>[];
  images?: Record<string, unknown>[];
  reason?: DossierReason;
  note_en?: string;
  note_fa?: string;
  item_count: number;
}

export interface ChatDossier {
  slug: string;
  name_en: string;
  name_fa: string | null;
  icd10: string | null;
  catalogue_only: boolean;
  live: boolean;
  sections: DossierSection[];
  completeness: {
    sourced: number;
    partial: number;
    not_available: number;
    sections_total: number;
    percent: number;
  };
  gaps: { section: string; title_fa: string; reason: DossierReason | null }[];
  generated_at: string;
  policy_en: string;
  policy_fa: string;
  disclaimer_en: string;
  disclaimer_fa: string;
}

export interface DossierRouteStep {
  n: number;
  key: string;
  ran: boolean;
  detail_en: string;
  detail_fa: string;
  elapsed_ms: number;
}

export interface DossierRoute {
  specialty: string | null;
  steps: DossierRouteStep[];
  steps_ran: string[];
  providers_asked: string[];
  providers_succeeded: string[];
  providers_failed: string[];
  warnings: string[];
}

export type ProviderStatus =
  | "CONNECTED"
  | "AVAILABLE"
  | "REQUIRES_API_KEY"
  | "REQUIRES_SUBSCRIPTION"
  | "WEB_ONLY"
  | "LICENSE_RESTRICTED"
  | "UNAVAILABLE"
  | "ERROR";

export interface Provider {
  id: string;
  name: string;
  layer: string;
  layer_name_en: string;
  layer_name_fa: string;
  status: ProviderStatus;
  sections: string[];
  specialties: string[];
  endpoint: string | null;
  auth: string;
  licence: string;
  commercial_use: string;
  rate_limit: string;
  freshness: string;
  last_sync: string | null;
  error_monitoring: string;
  note_en: string;
  note_fa: string;
  adapter: boolean;
  meta: Record<string, unknown>;
}

export interface ProviderRegistry {
  count: number;
  providers: Provider[];
  summary: {
    total: number;
    verified_on: string | null;
    by_status: Record<string, number>;
    by_layer: Record<string, { name_en: string; name_fa: string; providers: number; connected: number }>;
    sections: string[];
    statuses: string[];
  };
  note_en: string;
  note_fa: string;
}

export interface ProviderCoverage {
  sections: Record<
    string,
    {
      providers_by_status: Record<string, string[]>;
      connected_count: number;
      usable_count: number;
      verdict: "sourced" | "partial" | "not_available";
    }
  >;
  section_order: string[];
  note_en: string;
  note_fa: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  created_at: string;
  updated_at: string;
  message_count: number;
  specialty: string;
  patient_id: string | null;
  language: Lang;
}

export interface ConversationList {
  conversations: ConversationSummary[];
  storage: {
    path: string;
    encrypted_at_rest: boolean;
    ephemeral: boolean;
    note_en: string;
    note_fa: string;
  };
}

export interface OrchestratorCapabilities {
  intents: number;
  specialties: number;
  tools_available: number;
  tools_registered: number;
  capabilities: {
    text_reasoning: boolean;
    image_understanding: boolean;
    audio_transcription: boolean;
  };
  models_available: number;
  models_registered: number;
  not_implemented: { id: string; reason_en: string; reason_fa: string }[];
  note_en: string;
  note_fa: string;
}

// --------------------------------------------------------------- the catalogue
// `depth` is the load-bearing field: "catalogue" means a code and a title and
// nothing else, and the UI must say so rather than imply advice.

export type IcdChapter = {
  num: number;
  roman: string;
  title: string;
  letter: string | null;
  blocks: number;
  codes: number;
  block_list: { code: string; title: string; chapter: string }[];
};

export type IcdCode = {
  code: string;
  title: string;
  /** Persian title from Wikidata, or absent. Never machine-translated. */
  title_fa?: string | null;
  chapter: string;
  block: string | null;
  depth: "curated" | "catalogue";
  curated_slug: string | null;
  curated_name_en: string | null;
  curated_name_fa: string | null;
};

export type IcdCodeDetail = {
  code: string;
  title: string;
  title_fa: string | null;
  /** Where the Persian name came from — a sourced label or a hand-written name. */
  title_fa_source: "wikidata" | "synonym" | "none";
  /** Other Persian names people search with; never substituted for the title. */
  also_known_as_fa: string[];
  chapter: IcdChapter | null;
  block: { code: string; title: string; chapter: string } | null;
  depth: "curated" | "catalogue";
  curated: { slug: string; name_en: string; name_fa: string; href: string } | null;
  note_en: string;
  note_fa: string;
};

export type AtcGroup = {
  atc4: string;
  name: string;
  letter: string;
  substances: number;
};

export type IranBrand = {
  brand_fa: string;
  atc5: string[];
  generic: string[];
  products: number;
  irc: string[];
  forms: string[];
  companies: string[];
};

export type AtcDrug = {
  atc5: string;
  atc4: string;
  atc4_name: string;
  names: string[];
  /** Persian generic name from the Iranian source, or absent. */
  name_fa?: string | null;
  /** How many Iranian trade names are registered for this substance. */
  iran_brands?: number;
  ddd: string | null;
  ddd_unit: string | null;
  route: string | null;
  products: number;
  depth: "curated" | "catalogue";
  curated_slug: string | null;
  curated_name_fa: string | null;
};

export type AtcDrugDetail = AtcDrug & {
  name_fa: string | null;
  iran_brands: IranBrand[];
  iran_brands_note_en: string;
  iran_brands_note_fa: string;
  curated: { slug: string; name_fa: string; href: string } | null;
  ddd_note_en: string;
  ddd_note_fa: string;
  note_en: string;
  note_fa: string;
};

export type CatalogueSummary = {
  diseases: {
    chapters: number;
    blocks: number;
    codes: number;
    persian_titles: number;
    persian_coverage: { catalogue_codes: number; with_persian_title: number; fraction: number };
    curated_records: number;
    curated_linked_to_catalogue: number;
    source: { title: string; licence: string; via: string };
  };
  drugs: {
    substances: number;
    groups: number;
    with_ddd: number;
    iran_brands: {
      populated: boolean;
      brands_listed: number;
      atc5_covered: number;
      coverage: { note_en: string; note_fa: string; generics_mapped_to_atc: number; generics_in_source: number };
      source: { title: string; via: string; licence: string };
    };
    curated_records: number;
    source: { title: string; version: string; licence: string; via: string };
  };
  depth_note_en: string;
  depth_note_fa: string;
};
