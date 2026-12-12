"""CardioAI API entrypoint."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse

from app.core.audit import AuditLog
from app.core.config import settings
from app.core.i18n import DISCLAIMER
from app.core.knowledge import get_kb
from app.models.schemas import HealthResponse
from app.routers import (
    dermatology,
    agents,
    cases,
    catalogue,
    clinical,
    governance,
    graph,
    interop,
    intelligence,
    knowledge,
    patients,
    pharmacology,
    precision,
    prognosis,
    providers,
    reasoning,
    orchestrator,
    reports,
    research,
    search,
    simulation,
    validation,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.audit = AuditLog(enabled=settings.audit_log_enabled)
    app.state.audit.record("app.startup", {"environment": settings.environment})
    yield
    app.state.audit.record("app.shutdown", {})


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description=(
        "CardioAI — Cardiovascular Intelligence Platform API.\n\n"
        "**Safety:** every clinical endpoint returns a disclaimer and evidence. "
        "Calculators are deterministic. The agent orchestrator is a mock and does "
        "not call an LLM. Nothing here is a diagnosis or a prescription."
    ),
    lifespan=lifespan,
    # Docs live under /api/* so the Next.js proxy (and any reverse proxy) can
    # reach them with relative URLs only.
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_origin_regex=r"https://.*\.e2b\.app",  # sandbox live-preview hosts
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Lifespan does not run under some test clients; ensure the audit log exists.
app.state.audit = AuditLog(enabled=settings.audit_log_enabled)

app.include_router(knowledge.router, prefix=settings.api_prefix)
app.include_router(dermatology.router, prefix=settings.api_prefix)
app.include_router(providers.router, prefix=settings.api_prefix)
app.include_router(catalogue.router, prefix=settings.api_prefix)
app.include_router(clinical.router, prefix=settings.api_prefix)
app.include_router(cases.router, prefix=settings.api_prefix)
app.include_router(agents.router, prefix=settings.api_prefix)
app.include_router(patients.router, prefix=settings.api_prefix)
app.include_router(pharmacology.router, prefix=settings.api_prefix)
app.include_router(precision.router, prefix=settings.api_prefix)
app.include_router(prognosis.router, prefix=settings.api_prefix)
app.include_router(reports.router, prefix=settings.api_prefix)
app.include_router(research.router, prefix=settings.api_prefix)
app.include_router(intelligence.router, prefix=settings.api_prefix)
app.include_router(governance.router, prefix=settings.api_prefix)
app.include_router(graph.router, prefix=settings.api_prefix)
app.include_router(interop.router, prefix=settings.api_prefix)
app.include_router(reasoning.router, prefix=settings.api_prefix)
app.include_router(search.router, prefix=settings.api_prefix)
app.include_router(simulation.router, prefix=settings.api_prefix)
app.include_router(validation.router, prefix=settings.api_prefix)
app.include_router(orchestrator.router, prefix=settings.api_prefix)


@app.get(f"{settings.api_prefix}/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        version=settings.version,
        environment=settings.environment,
        knowledge_base=get_kb().stats(),
    )


@app.get(f"{settings.api_prefix}/meta", tags=["system"])
def meta() -> dict:
    return {
        "name": "CardioAI",
        "version": settings.version,
        "languages": ["en", "fa"],
        "engines": {
            "calculators": "deterministic",
            "interactions": "dataset-driven",
            "differential": "weighted-evidence heuristic (uncalibrated)",
            "ecg": "interval rules (not a validated classifier)",
            "agents": "mock orchestrator (no LLM)",
        },
        "disclaimer": DISCLAIMER,
    }


@app.get(f"{settings.api_prefix}/stats", tags=["system"])
def knowledge_stats() -> dict:
    """Aggregate counts over the knowledge base.

    Powers the dashboard charts. These are counts of curated content — never
    patient data, and never a modelled or estimated figure.
    """
    from collections import Counter

    kb = get_kb()

    def dist(items, key, *, split: str | None = None):
        out: Counter = Counter()
        for it in items:
            raw = it.get(key)
            if raw is None:
                out["unknown"] += 1
                continue
            val = str(raw)
            if split:
                val = val.split(split)[0].strip() or "unknown"
            out[val] += 1
        return [{"label": k, "count": v} for k, v in out.most_common()]

    return {
        "totals": kb.stats(),
        "drug_classes": dist(kb.drugs, "drug_class", split="—")[:12],
        "drug_classes_all": len({d.get("drug_class") for d in kb.drugs}),
        "interaction_severity": dist(kb.interactions, "severity"),
        "pregnancy_risk": dist(kb.drugs, "pregnancy_risk"),
        "herbal": sum(1 for d in kb.drugs if d.get("herbal_name")),
        "high_alert_drugs": sum(1 for d in kb.drugs if d.get("high_alert")),
        "otc_drugs": sum(1 for d in kb.drugs if d.get("otc")),
        "disease_categories": dist(kb.diseases, "category"),
        "procedure_categories": dist(kb.procedures, "category"),
        "monograph_topics": dist(kb.monographs, "topic"),
        "source_note": "Counts over data/seed/*.json, the reviewed knowledge base.",
    }


@app.get(f"{settings.api_prefix}/admin/audit", tags=["system"])
def audit_tail(limit: int = 100) -> dict:
    log = getattr(app.state, "audit", None)
    if log is None:
        return {"entries": []}
    return {"entries": log.tail(min(max(limit, 1), 1000))}


@app.post(f"{settings.api_prefix}/admin/seed", tags=["system"])
def reload_seed() -> JSONResponse:
    if settings.is_production:
        return JSONResponse({"error": "disabled_in_production"}, status_code=403)
    kb = get_kb()
    kb.reload()
    return JSONResponse({"reloaded": kb.stats()})


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
def root():
    """Human-readable landing page.

    Browsers are the common way to confirm a deployment, so `/` renders the
    status and knowledge-base counts as HTML instead of JSON. JSON clients can
    use /api/v1/health.
    """
    kb = get_kb()
    rows = "".join(
        f"<tr><td>{label}</td><td style='text-align:right'>{count}</td></tr>"
        for label, count in [
            ("Diseases", len(kb.diseases)),
            ("Drugs", len(kb.drugs)),
            ("Interactions", len(kb.interactions)),
            ("Calculators", len(kb.calculators)),
        ]
    )
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>CardioAI API</title>
<style>
 body{{font:16px/1.6 system-ui,sans-serif;margin:0;padding:2.5rem;
      background:#0b1220;color:#e6edf7}}
 main{{max-width:34rem;margin:0 auto}}
 h1{{font-size:1.5rem;margin:0 0 .25rem}}
 .ok{{color:#4ade80;font-weight:600}}
 table{{width:100%;border-collapse:collapse;margin:1.25rem 0}}
 td{{padding:.45rem .2rem;border-bottom:1px solid #1e2c45}}
 a{{color:#7dd3fc;margin-right:1rem}}
 .note{{color:#94a3b8;font-size:.9rem}}
</style></head>
<body><main>
<h1>CardioAI API</h1>
<p class="ok">status: ok &middot; v{settings.version} &middot;
 {settings.environment}</p>
<table>{rows}</table>
<p><a href="/api/docs">API docs</a><a href="{settings.api_prefix}/health">health
 JSON</a><a href="/api/openapi.json">OpenAPI</a></p>
<p class="note">Decision support only &mdash; not a diagnosis, prescription or
treatment. Every clinical response carries evidence, confidence and a
 disclaimer.</p>
</main></body></html>"""
