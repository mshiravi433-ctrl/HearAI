"""Pydantic request/response schemas for the public API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

Lang = Literal["en", "fa"]


class HealthResponse(BaseModel):
    status: str
    version: str
    environment: str
    knowledge_base: dict[str, int]


class DiseaseSummary(BaseModel):
    slug: str
    name: str
    category: str
    icd10: str | None = None
    summary: str


class DiseaseDetail(DiseaseSummary):
    symptoms: list[str]
    red_flags: list[str]
    diagnostics: list[dict[str, Any]]
    treatment: list[dict[str, Any]]
    guidelines: list[dict[str, Any]]
    related_drugs: list[str]
    pearls: list[str]
    prognosis: str = ""


class DrugSummary(BaseModel):
    slug: str
    name: str
    drug_class: str
    high_alert: bool = False


class DrugDetail(DrugSummary):
    brand_names: list[str]
    mechanism: str
    indications: list[str]
    contraindications: list[str]
    adult_dosage: str
    pediatric_dosage: str = ""
    renal_adjustment: str = ""
    hepatic_adjustment: str = ""
    adverse_effects: list[str]
    pregnancy: str = ""
    monitoring: list[str]
    toxicity: str = ""
    overdose: str = ""


class InteractionCheckRequest(BaseModel):
    drugs: list[str] = Field(min_length=1, max_length=25)


class TriageRequest(BaseModel):
    symptoms: list[str] = Field(min_length=1, max_length=40)
    age: int | None = Field(default=None, ge=0, le=120)
    conditions: list[str] = Field(default_factory=list)


class DiagnosisRequest(BaseModel):
    symptoms: list[str] = Field(min_length=1, max_length=40)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female"] | None = None
    risk_factors: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    duration_days: int | None = Field(default=None, ge=0, le=3650)


class ECGRequest(BaseModel):
    heart_rate: float | None = Field(default=None, ge=20, le=300)
    pr_ms: float | None = Field(default=None, ge=40, le=400)
    qrs_ms: float | None = Field(default=None, ge=40, le=250)
    qt_ms: float | None = Field(default=None, ge=150, le=700)
    sex: Literal["male", "female"] = "male"
    rhythm: str | None = None
    irregular_rr: bool = False
    axis: str | None = None
    st_deviation_mm: float | None = None
    t_inversion: bool = False
    quality: float | None = Field(default=None, ge=0, le=1)
    waveform: str | None = None
    file: str | None = None


class AgentRequest(BaseModel):
    task: Literal[
        "diagnosis", "symptoms", "ecg", "drugs", "interactions", "risk", "emergency", "education", "general"
    ] = "general"
    symptoms: list[str] = Field(default_factory=list)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female"] | None = None
    risk_factors: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    duration_days: int | None = None
    conditions: list[str] = Field(default_factory=list)
    drugs: list[str] = Field(default_factory=list)
    ecg: ECGRequest | None = None
    calculator: str | None = None
    inputs: dict[str, Any] = Field(default_factory=dict)
    diseases: list[str] = Field(default_factory=list)
    labs: dict[str, float] = Field(default_factory=dict)
    topic: str | None = None


class PatientBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    age: int = Field(ge=0, le=120)
    sex: Literal["male", "female"]
    conditions: list[str] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    notes: str = ""


class PatientCreate(PatientBase):
    pass


class PatientOut(PatientBase):
    id: str
    created_at: str
    updated_at: str


class ReportRequest(BaseModel):
    patient_id: str | None = None
    lang: Lang = "fa"
    title: str = "CardioAI Clinical Report"
    sections: list[dict[str, Any]] = Field(default_factory=list)
    orchestrator_result: dict[str, Any] | None = None
