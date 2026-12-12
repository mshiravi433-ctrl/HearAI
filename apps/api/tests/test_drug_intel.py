"""Drug-intelligence tests for the dermatology layer.

The behaviour under test is mostly *refusal*: the engine must not manufacture a
paediatric dose, must not translate a dose into Persian by machine, must not
upgrade "label silent" into "safe", and must not name an Iranian product it has
not seen a registry entry for.

The one positive path checked in detail is the weight-banded paediatric dosing
matrix, because that is the specification's central requirement and the easiest
thing to get subtly wrong.
"""

from __future__ import annotations

import httpx
import pytest

from app.integrations import connectors as cx
from app.integrations import snapshots as snap
from app.integrations.drug_intel import (
    administration_guidance,
    conflicts,
    drug_dossier,
    _population_rows,
)

_REAL_CLIENT = httpx.Client


@pytest.fixture()
def serving(monkeypatch):
    """Serve recorded label/RxNorm payloads; return the request log."""

    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if "api.fda.gov" in request.url.host:
            return httpx.Response(200, json=snap.OPENFDA_DUPILUMAB)
        if "rxnav.nlm.nih.gov" in request.url.host:
            return httpx.Response(200, json=snap.RXNORM_HYDROCORTISONE)
        return httpx.Response(404)

    monkeypatch.setattr(
        cx.httpx,
        "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(handler)),
    )
    return calls


# --------------------------------------------------------------------------- #
# Population dosing matrix
# --------------------------------------------------------------------------- #

def _row(rows, population):
    return next(r for r in rows if r["population"] == population)


def test_matrix_covers_every_population_the_spec_names():
    rows = _population_rows(snap.OPENFDA_DUPILUMAB["results"][0], None)
    ids = {r["population"] for r in rows}
    assert ids == {
        "neonate", "under_1", "1_2", "2_5", "5_10", "10_14", "over_14",
        "adult", "elderly", "preg_t1", "preg_t2", "preg_t3", "breastfeeding",
    }


def test_a_population_the_label_never_names_is_not_called_safe():
    """The neonate row must be 'not_addressed', not silently borrowed from 6m+."""
    label = snap.OPENFDA_DUPILUMAB["results"][0]
    rows = _population_rows(label, None)
    neonate = _row(rows, "neonate")
    assert neonate["status"] == "not_addressed"
    # Either wording is correct: the label is silent on neonates, and the row
    # must say so rather than borrow the 6-month band.
    assert "not address" in neonate["detail_en"] or "does not name" in neonate["detail_en"]


def test_weight_banded_paediatric_dose_is_surfaced_for_the_band_it_covers():
    label = snap.OPENFDA_DUPILUMAB["results"][0]
    rows = _population_rows(label, None)
    # The label states "6 Months to 5 Years of Age" as one band.
    under_1 = _row(rows, "under_1")
    assert under_1["status"] == "label_addressed"
    assert "5 Years" in under_1["detail_en"] or "months" in under_1["detail_en"].lower()


def test_narrower_age_splits_are_not_invented_from_a_wider_band():
    """A '6 months to 5 years' band does not justify separate 2–5 assertions."""
    label = snap.OPENFDA_DUPILUMAB["results"][0]
    rows = _population_rows(label, None)
    for band in ("1_2", "2_5"):
        assert _row(rows, band)["status"] == "not_addressed", (
            f"{band} was marked addressed from a label band that does not name it"
        )


def test_pregnancy_is_found_in_the_pllr_section():
    """Modern SPL labels carry pregnancy under use_in_specific_populations."""
    rows = _population_rows(snap.OPENFDA_DUPILUMAB["results"][0], None)
    row = _row(rows, "preg_t1")
    assert row["status"] in {"label_addressed", "no_data"}
    assert row["source_section"] == "use_in_specific_populations"


def test_missing_pregnancy_data_is_no_data_not_safe():
    rows = _population_rows(snap.OPENFDA_DUPILUMAB["results"][0], None)
    row = _row(rows, "preg_t1")
    assert row["status"] == "no_data"
    assert "no data" in row["detail_en"].lower()
    assert "absence of evidence" in row["detail_en"].lower()


def test_breastfeeding_no_data_is_flagged():
    rows = _population_rows(snap.OPENFDA_DUPILUMAB["results"][0], None)
    assert _row(rows, "breastfeeding")["status"] == "no_data"


def test_pregnancy_rows_require_specialist_supervision():
    rows = _population_rows(snap.OPENFDA_DUPILUMAB["results"][0], None)
    for pop in ("preg_t1", "preg_t2", "preg_t3", "neonate", "under_1"):
        assert _row(rows, pop)["specialist_supervision"] is True


def test_a_label_with_no_sections_yields_all_not_addressed():
    rows = _population_rows({"sections": {}}, None)
    assert all(r["status"] == "not_addressed" for r in rows)


def test_persian_detail_is_never_a_machine_dose():
    """A Persian cell must not restate a number that is not in the curated KB."""
    rows = _population_rows(snap.OPENFDA_DUPILUMAB["results"][0], None)
    for row in rows:
        if row["status"] == "label_addressed" and not row["population"].startswith("preg"):
            assert not any(ch.isdigit() for ch in row["detail_fa"]), (
                f"{row['population']}: Persian cell carries digits, which risks a "
                "machine-translated dose"
            )


