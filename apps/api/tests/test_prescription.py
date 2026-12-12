"""Tests for the precision prescription builder (نسخه دقیق)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.engines.prescription import build_prescription
from app.main import app


@pytest.fixture(scope="module")
def kb():
    return get_kb()


def test_requires_drugs(kb):
    out = build_prescription(kb, drug_slugs=[], indication="AF")
    assert out["status"] == "insufficient_input"
    assert out["message_fa"]


def test_requires_indication(kb):
    out = build_prescription(kb, drug_slugs=["aspirin"], indication="  ")
    assert out["status"] == "insufficient_input"


def test_draft_always_needs_signature(kb):
    out = build_prescription(kb, drug_slugs=["bisoprolol"], indication="HFrEF")
    assert out["status"] == "draft"
    assert out["requires_clinician_signature"] is True
    assert out["prescription"]["lines"][0]["dose"]


def test_blocking_contraindicated_pair(kb):
    out = build_prescription(kb, drug_slugs=["warfarin", "ibuprofen"], indication="pain in AF")
    assert len(out["prescription"]["blocking_issues"]) == 1
    assert {out["prescription"]["blocking_issues"][0]["drug_a"],
            out["prescription"]["blocking_issues"][0]["drug_b"]} == {"warfarin", "ibuprofen"}


def test_renal_warning_below_30(kb):
    out = build_prescription(
        kb, drug_slugs=["spironolactone"], indication="HFrEF", egfr=22
    )
    line = out["prescription"]["lines"][0]
    assert line["ckd_stage"] == "G4"
    assert any(w["type"] == "renal" for w in line["warnings"])
    assert any(w["severity"] == "major" for w in line["warnings"])


def test_no_renal_warning_at_normal_egfr(kb):
    out = build_prescription(kb, drug_slugs=["spironolactone"], indication="HFrEF", egfr=90)
    assert out["prescription"]["lines"][0]["warnings"] == []
    assert out["prescription"]["patient"]["ckd_stage"] == "G1"


def test_pregnancy_flags_category_x(kb):
    out = build_prescription(
        kb, drug_slugs=["sacubitril-valsartan"], indication="HFrEF", pregnant=True
    )
    warns = out["prescription"]["lines"][0]["warnings"]
    assert any(w["type"] == "pregnancy" and w["severity"] == "critical" for w in warns)


def test_pregnancy_flags_herbal(kb):
    out = build_prescription(kb, drug_slugs=["licorice"], indication="cough", pregnant=True)
    warns = out["prescription"]["lines"][0]["warnings"]
    assert any(w["type"] == "pregnancy" for w in warns)


def test_allergy_match_on_generic_and_brand(kb):
    out = build_prescription(
        kb, drug_slugs=["aspirin"], indication="ACS", allergies=["Bayer"]
    )
    warns = out["prescription"]["lines"][0]["warnings"]
    assert any(w["type"] == "allergy" and w["severity"] == "critical" for w in warns)


def test_duplication_acei_arni(kb):
    out = build_prescription(
        kb, drug_slugs=["enalapril", "sacubitril-valsartan"], indication="HFrEF"
    )
    kinds = [w["type"] for w in out["prescription"]["duplication_and_safety_warnings"]]
    assert "duplication" in kinds


def test_duplication_wafarin_doac(kb):
    out = build_prescription(
        kb, drug_slugs=["warfarin", "apixaban"], indication="AF"
    )
    msgs = " ".join(w["en"] for w in out["prescription"]["duplication_and_safety_warnings"])
    assert "DOAC" in msgs


def test_persian_dosing_translated(kb):
    out = build_prescription(kb, drug_slugs=["metoprolol"], indication="AF", lang="fa")
    line = out["prescription"]["lines"][0]
    assert line["dose_translated"] is True
    assert not out["prescription"]["translation_gaps"]


def test_english_dosing_translated(kb):
    out = build_prescription(kb, drug_slugs=["metoprolol"], indication="AF", lang="en")
    assert out["prescription"]["lines"][0]["dose_translated"] is True


def test_unknown_drugs_reported(kb):
    out = build_prescription(kb, drug_slugs=["aspirin", "made-up-drug"], indication="ACS")
    assert out["prescription"]["unknown_drugs"] == ["made-up-drug"]
    assert len(out["prescription"]["lines"]) == 1


def test_checklist_bilingual(kb):
    out = build_prescription(kb, drug_slugs=["aspirin"], indication="ACS")
    assert len(out["safety_checklist_en"]) == len(out["safety_checklist_fa"]) == 5


def test_prescription_api(client_default):
    r = client_default.post(
        "/api/v1/prescription",
        json={
            "drugs": ["aspirin", "ticagrelor", "atorvastatin"],
            "indication": "Acute coronary syndrome — secondary prevention",
            "age": 61,
            "sex": "male",
            "egfr": 72,
            "lang": "fa",
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["requires_clinician_signature"] is True
    assert len(body["prescription"]["lines"]) == 3
    assert body["disclaimer_global"]


def test_prescription_api_rejects_empty(client_default):
    r = client_default.post("/api/v1/prescription", json={"drugs": [], "indication": "x"})
    assert r.status_code == 422


@pytest.fixture(scope="module")
def client_default():
    with TestClient(app) as c:
        yield c
