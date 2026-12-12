from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["knowledge_base"]["diseases"] >= 15


def test_openapi_generates():
    r = client.get("/api/openapi.json")
    assert r.status_code == 200
    assert r.json()["info"]["title"].startswith("CardioAI")


def test_diseases_list_fa():
    r = client.get("/api/v1/diseases", params={"lang": "fa"})
    body = r.json()
    assert r.status_code == 200
    assert body["count"] >= 15
    hf = next(d for d in body["items"] if d["slug"] == "hfref")
    assert "نارسایی" in hf["name"]


def test_disease_detail_404():
    r = client.get("/api/v1/diseases/does-not-exist")
    assert r.status_code == 404


def test_drug_detail_includes_interactions():
    r = client.get("/api/v1/drugs/warfarin")
    body = r.json()
    assert r.status_code == 200
    assert body["high_alert"] is True
    assert any(i["slug"] == "amiodarone" for i in body["interactions"])


def test_calculator_endpoint():
    r = client.post(
        "/api/v1/calculators/cha2ds2-vasc",
        json={"age": 78, "sex": "male", "chf": True, "hypertension": True, "stroke_tia": True},
    )
    body = r.json()
    assert r.status_code == 200
    assert body["score"] == 6
    assert body["disclaimer"]["en"].startswith("CardioAI")


def test_calculator_invalid_inputs():
    r = client.post("/api/v1/calculators/cha2ds2-vasc", json={"age": 70, "sex": "male", "bogus": 1})
    assert r.status_code == 422


def test_interactions_endpoint():
    r = client.post("/api/v1/interactions/check", json={"drugs": ["warfarin", "ibuprofen"]})
    body = r.json()
    assert r.status_code == 200
    assert body["max_severity"] == "contraindicated"


def test_triage_endpoint():
    r = client.post("/api/v1/triage", json={"symptoms": ["syncope", "exertional"], "age": 40})
    body = r.json()
    assert body["level"] == "emergency"


def test_agent_consult_has_disclaimer():
    r = client.post(
        "/api/v1/agents/consult",
        json={
            "task": "diagnosis",
            "symptoms": ["chest_pain", "diaphoresis"],
            "age": 61,
            "risk_factors": ["diabetes"],
        },
    )
    body = r.json()
    assert r.status_code == 200
    assert body["llm_used"] is False
    assert body["engine"] == "mock-orchestrator"
    assert "disclaimer" in body
    assert body["agents"]


def test_agent_consult_emergency_flag():
    r = client.post(
        "/api/v1/agents/consult",
        json={"task": "emergency", "symptoms": ["chest_pain", "radiating_pain"]},
    )
    body = r.json()
    assert body["emergency"] is True


def test_patient_crud():
    payload = {
        "name": "Test Patient",
        "age": 54,
        "sex": "male",
        "conditions": ["hfref"],
        "medications": ["furosemide"],
    }
    created = client.post("/api/v1/patients", json=payload)
    assert created.status_code == 201
    pid = created.json()["id"]
    got = client.get(f"/api/v1/patients/{pid}")
    assert got.status_code == 200
    updated = client.put(f"/api/v1/patients/{pid}", json={**payload, "age": 55})
    assert updated.json()["age"] == 55
    deleted = client.delete(f"/api/v1/patients/{pid}")
    assert deleted.status_code == 204
    assert client.get(f"/api/v1/patients/{pid}").status_code == 404


def test_report_pdf():
    r = client.post(
        "/api/v1/reports/pdf",
        json={
            "title": "Test Report",
            "lang": "en",
            "sections": [{"title": "Findings", "content": "Everything looks test-like."}],
        },
    )
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")
    assert len(r.content) > 1000


def test_audit_log_records():
    client.get("/api/v1/diseases")
    r = client.get("/api/v1/admin/audit", params={"limit": 5})
    assert r.status_code == 200
    assert len(r.json()["entries"]) > 0


# --- knowledge-base stats (dashboard + /pharmacology charts) ---------------
def test_stats_shape():
    """The chart endpoints must return arrays of {label, count}, not maps.

    The dashboard and the pharmacology page both index this payload; a shape
    change would silently blank out every chart, so the contract is pinned here.
    """
    r = client.get("/api/v1/stats")
    assert r.status_code == 200
    body = r.json()

    totals = body["totals"]
    for key in ("diseases", "drugs", "interactions", "calculators", "procedures", "monographs"):
        assert isinstance(totals[key], int) and totals[key] > 0, key

    for field in ("drug_classes", "interaction_severity", "pregnancy_risk",
                  "disease_categories", "procedure_categories", "monograph_topics"):
        rows = body[field]
        assert isinstance(rows, list) and rows, field
        for row in rows:
            assert set(row) == {"label", "count"}, (field, row)
            assert isinstance(row["count"], int) and row["count"] >= 0, (field, row)


def test_stats_severity_matches_interaction_total():
    """Every curated interaction carries exactly one severity, so the
    distribution must sum to the interaction count — otherwise a chart drawn
    from it would understate the corpus."""
    body = client.get("/api/v1/stats").json()
    total = sum(row["count"] for row in body["interaction_severity"])
    assert total == body["totals"]["interactions"]


def test_stats_otc_flags_are_real():
    """OTC must be counted from drugs that actually carry the flag. This guards
    the seed defect where the key existed but was false/absent everywhere."""
    body = client.get("/api/v1/stats").json()
    assert body["otc_drugs"] > 0
    assert body["otc_drugs"] < body["totals"]["drugs"]
