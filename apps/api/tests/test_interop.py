"""Tests for interoperability.

The failure this guards against is a fabricated terminology code. A made-up
SNOMED concept id or LOINC code imports silently and attaches the wrong meaning
to a record, so the rule under test is: a code appears in output only if it was
stored with the record or verified in the crosswalk, and everything else is
declared unmapped.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.interop import SYSTEM_STATUS, InteropProjector, get_crosswalk
from app.core.knowledge import get_kb
from app.main import app

client = TestClient(app)
KB = get_kb()
PROJECTOR = InteropProjector(KB)


# ------------------------------------------------------------- no invention


def test_only_native_codes_are_emitted_without_a_crosswalk_entry() -> None:
    """STEMI has an ICD-10 code and no SNOMED mapping, so only ICD-10 appears."""
    stemi = PROJECTOR.condition(KB.disease_by_slug("stemi"))
    systems = {coding["system"] for coding in stemi["code"]["coding"]}
    assert "http://hl7.org/fhir/sid/icd-10-cm" in systems
    assert "http://snomed.info/sct" not in systems, "a SNOMED code was emitted for an unmapped record"


def test_mapped_concept_emits_both_systems() -> None:
    af = PROJECTOR.condition(KB.disease_by_slug("af"))
    codes = {coding["system"]: coding["code"] for coding in af["code"]["coding"]}
    assert codes["http://hl7.org/fhir/sid/icd-10-cm"] == "I48.91"
    assert codes["http://snomed.info/sct"] == "49436004"


def test_crosswalk_only_contains_verified_entries() -> None:
    """Every crosswalk entry must say when and how it was verified."""
    crosswalk = get_crosswalk()
    for collection, local_map in crosswalk.entries.items():
        for local_id, systems in local_map.items():
            for system, codings in systems.items():
                assert codings, f"{collection}/{local_id}/{system} has an empty coding list"
                for coding in codings:
                    assert coding.get("code", "").strip()
                    assert coding.get("display", "").strip()
                    assert coding.get("verified_on"), (
                        f"{collection}/{local_id}/{system} entry has no verification date"
                    )


def test_no_loinc_or_rxnorm_is_invented() -> None:
    """The platform holds no LOINC or RxNorm content, and must not pretend to."""
    status = {entry["system"]: entry["status"] for entry in SYSTEM_STATUS}
    assert status["LOINC"] == "not_mapped"
    assert status["RxNorm"] == "not_mapped"
    assert status["SNOMED CT"] == "not_mapped"


def test_dicom_is_declared_not_implemented() -> None:
    status = {entry["system"]: entry["status"] for entry in SYSTEM_STATUS}
    assert status["DICOM"] == "not_implemented"


# ------------------------------------------------------- honest self-report


def test_capability_denies_being_a_fhir_server() -> None:
    capability = PROJECTOR.capability()
    assert capability["implementation"]["is_fhir_server"] is False
    assert capability["implementation"]["is_fhir_conformant"] is False
    assert "not a conformant FHIR server" in capability["implementation"]["conformance_note_en"]


def test_capability_quantifies_the_unmapped_surface() -> None:
    unmapped = PROJECTOR.capability()["unmapped"]
    assert unmapped["diseases_unmapped_to_snomed"] == len(KB.diseases) - 1
    assert unmapped["drugs_unmapped_to_rxnorm"] == len(KB.drugs)
    assert "local identifiers" in unmapped["statement_en"]
    assert unmapped["statement_fa"].strip()


def test_native_systems_actually_have_codes() -> None:
    """A system declared native must have codes on every record of its kind."""
    status = {entry["system"]: entry["status"] for entry in SYSTEM_STATUS}
    if status["ICD-10-CM"] == "native":
        missing = [d["slug"] for d in KB.diseases if not d.get("icd10")]
        assert not missing, f"ICD-10 declared native but absent on: {missing}"


# ------------------------------------------------------------------- FHIR


def test_condition_resources_carry_provenance_tags() -> None:
    """A knowledge-base reference must not be mistakable for a patient record."""
    for disease in KB.diseases:
        resource = PROJECTOR.condition(disease)
        assert resource["resourceType"] == "Condition"
        tags = resource["meta"]["tag"]
        assert any(tag["code"] == "knowledge-base-reference" for tag in tags)
        assert "Not a patient's condition" in resource["note"][0]["text"]


def test_bundle_wraps_every_record() -> None:
    bundle = PROJECTOR.bundle(PROJECTOR.conditions())
    assert bundle["resourceType"] == "Bundle"
    assert bundle["type"] == "collection"
    assert len(bundle["entry"]) == len(KB.diseases)


def test_procedure_emits_cpt_and_icd9() -> None:
    cabg = PROJECTOR.procedure(KB.procedure_by_slug("cabg"))
    systems = {coding["system"]: coding["code"] for coding in cabg["code"]["coding"]}
    assert systems["http://www.ama-assn.org/go/cpt"] == "33533"
    assert systems["http://hl7.org/fhir/sid/icd-9-cm"] == "36.1"


# ------------------------------------------------------------------- HTTP


def test_capability_endpoint() -> None:
    response = client.get("/api/v1/interop/capability")
    assert response.status_code == 200
    body = response.json()
    assert body["implementation"]["is_fhir_server"] is False
    assert body["terminology"]
    assert body["unmapped"]


def test_fhir_condition_endpoint() -> None:
    response = client.get("/api/v1/interop/fhir/Condition/af")
    assert response.status_code == 200
    assert response.json()["resourceType"] == "Condition"


def test_unknown_condition_is_404() -> None:
    assert client.get("/api/v1/interop/fhir/Condition/nope").status_code == 404
