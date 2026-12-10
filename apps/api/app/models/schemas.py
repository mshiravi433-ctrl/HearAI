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


class VitalsInput(BaseModel):
    sbp: float | None = Field(default=None, ge=40, le=300)
    dbp: float | None = Field(default=None, ge=20, le=200)
    heart_rate: float | None = Field(default=None, ge=20, le=300)
    spo2: float | None = Field(default=None, ge=40, le=100)
    temperature_c: float | None = Field(default=None, ge=30, le=45)
    respiratory_rate: float | None = Field(default=None, ge=4, le=80)


class AnalyzeRequest(BaseModel):
    """One request can carry every signal the analyser can fuse."""

    symptoms: list[str] = Field(default_factory=list, max_length=40)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female"] | None = None
    risk_factors: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    duration_days: int | None = Field(default=None, ge=0, le=3650)
    vitals: VitalsInput | None = None
    labs: dict[str, float] = Field(default_factory=dict)
    ecg: ECGRequest | None = None
    drugs: list[str] = Field(default_factory=list)
    lang: Literal["en", "fa"] = "en"


class PrescriptionRequest(BaseModel):
    """Precision prescription draft request (نسخه دقیق)."""

    drugs: list[str] = Field(min_length=1, max_length=20)
    indication: str = Field(min_length=2, max_length=300)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female"] | None = None
    weight_kg: float | None = Field(default=None, ge=1, le=400)
    egfr: float | None = Field(default=None, ge=1, le=200)
    pregnant: bool = False
    allergies: list[str] = Field(default_factory=list, max_length=20)
    current_drugs: list[str] = Field(default_factory=list, max_length=30)
    lang: Literal["en", "fa"] = "en"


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


class ReasoningRequest(BaseModel):
    """Input to the structured reasoning pipeline.

    Every field except `symptoms` is optional, and the pipeline reports which of
    them are absent rather than filling them in. A score computed from a
    guessed age is more dangerous than no score.
    """

    symptoms: list[str] = Field(min_length=1, max_length=40)
    age: int | None = Field(default=None, ge=0, le=120)
    sex: Literal["male", "female"] | None = None
    risk_factors: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    duration_days: int | None = Field(default=None, ge=0, le=3650)
    vitals: dict[str, float] | None = None


class ObservationIn(BaseModel):
    """One timestamped measurement.

    `reference_low`/`reference_high` are expected from the caller because the
    correct range belongs to the assay. When they are omitted for a known
    analyte the service falls back to an illustrative default and flags that it
    has done so.
    """

    kind: Literal["vital", "lab", "ecg", "echo", "imaging", "medication", "symptom", "procedure", "note"] = "lab"
    label: str = Field(min_length=1, max_length=120)
    value: float | str | None = None
    unit: str = ""
    recorded_at: str | None = None
    source: str = "unspecified"
    reference_low: float | None = None
    reference_high: float | None = None
    note: str = ""


class PrecisionRequest(BaseModel):
    observations: list[ObservationIn] = Field(default_factory=list, max_length=500)
    expected_labels: list[str] = Field(default_factory=list, max_length=50)
