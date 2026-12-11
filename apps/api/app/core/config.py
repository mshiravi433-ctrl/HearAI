"""CardioAI API — application settings.

Everything is environment-overridable so the same image can run in dev,
staging and production without code changes.
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CARDIOAI_", env_file=".env", extra="ignore")

    app_name: str = "CardioAI API"
    version: str = "0.1.0"
    environment: str = "development"
    api_prefix: str = "/api/v1"

    # CORS — the web app runs on :3000 in dev and talks to the API through a
    # Next.js rewrite/proxy, but direct calls are allowed in dev too.
    cors_origins: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]

    # Data directory (JSON knowledge base). Relative to apps/api unless absolute.
    data_dir: str = "../../data/seed"

    # Writable directory for the demo patient store + audit log.
    # Serverless platforms (Vercel, Lambda) have a read-only filesystem except /tmp.
    var_dir: str = ""

    # AI configuration. `mock` runs the whole pipeline offline with the
    # deterministic RAG assembler and needs no network access. `openai` talks to
    # any OpenAI-compatible /chat/completions endpoint (OpenAI, Azure OpenAI,
    # OpenRouter, Groq, Together, vLLM, Ollama, ...). Keys stay server-side.
    # `medgemma` selects MedGemma 2 through an OpenAI-compatible server (vLLM,
    # TGI, Ollama). It routes to the MedGemma prompt and sampling in
    # app/ai/medgemma.py instead of the generic ones. `mock` needs no network.
    llm_engine: str = "mock"  # mock | openai | medgemma
    llm_base_url: str = "https://api.openai.com/v1"
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    llm_timeout_seconds: int = 45
    llm_max_tokens: int = 1200
    llm_temperature: float = 0.2
    # Routing policy for the orchestrator. Defaults are the conservative ones:
    # zero-budget keeps a hobby deployment from ever incurring a charge, and
    # cloud access for identifiable data is off until an operator turns it on
    # deliberately.
    ai_zero_budget: bool = True
    ai_local_only: bool = False
    ai_allow_cloud_for_sensitive: bool = False

    # Ordered fallback providers, JSON list of {name,base_url,api_key,model}.
    # Used when the primary provider errors or times out.
    llm_fallbacks: list[dict] = []

    # Retrieval-augmented generation.
    rag_top_k: int = 8
    rag_min_score: float = 0.06

    # Uploads (ECG / echo / lab files). Bytes are processed in memory and never
    # written to disk; only a SHA-256 digest is retained in the audit log.
    upload_max_bytes: int = 8 * 1024 * 1024

    # Safety
    require_medical_disclaimer: bool = True
    audit_log_enabled: bool = True

    @property
    def is_production(self) -> bool:
        return self.environment.lower() in {"production", "prod"}

    @property
    def runtime_var_dir(self) -> Path:
        """Writable directory for runtime artefacts.

        Order: explicit CARDIOAI_VAR_DIR → /tmp on serverless → apps/api/var.
        """
        if self.var_dir:
            return Path(self.var_dir)
        if os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME"):
            return Path("/tmp/cardioai")
        return Path(__file__).resolve().parents[2] / "var"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
