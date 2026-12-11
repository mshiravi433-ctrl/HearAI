/**
 * Typed API client.
 *
 * All calls use relative URLs (`/api/v1/...`) and are proxied by the Next.js
 * rewrite to the FastAPI service. This keeps the browser from ever needing to
 * know where the backend lives — required for the sandbox preview host and for
 * any deployment behind a reverse proxy.
 */

import type {
  Observation,
  PrecisionView,
  StructuredAnswer,
  AiStatus,
  BrainAnswer,
  EcgUpload,
  KnowledgeStats,
  LabCatalogue,
  LabResult,
  AgentResult,
  PrescriptionDraft,
  CalcResult,
  Disease,
  DiseaseDetail,
  DifferentialResult,
  DrugDetail,
  DrugSummary,
  ECGAnalysis,
  Lang,
  Patient,
  TriageResult,
  GraphStats,
  GraphSchema,
  GraphFocus,
  GraphNode,
  GraphPathResult,
  GraphEvidenceList,
  ChatResponse,
  ConversationList,
  ConversationSummary,
  OrchestratorCapabilities,
  CatalogueSummary,
  IcdChapter,
  IcdCode,
  IcdCodeDetail,
  AtcGroup,
  AtcDrug,
  AtcDrugDetail,
} from "./types";

export const API_BASE = "/api/v1";

export class ApiError extends Error {
  status: number;
  detail: unknown;
  constructor(message: string, status: number, detail: unknown) {
    super(message);
    this.status = status;
    this.detail = detail;
  }
}

/** Build an ApiError from a failed fetch, sharing the logic in `request`. */
async function toApiError(res: Response): Promise<ApiError> {
  let detail: unknown = null;
  try {
    detail = await res.json();
  } catch {
    detail = await res.text().catch(() => null);
  }
  return new ApiError(`API ${res.status}`, res.status, detail);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    let detail: unknown = null;
    try {
      detail = await res.json();
    } catch {
      detail = await res.text().catch(() => null);
    }
    throw new ApiError(`API ${res.status} on ${path}`, res.status, detail);
  }
  return (await res.json()) as T;
}

