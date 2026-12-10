/**
 * Typed API client.
 *
 * All calls use relative URLs (`/api/v1/...`) and are proxied by the Next.js
 * rewrite to the FastAPI service. This keeps the browser from ever needing to
 * know where the backend lives — required for the sandbox preview host and for
 * any deployment behind a reverse proxy.
 */

import type {
  AgentResult,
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

  patients: () => request<Patient[]>("/patients"),

  createPatient: (payload: Omit<Patient, "id" | "created_at" | "updated_at">) =>
    request<Patient>("/patients", { method: "POST", body: JSON.stringify(payload) }),

  deletePatient: (id: string) => request<void>(`/patients/${id}`, { method: "DELETE" }),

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
