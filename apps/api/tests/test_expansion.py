"""Tests for the content expansion: procedures, monographs, herbal drugs, analyser."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.knowledge import get_kb
from app.engines.analyzer import analyse
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def kb():
    return get_kb()


# ------------------------------------------------------------------ content
def test_expanded_drug_counts(kb):
    assert len(kb.drugs) >= 80
    herbal = [d for d in kb.drugs if d.get("origin") in {"herbal", "supplement"}]
    assert len(herbal) >= 10
    assert {"licorice", "ginkgo", "st-johns-wort", "garlic"} <= {d["slug"] for d in herbal}


def test_every_drug_has_brands_and_bilingual_dosing(kb):
    for drug in kb.drugs:
        assert drug.get("brand_names"), f"{drug['slug']} has no brand names"
        assert drug.get("adult_dosage_fa"), f"{drug['slug']} lacks Persian dosing"


def test_interactions_expanded(kb):
    assert len(kb.interactions) >= 100
    # herbal interactions must exist and be canonically ordered
    herbs = {"licorice", "ginkgo", "garlic", "st-johns-wort", "berberine", "ginseng", "coenzyme-q10"}
    herbal_ix = [i for i in kb.interactions if i["drug_a"] in herbs or i["drug_b"] in herbs]
    assert len(herbal_ix) >= 10
    for i in herbal_ix:
        assert i["drug_a"] < i["drug_b"]


def test_procedures_present_and_bilingual(kb):
    assert len(kb.procedures) >= 15
    slugs = {p["slug"] for p in kb.procedures}
    assert {"cabg", "tavr", "pci-stent", "ecmo-va", "lvad", "pacemaker", "icd"} <= slugs
    for p in kb.procedures:
        for field in ("name_en", "name_fa", "summary_en", "summary_fa", "risk_fa", "followup_fa"):
            assert p.get(field), f"{p['slug']} missing {field}"
        assert p["duration_min"] > 0
        assert p["related_drugs"] and p["related_diseases"]


def test_procedure_links_resolve(kb):
    drug_slugs = {d["slug"] for d in kb.drugs}
    disease_slugs = {d["slug"] for d in kb.diseases}
    for p in kb.procedures:
        for s in p["related_drugs"]:
            assert s in drug_slugs, f"{p['slug']} → unknown drug {s}"
        for s in p["related_diseases"]:
            assert s in disease_slugs, f"{p['slug']} → unknown disease {s}"


def test_monographs_are_substantial(kb):
    assert len(kb.monographs) >= 10
    for m in kb.monographs:
        assert len(m["sections"]) >= 3, f"{m['slug']} too short"
        total = sum(len(s["body_en"]) + len(s["body_fa"]) for s in m["sections"])
        assert total > 1500, f"{m['slug']} has too little text ({total})"
        assert m["key_points_en"] and m["key_points_fa"]
        assert m["references"]


# --------------------------------------------------------------------- API
def test_procedures_api(client):
    r = client.get("/api/v1/procedures")
    assert r.status_code == 200
    body = r.json()
    assert body["count"] >= 15
    assert "coronary-revascularisation" in body["categories"]


def test_procedure_detail_localised(client):
    en = client.get("/api/v1/procedures/cabg?lang=en").json()
    fa = client.get("/api/v1/procedures/cabg?lang=fa").json()
    assert en["name"] != fa["name"]
    assert "fa" not in en["name"]  # sanity
    assert fa["related_drugs"][0]["name"]
    assert en["disclaimer"]


def test_procedure_404(client):
    r = client.get("/api/v1/procedures/not-a-real-procedure")
    assert r.status_code == 404
    assert r.json()["detail"]["error"] == "procedure_not_found"


def test_monographs_api(client):
    lst = client.get("/api/v1/monographs").json()
    assert lst["count"] >= 10
    detail = client.get("/api/v1/monographs/ecg-stepwise?lang=fa").json()
    assert detail["sections"] and detail["sections"][0]["heading"]
    assert len(detail["sections"]) >= 5


def test_health_reports_new_counts(client):
    body = client.get("/api/v1/health").json()
    assert body["knowledge_base"]["procedures"] >= 15
    assert body["knowledge_base"]["monographs"] >= 10
    assert body["knowledge_base"]["drugs"] >= 80


# ---------------------------------------------------------------- analyser
def test_analyser_requires_input(kb):
    out = analyse(kb)
    assert out["status"] == "insufficient_input"
    assert out["message_fa"]


def test_analyser_critical_labs_override_benign_symptoms(kb):
    out = analyse(
        kb,
        symptoms=["fatigue"],
        labs={"potassium_mmol_l": 6.4, "troponin_ng_l": 200},
        ecg={"qrs_ms": 150, "pr_ms": 260},
        drugs=["spironolactone"],
    )
    assert out["status"] == "ok"
    assert out["overall_severity"] == "critical"
    rules = {f["rule_id"] for f in out["findings"]}
    assert {"lab-potassium-high", "lab-troponin-elevated", "ecg-qrs-wide"} <= rules
    cross = {c["rule_id"] for c in out["cross_signals"]}
    assert "cross-hyperkalaemia-ecg" in cross
    assert "cross-hyperkalaemia-drugs" in cross
    # analyser's critical verdict must come before the benign triage verdict
    assert out["urgencies"][0]["level"] == "critical"


def test_analyser_normal_inputs_stay_quiet(kb):
    out = analyse(
        kb,
        symptoms=["palpitations"],
        vitals={"sbp": 128, "heart_rate": 78, "spo2": 98},
        labs={"potassium_mmol_l": 4.2, "troponin_ng_l": 3, "creatinine_mg_dl": 0.9},
        ecg={"heart_rate": 78, "pr_ms": 160, "qrs_ms": 90, "qtc_ms": 420},
        drugs=["bisoprolol"],
    )
    assert out["findings"] == []
    assert out["cross_signals"] == []
    assert out["overall_severity"] in {"info", "minor"}


def test_analyser_detects_qt_torsades_combination(kb):
    out = analyse(kb, labs={"potassium_mmol_l": 2.9}, ecg={"qtc_ms": 510})
    cross = {c["rule_id"] for c in out["cross_signals"]}
    assert "cross-hypokalaemia-qt" in cross


def test_analyser_flags_ddi_and_unknown_drugs(kb):
    out = analyse(kb, drugs=["warfarin", "ibuprofen", "not-a-drug"])
    assert "not-a-drug" in out["medication_issues"]["unknown_drugs"]
    ddi = out["medication_issues"]["ddi"]
    assert ddi is not None
    assert any(i["severity"] == "contraindicated" for i in ddi["interactions"])


def test_analyse_api_endpoint(client):
    r = client.post(
        "/api/v1/analyse",
        json={
            "symptoms": ["chest_pain", "diaphoresis"],
            "age": 62,
            "sex": "male",
            "labs": {"troponin_ng_l": 320},
            "ecg": {"qrs_ms": 95, "qtc_ms": 440, "heart_rate": 96},
            "vitals": {"sbp": 105, "heart_rate": 96, "spo2": 96},
            "drugs": ["aspirin", "atorvastatin"],
        },
    )
    assert r.status_code == 200
    body = r.json()
    assert body["engine"] == "analyser-v2"
    assert body["overall_severity"] == "critical"
    assert body["differential"]["differential"][0]["slug"] in {"stemi", "nstemi"}
    assert body["disclaimer_global"]


def test_analyse_rejects_impossible_vitals(client):
    r = client.post("/api/v1/analyse", json={"vitals": {"sbp": 900}})
    assert r.status_code == 422


def test_procedure_pearls_localised(client):
    fa = client.get("/api/v1/procedures/cabg?lang=fa").json()
    en = client.get("/api/v1/procedures/cabg?lang=en").json()
    assert fa["pearls"] and en["pearls"]
    assert fa["pearls"][0] != en["pearls"][0]
    # Persian output must actually contain Persian characters
    assert any("\u0600" <= ch <= "\u06ff" for ch in fa["pearls"][0])


def test_every_procedure_has_persian_pearls(kb):
    for p in kb.procedures:
        assert p["pearls"], p["slug"]
        for pearl in p["pearls"]:
            assert pearl.get("fa"), f"{p['slug']} missing Persian pearl"
            assert any("\u0600" <= ch <= "\u06ff" for ch in pearl["fa"]), p["slug"]


def test_monograph_bullets_localised(client):
    fa = client.get("/api/v1/monographs/ecg-stepwise?lang=fa").json()
    first = fa["sections"][0]["bullets"]
    assert first
    assert any("\u0600" <= ch <= "\u06ff" for ch in " ".join(first))


def test_every_monograph_section_has_persian_bullets(kb):
    for m in kb.monographs:
        for i, s in enumerate(m["sections"]):
            if s.get("bullets"):
                assert s.get("bullets_fa"), f"{m['slug']} section {i} bullets are English-only"
