"""
Dermatology: the vertical that was deepened, and the references that must not dangle.

Every disease page renders a chip for each entry in `related_drugs`, linked to
`/drugs/<slug>`. A slug with no monograph is therefore not a cosmetic problem —
it is a 404 that a clinician reaches by clicking a drug name, which is the worst
possible place to discover a broken record.

The seed already carried four such dangling references before today (clindamycin,
cisplatin, pembrolizumab, cetuximab), and nothing caught them. These tests are
written from that failure, so the class of bug is closed rather than the four
instances.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.config import settings
from app.core.knowledge import KnowledgeBase


def _seed(name: str) -> list[dict]:
    return json.loads((Path(settings.data_dir) / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def kb() -> KnowledgeBase:
    return KnowledgeBase()


def test_no_disease_references_a_drug_that_does_not_exist(kb: KnowledgeBase) -> None:
    """
    The property the UI depends on: every chip links to a page that exists.

    Asserted against the knowledge base rather than the seed file so it also
    covers any disease assembled some other way.
    """
    drugs = {d["slug"] for d in kb.drugs}
    dangling = {
        d["slug"]: [r for r in d.get("related_drugs", []) if r not in drugs]
        for d in kb.diseases
    }
    dangling = {k: v for k, v in dangling.items() if v}
    assert not dangling, f"diseases point at non-existent drugs: {dangling}"


def test_related_drugs_are_returned_with_names_not_slugs() -> None:
    """
    The API used to return bare slugs and the page printed them with the dashes
    replaced, so 'tacrolimus-topical' read as 'tacrolimus topical' — close enough
    to look right, wrong enough to be a lie about the drug's name.
    """
    from fastapi.testclient import TestClient

    from app.main import app

    body = TestClient(app).get("/api/v1/diseases/atopic-dermatitis").json()
    assert body["related_drugs"], "the fixture disease lost its related drugs"
    for entry in body["related_drugs"]:
        assert set(entry) == {"slug", "name"}
        assert entry["name"] != entry["slug"].replace("-", " "), (
            f"{entry['slug']} is still being rendered as a de-slugged guess"
        )


# ------------------------------------------------------------------- the vertical

DERMATOLOGY_SLUGS = [
    "atopic-dermatitis",
    "allergic-contact-dermatitis",
    "irritant-contact-dermatitis",
    "seborrheic-dermatitis",
    "nummular-eczema",
    "dyshidrotic-eczema",
    "drug-induced-dermatitis",
    "plaque-psoriasis",
]


@pytest.mark.parametrize("slug", DERMATOLOGY_SLUGS)
def test_each_dermatology_condition_is_complete(kb: KnowledgeBase, slug: str) -> None:
    """
    A record that renders is not the same as a record that is complete.

    These are the fields the differential engine and the page both read; a
    missing one produces either a blank section (invisible failure) or a
    candidate the engine cannot rank (silent exclusion).
    """
    disease = kb.disease_by_slug(slug)
    assert disease is not None, f"{slug} is missing from the knowledge base"

    for field in ("name_en", "name_fa", "icd10", "summary_en", "pathophysiology_en"):
        assert disease.get(field), f"{slug} has no {field}"

    assert disease.get("symptom_keys"), f"{slug} has no symptom keys — it cannot be ranked"
    assert disease.get("red_flags"), f"{slug} declares no red flags"
    assert disease.get("diagnostics"), f"{slug} recommends no investigations"
    assert disease.get("treatment"), f"{slug} has no treatment protocol"
    assert disease.get("guidelines"), f"{slug} cites no guideline"


@pytest.mark.parametrize("slug", DERMATOLOGY_SLUGS)
def test_each_guideline_carries_a_year_and_a_source(kb: KnowledgeBase, slug: str) -> None:
    """
    An undated guideline is indistinguishable from a current one.

    The brief's rule is to use the latest available guideline and never present
    an old one as current; that is only possible if the year travels with the
    citation. A guideline entry without a year cannot be checked, so it is a
    defect rather than a formatting nicety.
    """
    disease = kb.disease_by_slug(slug)
    for g in disease["guidelines"]:
        assert g.get("source"), f"{slug} cites a guideline with no source"
        assert isinstance(g.get("year"), int), f"{slug}: undated guideline {g.get('source')!r}"
        assert 2000 <= g["year"] <= 2026, f"{slug}: implausible guideline year {g['year']}"


def test_the_subtypes_are_genuinely_distinct_records(kb: KnowledgeBase) -> None:
    """
    Sharing a symptom vocabulary is expected; sharing a presentation is not.

    If two conditions had identical key features the differential could not
    separate them, and the UI would be offering a choice that does not exist.
    """
    seen: dict[tuple, str] = {}
    for slug in DERMATOLOGY_SLUGS:
        disease = kb.disease_by_slug(slug)
        fingerprint = tuple(sorted(disease.get("key_symptom_keys") or []))
        assert fingerprint, f"{slug} has no key symptoms"
        assert fingerprint not in seen, (
            f"{slug} and {seen[fingerprint]} share the key features {fingerprint}"
        )
        seen[fingerprint] = slug
