-- CardioAI Phase 1 database schema (PostgreSQL 16 + pgvector)
-- Mirrors data/seed/*.json so the API can swap a JSON loader for SQLAlchemy
-- repositories without touching routers.

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------- identity
CREATE TYPE user_role AS ENUM ('patient', 'student', 'pharmacist', 'clinician', 'admin');

CREATE TABLE users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email           CITEXT UNIQUE NOT NULL,
  password_hash   TEXT NOT NULL,
  role            user_role NOT NULL DEFAULT 'student',
  display_name    TEXT NOT NULL,
  locale          TEXT NOT NULL DEFAULT 'fa' CHECK (locale IN ('fa', 'en')),
  mfa_enabled     BOOLEAN NOT NULL DEFAULT FALSE,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- patients
CREATE TABLE patients (
  id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  owner_user_id    UUID REFERENCES users(id) ON DELETE CASCADE,
  -- Identifiers are stored encrypted (pgcrypto) and split from clinical data.
  full_name_enc    BYTEA NOT NULL,
  national_id_hash TEXT,
  birth_year       INT CHECK (birth_year BETWEEN 1900 AND 2100),
  sex              TEXT NOT NULL CHECK (sex IN ('male', 'female')),
  consent_scope    JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE patient_conditions (
  id          BIGSERIAL PRIMARY KEY,
  patient_id  UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
  disease_slug TEXT NOT NULL,
  onset_date  DATE,
  status      TEXT NOT NULL DEFAULT 'active',
  UNIQUE (patient_id, disease_slug)
);

CREATE TABLE patient_medications (
  id           BIGSERIAL PRIMARY KEY,
  patient_id   UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
  drug_slug    TEXT NOT NULL,
  dose_text    TEXT,
  started_at   DATE,
  stopped_at   DATE,
  indication   TEXT
);

CREATE TABLE patient_allergies (
  id          BIGSERIAL PRIMARY KEY,
  patient_id  UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
  substance   TEXT NOT NULL,
  reaction    TEXT,
  severity    TEXT
);

CREATE TABLE patient_vitals (
  id          BIGSERIAL PRIMARY KEY,
  patient_id  UUID NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
  recorded_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  systolic_bp INT,
  diastolic_bp INT,
  heart_rate  INT,
  spo2        NUMERIC(4,1),
  weight_kg   NUMERIC(5,2),
  source      TEXT NOT NULL DEFAULT 'manual'
);

-- --------------------------------------------------------------- knowledge
CREATE TABLE diseases (
  slug            TEXT PRIMARY KEY,
  name_en         TEXT NOT NULL,
  name_fa         TEXT NOT NULL,
  category        TEXT NOT NULL,
  icd10           TEXT,
  summary_en      TEXT,
  summary_fa      TEXT,
  symptom_keys    TEXT[] NOT NULL DEFAULT '{}',
  key_symptom_keys TEXT[] NOT NULL DEFAULT '{}',
  payload         JSONB NOT NULL,
  content_status  TEXT NOT NULL DEFAULT 'draft'
                  CHECK (content_status IN ('draft', 'clinician_review', 'published', 'retired')),
  reviewed_by     UUID REFERENCES users(id),
  reviewed_at     TIMESTAMPTZ,
  review_due_at   TIMESTAMPTZ
);

CREATE TABLE drugs (
  slug           TEXT PRIMARY KEY,
  generic_name   TEXT NOT NULL,
  drug_class     TEXT NOT NULL,
  class_code     TEXT NOT NULL,
  high_alert     BOOLEAN NOT NULL DEFAULT FALSE,
  payload        JSONB NOT NULL,
  content_status TEXT NOT NULL DEFAULT 'draft',
  reviewed_at    TIMESTAMPTZ
);

CREATE TABLE drug_interactions (
  id         TEXT PRIMARY KEY,
  drug_a     TEXT NOT NULL REFERENCES drugs(slug),
  drug_b     TEXT NOT NULL REFERENCES drugs(slug),
  severity   TEXT NOT NULL CHECK (severity IN ('contraindicated', 'major', 'moderate', 'minor')),
  mechanism_en TEXT,
  mechanism_fa TEXT,
  management_en TEXT,
  management_fa TEXT,
  source     TEXT,
  CHECK (drug_a < drug_b)  -- canonical ordering, enforced
);
CREATE INDEX ON drug_interactions (drug_a);
CREATE INDEX ON drug_interactions (drug_b);

CREATE TABLE guidelines (
  id           BIGSERIAL PRIMARY KEY,
  society      TEXT NOT NULL,       -- ESC, AHA/ACC, HRS, ...
  title        TEXT NOT NULL,
  year         INT NOT NULL,
  doi          TEXT,
  url          TEXT,
  licence      TEXT,
  superseded_by BIGINT REFERENCES guidelines(id)
);

-- ------------------------------------------------------------------- AI
CREATE TABLE ai_conversations (
  id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id     UUID REFERENCES users(id) ON DELETE SET NULL,
  patient_id  UUID REFERENCES patients(id) ON DELETE SET NULL,
  task        TEXT NOT NULL,
  created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai_agent_runs (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  conversation_id UUID REFERENCES ai_conversations(id) ON DELETE CASCADE,
  agent           TEXT NOT NULL,
  engine          TEXT NOT NULL,
  model_version   TEXT,
  confidence      NUMERIC(4,3),
  confidence_type TEXT,
  latency_ms      INT,
  payload         JSONB NOT NULL,
  created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai_evidence (
  id           BIGSERIAL PRIMARY KEY,
  run_id       UUID REFERENCES ai_agent_runs(id) ON DELETE CASCADE,
  source       TEXT NOT NULL,
  url          TEXT,
  snippet      TEXT,
  -- embedding for Medical RAG retrieval
  embedding    vector(1536)
);

CREATE TABLE ai_evaluations (
  id             BIGSERIAL PRIMARY KEY,
  model_version  TEXT NOT NULL,
  metric         TEXT NOT NULL,     -- sensitivity, specificity, auroc, ...
  value          NUMERIC(6,4) NOT NULL,
  ci_low         NUMERIC(6,4),
  ci_high        NUMERIC(6,4),
  population     TEXT,
  evaluated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- audit
CREATE TABLE audit_log (
  id         BIGSERIAL PRIMARY KEY,
  ts         TIMESTAMPTZ NOT NULL DEFAULT now(),
  actor_id   UUID REFERENCES users(id) ON DELETE SET NULL,
  action     TEXT NOT NULL,
  entity     TEXT,
  entity_id  TEXT,
  patient_id UUID,
  ip         INET,
  detail     JSONB NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX ON audit_log (patient_id, ts DESC);
CREATE INDEX ON audit_log (actor_id, ts DESC);

-- Row-level security example: clinicians only see their own patients.
ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
CREATE POLICY patient_owner_access ON patients
  USING (owner_user_id = current_setting('cardioai.current_user_id', true)::uuid);
