"""Tests for the eight-part answer format.

Eight headings are trivial to produce and easy to fake. The tests here check the
opposite of completeness: that a part which cannot be filled is marked
unavailable with a reason, that nothing is invented to fill a heading, and that
the safety section always states what the answer must not be used for.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.answer_format import PARTS, build_sections
from app.main import app

client = TestClient(app)

#: A brain answer as the existing engine returns it, with a real citation.
RICH = {
    "answer_markdown": "Atrial fibrillation is a supraventricular tachyarrhythmia.",
    "citations": [
        {
            "n": 1,
            "doc_id": "disease:af",
            "kind": "disease",
            "title": "Atrial Fibrillation",
            "route": "/diseases/af",
            "relevance": 0.81,
            "excerpt": "A supraventricular tachyarrhythmia with uncoordinated atrial activation.",
        }
    ],
    "sources_used": 1,
    "missing_information": ["Clinical details were not provided."],
    "confidence_type": "retrieval-coverage-uncalibrated",
    "safety": {"emergency": False, "limitations_en": "Not a diagnosis.", "limitations_fa": "تشخیص نیست."},
}

EMPTY = {
    "answer_markdown": "",
    "citations": [],
    "sources_used": 0,
    "missing_information": [],
    "confidence_type": "retrieval-coverage-uncalibrated",
    "safety": {"emergency": False},
}


def _sections(built: dict) -> dict[str, dict]:
    return {section["key"]: section for section in built["sections"]}


# ------------------------------------------------------------- structure


def test_all_eight_parts_are_always_present_in_order() -> None:
    for brain in (RICH, EMPTY):
        built = build_sections(brain, "what is atrial fibrillation", "en")
        keys = [section["key"] for section in built["sections"]]
        assert keys == [part["key"] for part in PARTS]
        assert len(keys) == 8


def test_every_part_is_bilingual() -> None:
    for part in PARTS:
        assert part["label"]["en"] and part["label"]["fa"]
        assert part["purpose_en"] and part["purpose_fa"]


# ---------------------------------------------------------------- absence


def test_empty_answer_marks_definition_unavailable_with_a_reason() -> None:
    sections = _sections(build_sections(EMPTY, "what is atrial fibrillation", "en"))
    definition = sections["definition"]
    assert definition["status"] == "not_available"
    assert definition["reason_en"].strip()
    assert definition["reason_fa"].strip()
    assert definition["content_en"] == ""


def test_no_citation_and_no_empty_evidence_list() -> None:
    """An evidence section with no sources must not render as an empty list."""
    sections = _sections(build_sections(EMPTY, "anything", "en"))
    evidence = sections["evidence"]
    assert evidence["status"] == "not_available"
    assert evidence["content_en"] == ""
    assert "nothing to cite" in evidence["reason_en"].lower()


def test_retrieved_evidence_is_listed_and_numbered() -> None:
    sections = _sections(build_sections(RICH, "what is atrial fibrillation", "en"))
    evidence = sections["evidence"]
    assert evidence["status"] == "filled"
    assert "[1] Atrial Fibrillation" in evidence["content_en"]


def test_definition_quotes_the_source_rather_than_paraphrasing() -> None:
    sections = _sections(build_sections(RICH, "what is atrial fibrillation", "en"))
    definition = sections["definition"]
    assert definition["status"] == "partial"
    assert "uncoordinated atrial activation" in definition["content_en"]
    assert "Atrial Fibrillation" in definition["content_en"]


def test_guideline_citation_cannot_supply_a_definition() -> None:
    """A recommendation is not a definition; the section must decline."""
    brain = {
        **RICH,
        "citations": [
            {**RICH["citations"][0], "kind": "guideline", "excerpt": "Recommend anticoagulation."}
        ],
    }
    sections = _sections(build_sections(brain, "what is af", "en"))
    assert sections["definition"]["status"] == "not_available"


# ------------------------------------------------------------- mechanism


def test_mechanism_is_not_applicable_when_not_asked() -> None:
    sections = _sections(build_sections(RICH, "what is atrial fibrillation", "en"))
    assert sections["mechanism"]["status"] == "not_applicable"
    assert "padding" in sections["mechanism"]["reason_en"]


def test_mechanism_declines_to_restate_what_it_has_not_traced() -> None:
    sections = _sections(build_sections(RICH, "how does atrial fibrillation cause stroke", "en"))
    mechanism = sections["mechanism"]
    assert mechanism["status"] in {"partial", "not_available"}
    if mechanism["status"] == "partial":
        assert "does not restate a mechanism it has not traced" in mechanism["reason_en"]


# ------------------------------------------------------------ uncertainty


def test_uncertainty_always_names_the_uncovered_ground() -> None:
    for brain in (RICH, EMPTY):
        sections = _sections(build_sections(brain, "q", "en"))
        uncertainty = sections["uncertainty"]
        assert uncertainty["status"] == "filled"
        assert "comorbidities" in uncertainty["content_en"]
        assert "contraindications" in uncertainty["content_en"]


def test_uncertainty_distinguishes_retrieval_confidence_from_truth() -> None:
    sections = _sections(build_sections(RICH, "q", "en"))
    assert "not how true the answer is" in sections["uncertainty"]["content_en"]


# ------------------------------------------------------------------- safety


def test_safety_always_states_what_the_answer_is_not() -> None:
    sections = _sections(build_sections(RICH, "q", "en"))
    safety = sections["safety"]
    assert safety["status"] == "filled"
    assert "not a diagnosis" in safety["content_en"]
    assert "not a prescription" in safety["content_en"]


def test_emergency_question_puts_emergency_first() -> None:
    brain = {
        **RICH,
        "safety": {
            "emergency": True,
            "advice_en": "Call emergency services.",
            "advice_fa": "با اورژانس تماس بگیرید.",
        },
    }
    built = build_sections(brain, "crushing chest pain", "en")
    sections = _sections(built)
    assert sections["safety"]["content_en"].startswith("EMERGENCY")
    assert sections["next_steps"]["content_en"].startswith("1. Seek emergency care")


# ------------------------------------------------------------ summary


def test_summary_counts_unavailable_parts_rather_than_hiding_them() -> None:
    summary = build_sections(EMPTY, "q", "en")["summary"]
    assert summary["not_available"], "an empty answer must report unavailable parts"
    assert "definition" in summary["not_available"]
    assert "says so rather than being omitted" in summary["note_en"]


# ------------------------------------------------------------------- HTTP


def test_answer_endpoint_returns_structured_sections() -> None:
    response = client.post(
        "/api/v1/ai/answer",
        json={"question": "What is atrial fibrillation?", "lang": "en"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "structured" in body
    assert len(body["structured"]["sections"]) == 8
    # The original brain contract must survive alongside the new shape.
    assert "citations" in body
    assert "safety" in body


def test_format_endpoint_publishes_the_parts() -> None:
    response = client.get("/api/v1/ai/format")
    assert response.status_code == 200
    body = response.json()
    assert len(body["parts"]) == 8
    assert "never omitted" in body["note_en"]
