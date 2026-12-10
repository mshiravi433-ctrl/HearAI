"""Tests for the case library.

The rule under test: a case cannot claim authority it does not have. Synthetic
must read as synthetic, unreviewed must read as unreviewed, and the loader must
refuse a case that claims review without naming a reviewer.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.core.cases import (
    PROVENANCE_LABELS,
    REVIEW_LABELS,
    Case,
    CaseIntegrityError,
    CaseLibrary,
    get_library,
)
from app.main import app

client = TestClient(app)
LIBRARY = get_library()


def test_library_is_internally_consistent() -> None:
    assert not LIBRARY.validate()


def test_every_case_is_explicitly_labelled() -> None:
    for case in LIBRARY.list():
        rendered = case.to_dict(full=False)
        assert rendered["provenance"] in PROVENANCE_LABELS
        assert rendered["review_status"] in REVIEW_LABELS
        assert isinstance(rendered["is_synthetic"], bool)
        assert isinstance(rendered["is_reviewed"], bool)
        assert rendered["authority_statement_en"].strip()
        assert rendered["authority_statement_fa"].strip()


def test_synthetic_cases_say_so_in_the_authority_statement() -> None:
    for case in LIBRARY.list():
        if case.raw["provenance"] != "synthetic":
            continue
        assert "synthetic" in case.to_dict()["authority_statement_en"].lower()
        assert "real patient" in case.to_dict()["authority_statement_en"].lower()


def test_no_case_is_presented_as_reviewed() -> None:
    """The initial library is unreviewed, and must say so rather than imply otherwise."""
    assert LIBRARY.summary()["reviewed"] == 0
    assert LIBRARY.summary()["unreviewed"] == len(LIBRARY.list())
    assert "does not present one as though it had been" in LIBRARY.summary()["headline_en"]


# ------------------------------------------------------- the loader refuses


def _base_case(**overrides) -> dict:
    case = {
        "id": "x",
        "slug": "x",
        "provenance": "synthetic",
        "review_status": "unreviewed",
        "title_en": "t",
        "title_fa": "ت",
        "reasoning_path": [{"step_en": "a", "step_fa": "ب"}],
    }
    case.update(overrides)
    return case


def test_reviewed_without_a_reviewer_is_a_problem() -> None:
    library = CaseLibrary({"cases": [_base_case(review_status="reviewed", reviewer=None)]})
    assert library.validate()["reviewed_without_reviewer"] == ["x"]


def test_expert_reviewed_provenance_without_review_is_a_problem() -> None:
    library = CaseLibrary(
        {"cases": [_base_case(provenance="expert_reviewed", review_status="unreviewed")]}
    )
    assert library.validate()["expert_reviewed_without_review"] == ["x"]


def test_unknown_provenance_is_rejected() -> None:
    library = CaseLibrary({"cases": [_base_case(provenance="probably_fine")]})
    assert library.validate()["unknown_provenance"]


def test_a_case_without_a_reasoning_path_is_rejected() -> None:
    """A case whose point is only the answer teaches no path."""
    library = CaseLibrary({"cases": [_base_case(reasoning_path=[])]})
    assert library.validate()["empty_reasoning_path"] == ["x"]


def test_a_correctly_reviewed_case_passes() -> None:
    library = CaseLibrary(
        {
            "cases": [
                _base_case(
                    provenance="expert_reviewed",
                    review_status="reviewed",
                    reviewer="Dr A. Cardiologist, MD",
                    reviewed_on="2026-12-01",
                )
            ]
        }
    )
    assert not library.validate()


# ------------------------------------------------------------- behaviour


def test_every_case_teaches_a_reasoning_path() -> None:
    for case in LIBRARY.list():
        path = case.to_dict()["reasoning_path"]
        assert path, f"{case.id} has no reasoning path"
        for step in path:
            assert step["step_en"].strip()
            assert step["pitfall_en"].strip() or step["step_en"].strip()


def test_cases_link_to_real_diseases() -> None:
    from app.core.knowledge import get_kb

    kb = get_kb()
    known = {disease["slug"] for disease in kb.diseases}
    for case in LIBRARY.list():
        for slug in case.raw.get("disease_slugs", []):
            assert slug in known, f"{case.id} links to unknown disease '{slug}'"


def test_cases_cite_registered_documents() -> None:
    from app.core.knowledge_graph import get_graph

    registered = set(get_graph().evidence)
    for case in LIBRARY.list():
        for source in case.raw.get("sources", []):
            assert source in registered, f"{case.id} cites unregistered document '{source}'"


def test_lookup_by_id_and_slug() -> None:
    case = LIBRARY.list()[0]
    assert LIBRARY.get(case.id) is not None
    assert LIBRARY.get(case.raw["slug"]) is not None


# ------------------------------------------------------------------- HTTP


def test_list_endpoint_reports_labels_and_summary() -> None:
    response = client.get("/api/v1/cases")
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["total"] == len(LIBRARY.list())
    for case in body["cases"]:
        assert "is_synthetic" in case
        assert "is_reviewed" in case


def test_single_case_endpoint() -> None:
    case = LIBRARY.list()[0]
    response = client.get(f"/api/v1/cases/{case.id}")
    assert response.status_code == 200
    assert response.json()["reasoning_path"]


def test_unknown_case_is_404() -> None:
    assert client.get("/api/v1/cases/nope").status_code == 404


def test_labels_endpoint() -> None:
    response = client.get("/api/v1/cases/meta/labels")
    assert response.status_code == 200
    body = response.json()
    assert set(body["provenance"]) == set(PROVENANCE_LABELS)
    assert "enforced in code" in body["note_en"]
