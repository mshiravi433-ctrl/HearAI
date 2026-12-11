/**
 * Dermatology API client.
 *
 * Same contract as `lib/api.ts`: relative URLs, proxied by the Next.js rewrite,
 * so the browser never needs to know where FastAPI lives.
 *
 * The types here mirror the server responses exactly, including the fields that
 * exist to record *absence* — `not_covered`, `partial_coverage`, `ok: false`.
 * Those are not error states to be smoothed over in the UI; they are the content.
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
// Types
// --------------------------------------------------------------------------- //

export type DermConditionSummary = {
  slug: string;
  name_en: string;
  name_fa: string | null;
  icd10: string | null;
  category: string;
  has_deep_dive: boolean;
  epidemiology_claims: number;
  histopathology_rows: number;
  declared_gaps: number;
  own_images: number;
  image_status: "own" | "borrowed_or_none";
};

export type SourcedRow = {
  line_en?: string;
  line_fa?: string;
  detail_en?: string;
  detail_fa?: string;
  claim_en?: string;
  claim_fa?: string;
  stage_en?: string;
  stage_fa?: string;
  findings_en?: string;
  findings_fa?: string;
  test_en?: string;
  test_fa?: string;
  role_en?: string;
  role_fa?: string;
  source: string | null;
  source_url: string | null;
  year?: number;
  verified?: boolean;
  caveat_en?: string;
  caveat_fa?: string;
};

export type DermTreatment = {
  slug: string;
  groups: Record<string, SourcedRow[]>;
  coverage: Record<string, number>;
  not_covered: string[];
  duration: { text_en: string; text_fa: string; source: string } | null;
  evidence_policy_en: string;
  evidence_policy_fa: string;
};

export type PopulationRow = {
  population: string;
  label: string;
  status: "label_addressed" | "kb_only" | "no_data" | "not_addressed";
  detail_en: string;
  detail_fa: string;
  source_section: string | null;
};

export type DermDossier = {
  slug: string;
  found_in_kb: boolean;
  kb: Record<string, unknown> | null;
  label: {
    available: boolean;
    source?: string;
    effective_time?: string | null;
    set_id?: string | null;
    error_en?: string;
    error_fa?: string;
  };
  population_dosing: PopulationRow[];
  administration: Record<string, unknown>;
  conflicts: { field: string; kb: string; label: string; resolution_en: string }[];
  iran: {
    available: boolean;
    brands: string[];
    registry_reachable: boolean;
    note_en?: string;
    note_fa?: string;
  };
};

export type SourceRecord = {
  id: string;
  kind: string;
  jurisdiction: string;
  url: string;
  endpoint?: string | null;
  status: string;
  tested: string | null;
  gives_en: string;
  gives_fa: string;
  licence: string;
  priority: number;
  caveats_en: string;
  caveats_fa: string;
};

export type SourcesPayload = {
  version: string;
  verified_on: string;
  status_legend: Record<string, string>;
  counts: Record<string, number>;
  by_status: Record<string, string[]>;
  sources: SourceRecord[];
  summary_en: string;
  summary_fa: string;
};

export type CaseDifferential = {
  slug: string;
  name_en: string;
  name_fa: string | null;
  score: number;
  support: { feature: string; weight: number; rationale_en: string; rationale_fa: string }[];
  against: { feature: string; weight: number; rationale_en: string; rationale_fa: string }[];
  relative_support: string;
  confidence: string;
};

export type FitAssessment = {
  assessment: "no_candidates" | "poor_fit" | "plausible_fit";
  en: string;
  fa: string;
  best_score: number;
  best_slug: string | null;
  channels_fired?: number;
  channels_present?: number;
};

export type CaseResult = {
  case: Record<string, unknown>;
  differential: CaseDifferential[];
  /** Whether this case fits any of the eight conditions the engine knows. */
  fits_knowledge_base: FitAssessment;
  missing_information: { en: string; fa: string; why_en: string; why_fa: string }[];
  red_flags: { flag: string; message_en: string; message_fa: string; action_en: string; action_fa: string }[];
  interactions: {
    checked: boolean;
    max_severity?: string | null;
    interactions?: Record<string, unknown>[];
    drugs_without_any_curated_pair?: string[];
    partial_coverage?: boolean;
    coverage_note_en?: string;
    error?: string;
  };
  interaction_caveat_en: string | null;
  interaction_caveat_fa: string | null;
  recommended_next_steps: { step_en: string; step_fa: string; because_en: string; because_fa: string }[];
  calibration: "none";
  disclaimer_en: string;
  disclaimer_fa: string;
};

