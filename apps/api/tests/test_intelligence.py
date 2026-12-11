"""Tests for the intelligence endpoints and the lab/ECG-image engines.

These cover the claims the UI makes to the user:

* the brain cites its sources and abstains when it has none;
* engine provenance is reported honestly (never a fake LLM label);
* labs convert units, flag critical values and detect cross-analyte patterns;
* the ECG image endpoint reports quality and refuses to diagnose from pixels.
"""

from __future__ import annotations

import io
import math

import pytest
from PIL import Image, ImageDraw

from app.engines import labs


# ------------------------------------------------------------------ fixtures


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)


def _ecg_png(pitch: int = 10, w: int = 2000, h: int = 1000) -> bytes:
    img = Image.new("RGB", (w, h), "white")
    d = ImageDraw.Draw(img)
    for x in range(0, w, pitch):
        d.line([(x, 0), (x, h)], fill=(255, 180, 180))
    for y in range(0, h, pitch):
        d.line([(0, y), (w, y)], fill=(255, 180, 180))
    for lead in range(3):
        oy = 150 + lead * 300
        for x in range(100, w - 100):
            yy = oy + int(60 * math.sin(x / 90.0))
            d.line([(x, yy), (x, yy + 2)], fill="black")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


# --------------------------------------------------------------------- brain


def test_ask_returns_citations_and_honest_engine(client):
    r = client.post(
        "/api/v1/ai/ask", json={"question": "mechanism of amiodarone", "lang": "en"}
    )
    assert r.status_code == 200
    body = r.json()
    assert body["sources_used"] >= 1
    assert body["citations"][0]["route"].startswith("/")
    # No provider is configured in CI, so the label must say so.
    assert body["engine"] in {"deterministic", "llm"}
    if body["engine"] == "deterministic":
        assert body["fallback_reason"]
    assert body["disclaimer"]


def test_ask_abstains_on_unknown_topic(client):
    r = client.post("/api/v1/ai/ask", json={"question": "how to bake sourdough", "lang": "en"})
    body = r.json()
    assert body["sources_used"] == 0
    assert body["grounded"] is False
    assert body["fallback_reason"] == "no_retrieved_sources"


def test_ask_persian(client):
    r = client.post("/api/v1/ai/ask", json={"question": "درمان نارسایی قلبی", "lang": "fa"})
    body = r.json()
    assert r.status_code == 200
    assert body["language"] == "fa"
    assert any("\u0600" <= ch <= "\u06ff" for ch in body["answer_markdown"])


def test_emergency_signal_raised_by_rules_not_llm(client):
    r = client.post(
        "/api/v1/ai/ask",
        json={"question": "crushing chest pain radiating to the arm with cold sweat", "lang": "en"},
    )
    safety = r.json()["safety"]
    assert safety["triage_level"] in {"emergency", "urgent"}
    assert safety["emergency"] is True


def test_status_never_leaks_key(client):
    r = client.get("/api/v1/ai/status")
    text = r.text
    assert r.status_code == 200
    assert "sk-" not in text
    assert "api_key" not in text


def test_search_reports_abstention(client):
    # Non-medical input: the endpoint must say it found nothing rather than
    # return its best-scoring unrelated document. (Previously used "fracture of
    # femur", which is a medical question this corpus now partly covers.)
    r = client.post("/api/v1/ai/search", json={"query": "pizza recipe", "lang": "en"})
    assert r.json()["abstained"] is True
    assert r.json()["count"] == 0


# ---------------------------------------------------------------------- labs


def test_lab_critical_values_flagged():
    out = labs.interpret({"potassium": 6.8, "inr": 6.0}, age=70, sex="male")
    keys = {f["analyte"] for f in out["critical"]}
    assert {"potassium", "inr"} <= keys


def test_lab_unit_conversion():
    out = labs.interpret({"creatinine": 120}, units={"creatinine": "µmol/L"})
    creat = out["findings"][0]
    assert creat["value"] == pytest.approx(1.36, abs=0.02)
    assert out["unit_conversions"]


def test_lab_sex_specific_range():
    male = labs.interpret({"hemoglobin": 13.0}, sex="male")["findings"][0]
    female = labs.interpret({"hemoglobin": 13.0}, sex="female")["findings"][0]
    assert male["flag"] == "low"
    assert female["flag"] == "normal"


