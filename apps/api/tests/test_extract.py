"""Reading clinical facts out of prose.

The chat endpoint takes prose and the engines take numbers, with nothing in
between: the laboratory tool was invoked with a hard-coded empty list, so every
creatinine a clinician typed was read, displayed and discarded. These tests pin
the bridge, and pin its refusals as tightly as its successes — a wrong creatinine
becomes a wrong eGFR, a wrong dose, and a harm.
"""

from __future__ import annotations

import pytest

from app.orchestrator.extract import extract


@pytest.mark.parametrize(
    "text, key, value",
    [
        ("Creatinine 2.4, age 74, female", "creatinine", 2.4),
        ("creatinine of 1.8 mg/dL", "creatinine", 1.8),
        ("2.4 mg/dL creatinine", "creatinine", 2.4),
        ("Creatinine 2,4 mg/dL", "creatinine", 2.4),  # European decimal comma
        ("Na 128", "sodium", 128.0),
        ("K 5.8", "potassium", 5.8),
        ("BNP 1200", "bnp", 1200.0),
        ("troponin 0.8", "troponin_t", 0.8),
        ("کراتینین ۲.۴", "creatinine", 2.4),  # Persian digits
        ("HbA1c 8.1", "hba1c", 8.1),
    ],
)
def test_reads_values(text: str, key: str, value: float) -> None:
    assert extract(text).labs.get(key) == pytest.approx(value)


@pytest.mark.parametrize(
    "text, age",
    [
        ("a 74-year-old", 74),
        ("age 74", 74),
        ("aged 62", 62),
        ("68 year old man", 68),
        ("سن ۷۴", 74),  # Persian digits and phrasing
        ("مرد ۶۰ ساله", 60),
    ],
)
def test_reads_age(text: str, age: int) -> None:
    assert extract(text).age == age


def test_no_age_is_not_age_zero() -> None:
    assert extract("patient with chest pain").age is None


@pytest.mark.parametrize(
    "text, sex",
    [
        ("a 74-year-old female", "female"),
        ("a 74-year-old woman", "female"),
        ("a 74-year-old male", "male"),
        ("مرد ۶۰ ساله", "male"),
        ("زن ۵۰ ساله", "female"),
    ],
)
def test_reads_sex(text: str, sex: str) -> None:
    assert extract(text).sex == sex


def test_two_values_for_one_analyte_are_refused() -> None:
    """
    A creatinine of both 2.4 and 3.0 is a data problem, not two facts.

    Picking one silently would produce a confident eGFR from an ambiguous input,
    which is the exact failure mode this module exists to prevent.
    """
    e = extract("Creatinine 2.4 and later creatinine 3.0")
    assert "creatinine" not in e.labs
    assert e.ambiguous["creatinine"] == [2.4, 3.0]
    assert any("two different values" in n for n in e.notes_en)


def test_a_number_far_from_its_analyte_is_not_read() -> None:
    """Adjacency is required; a stray number must not become a lab value."""
    assert "creatinine" not in extract("creatinine was discussed at length " + "word " * 30 + " 3.4").labs


def test_reads_drugs_after_on_or_taking() -> None:
    assert extract("the patient takes warfarin and amiodarone").drugs == ["warfarin", "amiodarone"]


def test_empty_message_extracts_nothing() -> None:
    e = extract("")
    assert not e.has_anything
    assert e.labs == {}


# ---------------------------------------------------------------- end to end

@pytest.mark.parametrize(
    "message, key, expected",
    [
        ("Creatinine 2.4, age 74, female. What is the eGFR?", "labs", True),
        ("Na 128, K 5.8, creatinine 3.1 in a 68-year-old man", "labs", True),
        ("Creatinine 2.4", "labs", True),
        ("What is the dose of apixaban in renal impairment?", "labs", False),
    ],
)
def test_lab_tool_runs_only_when_there_is_data(message: str, key: str, expected: bool) -> None:
    """
    The tool must be planned when values exist and must not be planned when they
    do not. The former was broken (no plan step existed at all); the latter
    matters because a tool that always runs teaches readers to ignore it.
    """
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).post("/api/v1/chat", json={"message": message, "lang": "en"}).json()
    assert (key in body["computed"]) is expected


def test_lab_answer_shows_values_and_references() -> None:
    """A physician needs the number, its unit and its range — not just a count."""
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).post(
        "/api/v1/chat",
        json={"message": "Na 128, K 5.8, creatinine 3.1 in a 68-year-old man", "lang": "en"},
    ).json()
    answer = body["answer_markdown"]
    assert "Creatinine" in answer
    assert "3.1 mg/dL" in answer
    assert "ref " in answer  # the reference interval is shown
    assert "↑" in answer or "high" in answer


def test_lab_answer_is_persian_when_asked() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).post(
        "/api/v1/chat",
        json={"message": "کراتینین ۳.۱ در مرد ۶۸ ساله", "lang": "fa"},
    ).json()
    answer = body["answer_markdown"]
    assert "کراتینین" in answer