# --------------------------------------------------------------------------- #
# Administration
# --------------------------------------------------------------------------- #

def test_no_invented_time_of_day(serving):
    dossier = drug_dossier("dupilumab")
    assert dossier["administration"]["time_of_day"] == "not specified in the label"


def test_administration_cites_when_it_quotes(serving):
    adm = drug_dossier("dupilumab")["administration"]
    assert adm["label_verbatim_en"]
    assert "quoted from the label only" in adm["note_en"]


def test_fingertip_unit_only_for_topical_corticosteroids():
    kb_steroid = {"drug_class": "Topical corticosteroid — low potency (class 7)"}
    topical_label = {"route": ["TOPICAL"], "sections": {"dosage_and_administration": "Apply thinly."}}
    assert administration_guidance(kb_steroid, topical_label)["fingertip_unit_applicable"] is True

    kb_biologic = {"drug_class": "Monoclonal antibody"}
    injectable = {"route": ["SUBCUTANEOUS"], "sections": {"dosage_and_administration": "Inject."}}
    assert administration_guidance(kb_biologic, injectable)["fingertip_unit_applicable"] is False


def test_food_instruction_is_not_invented_for_an_injection():
    adm = administration_guidance(None, dict(snap.OPENFDA_DUPILUMAB["results"][0]))
    assert adm["food_relationship"] == "not specified in the label"


# --------------------------------------------------------------------------- #
# Conflicts and precedence
# --------------------------------------------------------------------------- #

def test_kb_and_label_disagreements_are_surfaced_not_merged():
    kb = {"indications": ["Chronic spontaneous urticaria", "Prurigo nodularis"]}
    label = {"sections": {"indications_and_usage": "Atopic dermatitis only."}}
    found = conflicts(kb, label)
    assert found, "an indication the label never mentions must be flagged"
    assert all("resolution" in c for c in found)
    # The resolution must say it was not merged, not that it was reconciled.
    assert any("not merged" in c["resolution"] for c in found)


def test_no_conflicts_reported_when_one_side_is_absent():
    assert conflicts(None, {"sections": {}}) == []
    assert conflicts({"indications": ["x"]}, None) == []


# --------------------------------------------------------------------------- #
# Iranian availability — the highest-risk field
# --------------------------------------------------------------------------- #

def test_iran_block_never_names_an_unverified_brand(serving):
    iran = drug_dossier("dupilumab")["iran"]
    assert iran["available"] is False
    assert iran["brands"] == []
    assert "could not be reached" in iran["status_en"]


def test_iran_block_states_the_registry_is_unreachable(serving):
    iran = drug_dossier("dupilumab")["iran"]
    # The registries were blocked from the build environment; this must be said.
    assert iran["registry_reachable"] is False


def test_iran_block_explains_how_to_populate(serving):
    iran = drug_dossier("dupilumab")["iran"]
    assert "import_iran_brands" in iran["how_to_populate_en"]


def test_iran_status_is_bilingual(serving):
    iran = drug_dossier("dupilumab")["iran"]
    assert iran["status_fa"] and any("\u0600" <= ch <= "\u06ff" for ch in iran["status_fa"])


# --------------------------------------------------------------------------- #
# Degradation
# --------------------------------------------------------------------------- #

def test_offline_dossier_still_returns_the_curated_kb(monkeypatch):
    """When the network is gone, the repository's own data must still serve."""
    def boom(request):
        raise httpx.ConnectError("blocked")

    monkeypatch.setattr(
        cx.httpx,
        "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(boom)),
    )
    dossier = drug_dossier("dupilumab")
    assert dossier["found_in_kb"] is True
    assert dossier["label"]["available"] is False
    assert dossier["strengths"]["available"] is False
    # The failure reason travels with the payload.
    assert "ConnectError" in dossier["label"]["source"]["error"]


def test_live_false_skips_the_network_entirely(monkeypatch):
    class Exploding:
        def __init__(self, *a, **k):
            raise AssertionError("network touched when live=False")

    monkeypatch.setattr(cx.httpx, "Client", Exploding)
    dossier = drug_dossier("dupilumab", live=False)
    assert dossier["label"]["available"] is False
    assert dossier["found_in_kb"] is True


def test_unknown_drug_degrades_without_raising(monkeypatch):
    """An unknown name must not raise, and must not borrow another drug's label."""

    def not_found(request):
        return httpx.Response(404, json={"error": "no matches"})

    monkeypatch.setattr(
        cx.httpx,
        "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(not_found)),
    )
    dossier = drug_dossier("not-a-real-drug")
    assert dossier["found_in_kb"] is False
    assert dossier["label"]["available"] is False
    assert dossier["population_dosing"]
    assert all(r["status"] == "not_addressed" for r in dossier["population_dosing"])


def test_integrity_note_commits_to_no_machine_translation(serving):
    note = drug_dossier("dupilumab")["integrity"]["note_en"]
    assert "never machine-translated" in note
    assert "Persian dosage text comes only from the curated knowledge base" in note