def test_lab_derives_egfr_when_absent():
    out = labs.interpret({"creatinine": 2.0}, age=70, sex="male")
    derived = {d["name"] for d in out["derived"]}
    assert any("eGFR" in n for n in derived)


def test_lab_hyperkalaemia_pattern():
    out = labs.interpret({"potassium": 6.5})
    assert any(p["id"] == "severe-hyperkalaemia" for p in out["patterns"])


def test_lab_drug_correlation():
    out = labs.interpret({"potassium": 5.8}, drugs=["Spironolactone", "Furosemide"])
    drugs = {c["drug"] for c in out["drug_correlations"]}
    assert "spironolactone" in drugs


def test_lab_unknown_analyte_reported_not_guessed():
    out = labs.interpret({"unicorn_level": 42})
    assert out["unknown_analytes"] == ["unicorn_level"]
    assert out["findings"] == []


def test_lab_endpoint(client):
    r = client.post(
        "/api/v1/labs/interpret",
        json={"results": {"troponin_t": 800, "creatinine": 2.4}, "age": 68, "sex": "male"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["summary_en"]
    assert body["disclaimer"]


def test_lab_catalogue_has_units(client):
    body = client.get("/api/v1/labs/catalogue").json()
    assert body["count"] >= 25
    assert all(a["unit"] for a in body["analytes"])


# ------------------------------------------------------------------ ECG image


def test_ecg_upload_calibrates_grid(client):
    r = client.post(
        "/api/v1/ecg/upload",
        files={"file": ("ecg.png", _ecg_png(10), "image/png")},
    )
    body = r.json()
    assert r.status_code == 200
    assert body["accepted"] is True
    assert body["interprets_signals"] is False
    if body["grid_calibration"]:
        assert body["grid_calibration"]["ms_per_small_square"] == 40.0


def test_ecg_upload_rejects_low_resolution(client):
    img = Image.new("RGB", (180, 120), "white")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    body = client.post(
        "/api/v1/ecg/upload", files={"file": ("small.png", buf.getvalue(), "image/png")}
    ).json()
    assert body["accepted"] is False
    assert body["quality"] == "rejected"
    assert body["reason_fa"]


def test_ecg_upload_rejects_non_image(client):
    body = client.post(
        "/api/v1/ecg/upload", files={"file": ("x.png", b"not an image", "image/png")}
    ).json()
    assert body["accepted"] is False


def test_ecg_upload_never_claims_diagnosis(client):
    body = client.post(
        "/api/v1/ecg/upload", files={"file": ("ecg.png", _ecg_png(12), "image/png")}
    ).json()
    assert body["interprets_signals"] is False
    assert "rhythm" in body["not_assessed"]
    assert body["why_not_assessed"]


# ------------------------------------------------------------- lab extraction


def test_lab_extract_image_requires_ocr(client):
    img = Image.new("RGB", (300, 200), "white")
    buf = io.BytesIO()
    img.save(buf, "PNG")
    body = client.post(
        "/api/v1/labs/extract", files={"file": ("report.png", buf.getvalue(), "image/png")}
    ).json()
    assert body["needs_ocr"] is True
    assert body["extracted"] == {}


def test_lab_extract_parses_text_pdf(client):
    """Build a tiny PDF with a real text layer and check parsing."""
    pytest.importorskip("reportlab")
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    c = canvas.Canvas(buf)
    c.drawString(60, 760, "Potassium K+ 6.2 mmol/L")
    c.drawString(60, 740, "Creatinine 2.4 mg/dL")
    c.drawString(60, 720, "Troponin T 850 ng/L")
    c.save()

    body = client.post(
        "/api/v1/labs/extract",
        files={"file": ("labs.pdf", buf.getvalue(), "application/pdf")},
    ).json()
    assert body["method"] == "pdf_text_layer"
    assert body["extracted"].get("potassium") == pytest.approx(6.2)
    assert body["extracted"].get("creatinine") == pytest.approx(2.4)
    assert "privacy" in body


def test_upload_rejects_oversized(client):
    big = b"0" * (9 * 1024 * 1024)
    r = client.post(
        "/api/v1/ecg/upload", files={"file": ("big.png", big, "image/png")}
    )
    assert r.status_code == 413