export type ResearchPayload = {
  query: string;
  ok: boolean;
  papers: {
    pmid?: string;
    doi?: string;
    title: string;
    journal?: string;
    year?: number | string;
    authors?: string;
    abstract?: string;
    open_access?: boolean;
  }[];
  limitations_en: string;
  limitations_fa: string;
  error_en?: string;
  error_fa?: string;
};

// --------------------------------------------------------------------------- //
// Calls
// --------------------------------------------------------------------------- //


// --------------------------------------------------------------------------- //
// The seven-section disease dossier
// --------------------------------------------------------------------------- //

/** A section that is empty always carries one of these. Never a bare null. */
export type DossierReason = { code: string; en: string; fa: string };

export type DossierSectionStatus = "sourced" | "partial" | "not_available";

export type DossierSection = {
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
  status: DossierSectionStatus;
  sources: string[];
  retrieved_at: string;
  /** Authored, verified rows from the seed files. */
  curated: Record<string, unknown>[];
  /** Rows fetched during this request. Always carries a live timestamp. */
  live: Record<string, unknown>[];
  rows: Record<string, unknown>[];
  images?: Record<string, unknown>[];
  reason?: DossierReason;
  note_en?: string;
  note_fa?: string;
  item_count: number;
};

export type DossierGap = {
  section: string;
  title_fa: string;
  reason: DossierReason | null;
};

export type Dossier = {
  slug: string;
  name_en: string;
  name_fa: string | null;
  icd10: string | null;
  /** True when this disease has no authored profile; its sections are live-only. */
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
  gaps: DossierGap[];
  generated_at: string;
  policy_en: string;
  policy_fa: string;
  disclaimer_en: string;
  disclaimer_fa: string;
};

export type DossierContract = {
  count: number;
  sections: { key: string; order: number; title_fa: string; title_en: string; icon: string }[];
  reasons: DossierReason[];
  note_en: string;
  note_fa: string;
};

export type DossierSearchHit = {
  code: string;
  title: string;
  title_fa: string | null;
  chapter: string | null;
  has_authored_profile: boolean;
};

export const dermApi = {
  conditions: () => get<{ count: number; items: DermConditionSummary[] }>("/diseases"),

  condition: (slug: string) =>
    get<{
      slug: string;
      record: Record<string, unknown>;
      deep: Record<string, unknown> | null;
      images: SourcedRow[];
      provenance: { deep_version: string; note_en: string; note_fa: string };
    }>(`/diseases/${encodeURIComponent(slug)}`),

  treatment: (slug: string) => get<DermTreatment>(`/treatment/${encodeURIComponent(slug)}`),

  formulary: () =>
    get<{ count: number; items: { slug: string; generic_name: string; name_fa: string | null; class: string; high_alert: boolean; iran_brands: number }[] }>(
      "/drugs",
    ),

  dossier: (slug: string, live = true) =>
    get<DermDossier>(`/drugs/${encodeURIComponent(slug)}?live=${live}`),

  dosingMatrix: (slug: string, live = true) =>
    get<{ slug: string; rows: PopulationRow[]; policy_en: string; policy_fa: string }>(
      `/drugs/${encodeURIComponent(slug)}/dosing-matrix?live=${live}`,
    ),

  sources: () => get<SourcesPayload>("/sources"),

  probe: (only?: string) =>
    get<{ checked: number; reachable: number; results: Record<string, unknown>[]; note_en: string; note_fa: string }>(
      `/sources/probe${only ? `?only=${encodeURIComponent(only)}` : ""}`,
    ),

  research: (q: string, pageSize = 10) =>
    get<ResearchPayload>(`/research?q=${encodeURIComponent(q)}&page_size=${pageSize}`),

  trials: (condition: string, pageSize = 10) =>
    get<{
      condition: string;
      ok: boolean;
      trials: { nct_id: string; title: string; phase?: string; status?: string; start_date?: string }[];
      warning_en: string;
      warning_fa: string;
    }>(`/trials?condition=${encodeURIComponent(condition)}&page_size=${pageSize}`),

  solve: (payload: Record<string, unknown>) =>
    get<CaseResult>("/case", { method: "POST", body: JSON.stringify(payload) }),

  caseSchema: () => get<Record<string, unknown>>("/case/schema"),
  // --- the seven-section dossier ------------------------------------------ //

  dossierSections: () => get<DossierContract>("/dossier/sections"),

  diseaseDossier: (identifier: string, live = true) =>
    get<Dossier>(`/dossier/${encodeURIComponent(identifier)}?live=${live}`),

  dossierSearch: (query: string, limit = 12) =>
    get<{
      query: string;
      count: number;
      items: DossierSearchHit[];
      persian_coverage: { codes: number; with_persian_title: number; fraction: number };
      note_en: string;
      note_fa: string;
    }>(`/dossier/search/${encodeURIComponent(query)}?limit=${limit}`),

};