export const api = {
  health: () =>
    request<{ status: string; version: string; environment: string; knowledge_base: Record<string, number> }>(
      "/health",
    ),

  diseases: (lang: Lang = "en", q?: string) => {
    const params = new URLSearchParams({ lang });
    if (q) params.set("q", q);
    return request<{ count: number; categories: string[]; items: Disease[] }>(`/diseases?${params}`);
  },

  disease: (slug: string, lang: Lang = "en") =>
    request<DiseaseDetail>(`/diseases/${slug}?lang=${lang}`),

  drugs: (lang: Lang = "en", q?: string, drugClass?: string) => {
    const params = new URLSearchParams({ lang });
    if (q) params.set("q", q);
    if (drugClass) params.set("drug_class", drugClass);
    return request<{ count: number; classes: string[]; items: DrugSummary[] }>(`/drugs?${params}`);
  },

  drug: (slug: string, lang: Lang = "en") => request<DrugDetail>(`/drugs/${slug}?lang=${lang}`),

  // ---------------------------------------------------------------- catalogue
  // The index that answers "does medicine contain X", across all of ICD-10 and
  // ATC. Separate from the curated endpoints because the answers are different
  // in kind: these carry `depth`, and depth is the whole point.
  catalogue: () => request<CatalogueSummary>("/catalogue"),

  icd10Chapters: () =>
    request<{ chapters: IcdChapter[]; total_codes: number }>("/catalogue/icd10/chapters"),

  icd10Codes: (opts: { q?: string; chapter?: string; block?: string; limit?: number; offset?: number } = {}) => {
    const params = new URLSearchParams();
    if (opts.q) params.set("q", opts.q);
    if (opts.chapter) params.set("chapter", opts.chapter);
    if (opts.block) params.set("block", opts.block);
    params.set("limit", String(opts.limit ?? 50));
    params.set("offset", String(opts.offset ?? 0));
    return request<{ items: IcdCode[]; total: number; returned: number; offset: number }>(
      `/catalogue/icd10/codes?${params}`,
    );
  },

  icd10Code: (code: string) => request<IcdCodeDetail>(`/catalogue/icd10/codes/${encodeURIComponent(code)}`),

  atcGroups: () =>
    request<{ groups: AtcGroup[]; total: number }>("/catalogue/atc/groups"),

  atcDrugs: (opts: { q?: string; group?: string; letter?: string; limit?: number; offset?: number } = {}) => {
    const params = new URLSearchParams();
    if (opts.q) params.set("q", opts.q);
    if (opts.group) params.set("group", opts.group);
    if (opts.letter) params.set("letter", opts.letter);
    params.set("limit", String(opts.limit ?? 50));
    params.set("offset", String(opts.offset ?? 0));
    return request<{ items: AtcDrug[]; total: number; returned: number; offset: number }>(
      `/catalogue/atc/drugs?${params}`,
    );
  },

  atcDrug: (code: string) => request<AtcDrugDetail>(`/catalogue/atc/drugs/${encodeURIComponent(code)}`),

  checkInteractions: (drugs: string[]) =>
    request<{
      checked_drugs: string[];
      unknown_slugs: string[];
      interactions: {
        id: string;
        drug_a: string;
        drug_b: string;
        severity: string;
        mechanism_en: string;
        mechanism_fa: string;
        management_en: string;
        management_fa: string;
      }[];
      counts: Record<string, number>;
      max_severity: string | null;
      summary_en: string;
      summary_fa: string;
      coverage_note: string;
    }>("/interactions/check", { method: "POST", body: JSON.stringify({ drugs, lang: "en" }) }),

  calculator: (key: string, inputs: Record<string, unknown>) =>
    request<CalcResult>(`/calculators/${key}`, { method: "POST", body: JSON.stringify(inputs) }),

  calculators: () => request<{ count: number; items: Record<string, unknown>[] }>("/calculators"),

  triage: (symptoms: string[], age?: number) =>
    request<TriageResult>("/triage", {
      method: "POST",
      body: JSON.stringify({ symptoms, age: age ?? null, conditions: [] }),
    }),

  differential: (payload: {
    symptoms: string[];
    age?: number | null;
    sex?: "male" | "female" | null;
    risk_factors?: string[];
    red_flags?: string[];
    duration_days?: number | null;
  }) =>
    request<DifferentialResult>("/diagnosis/differential", {
      method: "POST",
      body: JSON.stringify({
        symptoms: payload.symptoms,
        age: payload.age ?? null,
        sex: payload.sex ?? null,
        risk_factors: payload.risk_factors ?? [],
        red_flags: payload.red_flags ?? [],
        duration_days: payload.duration_days ?? null,
      }),
    }),

  ecg: (payload: Record<string, unknown>) =>
    request<ECGAnalysis>("/ecg/analyse", { method: "POST", body: JSON.stringify(payload) }),

  consult: (payload: Record<string, unknown>) =>
    request<AgentResult>("/agents/consult", { method: "POST", body: JSON.stringify(payload) }),

  agents: () =>
    request<{ agents: { name: string; role: string }[]; engine: string; llm_used: boolean; note: string }>(
      "/agents",
    ),

  procedures: (lang: Lang = "en", q?: string, category?: string) => {
    const params = new URLSearchParams({ lang });
    if (q) params.set("q", q);
    if (category) params.set("category", category);
    return request<{
      count: number;
      categories: string[];
      items: {
        slug: string; name: string; name_en: string; name_fa: string;
        category: string; icd9: string | null; cpt: string | null;
        summary: string; duration_min: number | null; hospital_days: number | null;
        anesthesia: string | null;
      }[];
    }>(`/procedures?${params}`);
  },

  procedure: (slug: string, lang: Lang = "en") =>
    request<{
      slug: string; name: string; name_en: string; name_fa: string;
      category: string; icd9: string | null; cpt: string | null;
      summary: string; indications: string[]; contraindications: string[];
      approach: string; anesthesia: string | null;
      duration_min: number | null; hospital_days: number | null;
      risk: string; complications: string[]; followup: string;
      related_drugs: { slug: string; name: string }[];
      related_diseases: { slug: string; name: string }[];
      guidelines: { source: string; year: number; ref?: string }[];
      pearls: string[]; disclaimer: string;
    }>(`/procedures/${slug}?lang=${lang}`),

  monographs: (lang: Lang = "en", topic?: string) => {
    const params = new URLSearchParams({ lang });
    if (topic) params.set("topic", topic);
    return request<{
      count: number;
      topics: string[];
      items: {
        slug: string; title: string; topic: string; level: string | null;
        read_minutes: number | null; sections: number; summary: string;
      }[];
    }>(`/monographs?${params}`);
  },

  monograph: (slug: string, lang: Lang = "en") =>
    request<{
      slug: string; title: string; topic: string; level: string | null;
      read_minutes: number | null; summary: string; objectives: string[];
      sections: { heading: string; body: string; bullets: string[] }[];
      key_points: string[];
      exam_questions: { q_en: string; q_fa: string; a_en: string; a_fa: string }[];
      references: { source: string; year: number }[];
      disclaimer: string;
    }>(`/monographs/${slug}?lang=${lang}`),

  analyse: (payload: Record<string, unknown>) =>
    request<{
      engine: string; status: string; overall_severity?: string;
      urgencies?: { source: string; level: string; explanation_en: string; explanation_fa: string; rules: string[] }[];
      findings?: {
        rule_id: string; severity: string; domain: string;
        title_en: string; title_fa: string; detail_en: string; detail_fa: string;
        evidence?: string;
      }[];
      cross_signals?: {
        rule_id: string; severity: string; domain: string;
        title_en: string; title_fa: string; detail_en: string; detail_fa: string;
      }[];
      medication_issues?: {
        requested: string[];
        unknown_drugs: string[];
        ddi: {
          interactions: {
            id: string; drug_a: string; drug_b: string; severity: string;
            mechanism_en: string; mechanism_fa: string;
            management_en: string; management_fa: string;
          }[];
          max_severity: string | null;
          counts: Record<string, number>;
        } | null;
      };
      differential?: DifferentialResult | null;
      data_gaps?: string[];
      next_steps_en?: string[]; next_steps_fa?: string[];
      limitations_en?: string; limitations_fa?: string;
      message_en?: string; message_fa?: string;
    }>("/analyse", { method: "POST", body: JSON.stringify(payload) }),

  prescription: (payload: {
    drugs: string[];
    indication: string;
    age?: number;
    sex?: "male" | "female";
    weight_kg?: number;
    egfr?: number;
    pregnant?: boolean;
    allergies?: string[];
    lang?: Lang;
  }) => request<PrescriptionDraft>("/prescription", { method: "POST", body: JSON.stringify(payload) }),

  // --- statistics ----------------------------------------------------------
  stats: () => request<KnowledgeStats>("/stats"),

  // --- medical brain -------------------------------------------------------
  ask: (question: string, lang: Lang = "en") =>
    request<BrainAnswer>("/ai/ask", {
      method: "POST",
      body: JSON.stringify({ question, lang }),
    }),
  aiStatus: () => request<AiStatus>("/ai/status"),
  // Asks the configured provider one cheap question. Returns `ok:false` with a
  // reason rather than throwing, because an unreachable provider is a finding.
  aiVerify: () => request<{
    attempted: boolean;
    ok: boolean;
    served_model: string;
    latency_ms: number;
    detail_en: string;
    detail_fa: string;
    does_not_prove_en: string;
    does_not_prove_fa: string;
  }>("/ai/verify", { method: "POST" }),
  search: (query: string, lang: Lang = "en", topK = 8) =>
    request<{ query: string; count: number; hits: unknown[]; abstained: boolean }>(
      "/ai/search",
      { method: "POST", body: JSON.stringify({ query, lang, top_k: topK }) },
    ),

  // --- labs ----------------------------------------------------------------
  labCatalogue: () => request<LabCatalogue>("/labs/catalogue"),
  labs: (payload: {
    results: Record<string, number>;
    units?: Record<string, string>;
    age?: number;
    sex?: "male" | "female";
    drugs?: string[];
    lang?: Lang;
  }) =>
    request<LabResult>("/labs/interpret", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  async labExtract(file: File): Promise<{
    method: string;
    needs_ocr: boolean;
    extracted: Record<string, number>;
    count: number;
    note_en: string;
    note_fa: string;
    reason_en?: string;
    reason_fa?: string;
    privacy: string;
  }> {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/labs/extract`, { method: "POST", body: form });
    if (!res.ok) throw await toApiError(res);
    return res.json();
  },

  // --- ECG image -----------------------------------------------------------
  async ecgUpload(file: File): Promise<EcgUpload> {
    const form = new FormData();
    form.append("file", file);
    const res = await fetch(`${API_BASE}/ecg/upload`, { method: "POST", body: form });
    if (!res.ok) throw await toApiError(res);
    return res.json();
  },

  patients: () => request<Patient[]>("/patients"),

  createPatient: (payload: Omit<Patient, "id" | "created_at" | "updated_at">) =>
    request<Patient>("/patients", { method: "POST", body: JSON.stringify(payload) }),

  patient: (id: string) => request<Patient>(`/patients/${id}`),

  deletePatient: (id: string) => request<void>(`/patients/${id}`, { method: "DELETE" }),

  observations: (id: string) =>
    request<{ patient_id: string; count: number; observations: Observation[] }>(
      `/patients/${id}/observations`,
    ),

  addObservations: (id: string, observations: Record<string, unknown>[]) =>
    request<{ patient_id: string; added: number }>(`/patients/${id}/observations`, {
      method: "POST",
      body: JSON.stringify({ observations }),
    }),

  precisionView: (id: string, expected: string[] = []) =>
    request<PrecisionView>(
      `/patients/${id}/precision${expected.length ? `?expected=${encodeURIComponent(expected.join(","))}` : ""}`,
    ),

  // --- knowledge graph -----------------------------------------------------
  graphStats: () => request<GraphStats>("/graph/stats"),

  reasoningTrace: (body: Record<string, unknown>) =>
    request<{ stages: unknown[]; [key: string]: unknown }>("/reasoning/trace", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  reasoningStages: () => request<{ order: unknown[] }>("/reasoning/stages"),

  researchPico: (question: string) =>
    request<Record<string, any>>("/research/pico", {
      method: "POST",
      body: JSON.stringify({ question }),
    }),
  researchDesigns: (q: string) =>
    request<Record<string, any>>(`/research/designs?q=${encodeURIComponent(q)}`),
  researchChecklist: (design?: string) =>
    request<Record<string, any>>(`/research/checklist${design ? `?design=${design}` : ""}`),
  researchCapabilities: () => request<Record<string, any>>("/research/capabilities"),

  governanceReport: () => request<Record<string, unknown>>("/governance/report"),

  cases: () => request<{ summary: Record<string, unknown>; cases: unknown[] }>("/cases"),

  casesGet: (id: string) => request<Record<string, unknown>>(`/cases/${id}`),

  caseLabels: () => request<Record<string, unknown>>("/cases/meta/labels"),

  simulationScenarios: () => request<Record<string, unknown>>("/simulation/scenarios"),

  simulationScenario: (slug: string) =>
    request<Record<string, unknown>>(`/simulation/scenarios/${slug}`),

  simulationExplore: (slug: string, withhold: string[]) =>
    request<Record<string, unknown>>(
      `/simulation/scenarios/${slug}/explore?${withhold
        .map((id) => `withhold=${encodeURIComponent(id)}`)
        .join("&")}`,
    ),

  compareDrugs: (a: string, b: string) =>
    request<Record<string, unknown>>(
      `/pharmacology/compare?a=${encodeURIComponent(a)}&b=${encodeURIComponent(b)}`,
    ),

  drugClasses: () => request<{ classes: unknown[]; total_classes: number }>("/pharmacology/classes"),

  structuredAnswer: (question: string, lang: Lang = "fa") =>
    request<{ structured: StructuredAnswer; citations: unknown[] }>("/ai/answer", {
      method: "POST",
      body: JSON.stringify({ question, lang }),
    }),

  answerFormat: () => request<{ parts: unknown[] }>("/ai/format"),

  interopCapability: () => request<Record<string, unknown>>("/interop/capability"),

  fhirCondition: (slug: string) => request<Record<string, unknown>>(`/interop/fhir/Condition/${slug}`),

  prognosisModels: () => request<Record<string, unknown>>("/prognosis/models"),

  validationReport: () => request<Record<string, unknown>>("/validation/report"),

  validationClaims: () => request<{ claims: unknown[] }>("/validation/claims"),

  unifiedSearch: (q: string, limit = 40) =>
    request<{
      total: number;
      groups: {
        collection: string;
        label: { en: string; fa: string };
        items: {
          id: string;
          title_en: string;
          title_fa: string;
          subtitle_en: string;
          href: string;
        }[];
      }[];
      note_en: string;
      note_fa: string;
    }>(`/search?q=${encodeURIComponent(q)}&limit=${limit}`),

  graphComparisons: () =>
    request<{ summary: Record<string, unknown>; comparisons: unknown[] }>(
      "/graph/guidelines/compare",
    ),

  graphSchema: () => request<GraphSchema>("/graph/schema"),

  graphNodes: (params: { kind?: string; q?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.kind) qs.set("kind", params.kind);
    if (params.q) qs.set("q", params.q);
    if (params.limit) qs.set("limit", String(params.limit));
    const suffix = qs.toString() ? `?${qs}` : "";
    return request<{ count: number; nodes: GraphNode[] }>(`/graph/nodes${suffix}`);
  },

  graphNode: (id: string) =>
    request<{
      node: GraphNode;
      outgoing: import("./types").GraphEdge[];
      incoming: import("./types").GraphEdge[];
      edge_count: number;
    }>(`/graph/nodes/${encodeURIComponent(id)}`),

  graphFocus: (id: string, depth = 1) =>
    request<GraphFocus>(`/graph/focus/${encodeURIComponent(id)}?depth=${depth}`),

  graphPath: (start: string, goal: string, opts: { maxHops?: number; mode?: "mechanism" | "shortest" } = {}) => {
    const qs = new URLSearchParams({ start, goal });
    qs.set("max_hops", String(opts.maxHops ?? 5));
    qs.set("mode", opts.mode ?? "mechanism");
    return request<GraphPathResult>(`/graph/path?${qs}`);
  },

  graphEvidence: (params: { q?: string; topic?: string } = {}) => {
    const qs = new URLSearchParams();
    if (params.q) qs.set("q", params.q);
    if (params.topic) qs.set("topic", params.topic);
    const suffix = qs.toString() ? `?${qs}` : "";
    return request<GraphEvidenceList>(`/graph/evidence${suffix}`);
  },

  graphDownstream: (id: string, depth = 2) =>
    request<{ node: string; depth: number; results: { node: GraphNode; distance: number }[] }>(
      `/graph/downstream/${encodeURIComponent(id)}?depth=${depth}`,
    ),

  graphUpstream: (id: string, depth = 2) =>
    request<{ node: string; depth: number; results: { node: GraphNode; distance: number }[] }>(
      `/graph/upstream/${encodeURIComponent(id)}?depth=${depth}`,
    ),

  async reportPdf(payload: {
    patient_id?: string;
    lang: Lang;
    title: string;
    sections: { title: string; content: string }[];
  }): Promise<Blob> {
    const res = await fetch(`${API_BASE}/reports/pdf`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new ApiError(`Report generation failed (${res.status})`, res.status, null);
    return res.blob();
  },
};

// ---------------------------------------------------------------------------
// Chat / orchestrator
// ---------------------------------------------------------------------------

export const chatApi = {
  send: (payload: {
    message: string;
    conversation_id?: string | null;
    language?: Lang;
    patient_id?: string | null;
    patient_context?: Record<string, unknown> | null;
    persist?: boolean;
  }) => request<ChatResponse>("/chat", {
    method: "POST",
    body: JSON.stringify(payload),
  }),

  conversations: () => request<ConversationList>("/chat/conversations"),

  conversation: (id: string) =>
    request<{ id: string; title: string; messages: Record<string, unknown>[] }>(
      `/chat/conversations/${encodeURIComponent(id)}`,
    ),

  search: (q: string) =>
    request<{ query: string; results: (ConversationSummary & { snippet?: string })[] }>(
      `/chat/search?q=${encodeURIComponent(q)}`,
    ),

  remove: (id: string) =>
    request<{ deleted: string; messages_deleted: number }>(
      `/chat/conversations/${encodeURIComponent(id)}`,
      { method: "DELETE" },
    ),

  feedback: (payload: {
    conversation_id?: string | null;
    rating: "helpful" | "not_helpful" | "unsafe" | "wrong";
    intent?: string;
    specialty?: string;
    engine?: string;
    comment?: string;
  }) => request<Record<string, unknown>>("/chat/feedback", {
    method: "POST",
    body: JSON.stringify(payload),
  }),

  capabilities: () => request<OrchestratorCapabilities>("/orchestrator/capabilities"),

  status: () => request<Record<string, unknown>>("/orchestrator/status"),
};
