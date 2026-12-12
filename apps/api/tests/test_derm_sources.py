"""Source-integration tests for the dermatology provider layer.

These are the tests that keep the platform honest about what it is connected to.
They check three things, none of which is 'does the internet work':

1. **The registry is the single source of truth.** A source registered as
   blocked, licensed or search-only must be refused *before* any network call.
   That is what prevents a `requires_licence` source from being quietly used and
   a blocked Iranian registry from being reported as live.

2. **Connectors parse the real payload shape.** Exercised against snapshots
   recorded from live responses on 2026-12-14 (see integrations/snapshots.py),
   because this build environment has no Python egress.

3. **Failures degrade into declared absences.** Every connector failure must come
   back as `ok=False` with a reason and *no data*. A connector that returned an
   empty-looking success would be indistinguishable from "the drug is not
   labelled", which is a clinical error.
"""

from __future__ import annotations

import httpx
import pytest

from app.integrations import connectors as cx
from app.integrations import snapshots as snap

# Captured before any test monkeypatches httpx.Client, so a patched callable
# can still construct a real client around a mock transport.
_REAL_CLIENT = httpx.Client


@pytest.fixture()
def fake_http(monkeypatch):
    """Serve snapshots instead of the network, and record what was requested."""

    calls: list[str] = []
    payloads = {
        "api.fda.gov": snap.OPENFDA_DUPILUMAB,
        "rxnav.nlm.nih.gov": snap.RXNORM_HYDROCORTISONE,
        "pubchem.ncbi.nlm.nih.gov": snap.PUBCHEM_TACROLIMUS,
        "www.ebi.ac.uk": snap.EUROPEPMC_DERMATOLOGY,
        "clinicaltrials.gov": snap.CLINICALTRIALS_ATOPIC,
        "dailymed.nlm.nih.gov": snap.DAILYMED_TRIAMCINOLONE,
    }

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        for host, body in payloads.items():
            if host in request.url.host:
                return httpx.Response(200, json=body)
        return httpx.Response(404, json={"error": "not found"})

    def patched(*args, **kwargs):
        kwargs["transport"] = httpx.MockTransport(handler)
        return _REAL_CLIENT(*args, **kwargs)

    monkeypatch.setattr(cx.httpx, "Client", patched)
    return calls


# --------------------------------------------------------------------------- #
# 1. Registry drives refusal
# --------------------------------------------------------------------------- #

def test_registry_loads_and_reports_a_real_version():
    reg = cx.source_registry()
    assert reg["version"] != "missing", "source-registry.json did not load"
    assert len(reg["sources"]) >= 20
    ids = {s["id"] for s in reg["sources"]}
    # The sources the specification names explicitly must all be accounted for.
    for required in [
        "openfda_label", "rxnorm", "europepmc", "clinicaltrials", "dailymed",
        "pubchem", "lactmed", "dermnet", "iran_fda", "iran_irc", "iran_nfi",
        "cochrane", "isic_archive", "aad", "bad", "nice", "ema", "nccih",
    ]:
        assert required in ids, f"{required} missing from the registry"


def test_every_registry_status_is_one_of_the_declared_legend():
    legend = set(cx.source_registry()["status_legend"])
    for src in cx.source_registry()["sources"]:
        assert src["status"] in legend, f"{src['id']}: undeclared status {src['status']}"


def test_is_live_reflects_the_registry_only():
    """`is_live` is the guard every connector passes through."""
    assert cx.is_live("openfda_label") is True
    assert cx.is_live("europepmc") is True
    # Blocked from this environment, or never reachable.
    assert cx.is_live("iran_fda") is False
    assert cx.is_live("iran_irc") is False
    # Behind a licence this repository does not hold.
    assert cx.is_live("cochrane") is False
    # Browsable by a human, no machine interface.
    assert cx.is_live("lactmed") is False
    assert cx.is_live("dermnet") is False
    # Unknown ids are not live either.
    assert cx.is_live("invented_source") is False


def test_licence_gated_sources_are_refused_without_a_call(fake_http):
    """DrugBank and Cochrane need a licence we do not hold."""
    for source_id in ("cochrane", "drugbank", "isic_archive"):
        assert cx.is_live(source_id) is False, f"{source_id} must not be live"
    assert fake_http == [], "no request should have been made"


def test_refusal_names_the_registered_status(fake_http):
    """The error must say *why*, so a UI can distinguish blocked from empty."""
    result = cx._get("iran_fda", "https://www.fda.gov.ir/")
    assert result.ok is False
    assert "blocked_egress" in result.error
    assert fake_http == []


# --------------------------------------------------------------------------- #
# 2. Parsing the real payload shape
# --------------------------------------------------------------------------- #

def test_openfda_label_parses_into_sections(fake_http):
    result = cx.openfda_label("dupilumab")
    assert result.ok, result.error
    data = result.data
    assert "DUPIXENT" in data["brand_names"]
    assert data["sections"]["contraindications"]
    assert data["sections"]["boxed_warning"]
    # The revision date is what makes a dose citable.
    assert data["effective_time"] == "20260612"
    assert data["spl_set_id"]


def test_openfda_keeps_the_weight_banded_paediatric_dose_verbatim(fake_http):
    """A weight-banded paediatric dose must not be paraphrased or rounded."""
    result = cx.openfda_label("dupilumab")
    dosage = result.data["sections"]["dosage_and_administration"]
    assert "5 to less than 15 kg" in dosage
    assert "15 to less than 30 kg" in dosage
    assert "every 4 weeks" in dosage


def test_openfda_carries_a_jurisdiction_warning(fake_http):
    """US labelling must never be presented as universally applicable."""
    result = cx.openfda_label("dupilumab")
    assert "US labelling" in result.note
    assert "Iran" in result.note


def test_openfda_missing_drug_is_a_failure_not_an_empty_success(fake_http, monkeypatch):
    def handler(request):
        return httpx.Response(200, json={"meta": {"results": {"total": 0}}, "results": []})

    monkeypatch.setattr(
        cx.httpx, "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(handler)),
    )
    result = cx.openfda_label("notarealdrug")
    assert result.ok is False
    assert result.data is None
    assert "no label" in result.error


def test_rxnorm_returns_strength_bearing_products_only(fake_http):
    result = cx.rxnorm_strengths("hydrocortisone")
    assert result.ok
    products = result.data["products"]
    assert products, "expected at least one product concept"
    same_as_ingredient = [p for p in products if p["tty"] == "IN"]
    assert same_as_ingredient == [], "ingredient concepts are not strengths and must be filtered"


def test_rxnorm_carries_the_naming_not_dosing_caveat(fake_http):
    result = cx.rxnorm_strengths("hydrocortisone")
    assert "not a dosing authority" in result.note


def test_pubchem_returns_chemistry_only(fake_http):
    result = cx.pubchem_compound("tacrolimus")
    assert result.ok
    assert result.data["MolecularFormula"] == "C44H69NO12"
    assert "no therapeutic claim" in result.note


def test_europepmc_maps_doi_and_pmid_and_flags_abstract_only(fake_http):
    result = cx.europepmc_search("dupilumab atopic dermatitis", page_size=2)
    assert result.ok
    papers = result.data["papers"]
    assert len(papers) == 2
    first = papers[0]
    assert first["pmid"] == "33797094"
    assert first["doi"] == "10.1111/jdv.17264"
    assert first["url"].startswith("https://doi.org/")
    # The second record has an abstract; the first does not. Both are reported.
    assert any(p["abstract"] for p in papers)
    assert any(not p["abstract"] for p in papers)
    assert "Abstracts only" in result.note


def test_evidence_source_paper_falls_back_to_pubmed_url_without_doi(fake_http, monkeypatch):
    def handler(request):
        body = {
            "hitCount": 1,
            "resultList": {"result": [{"pmid": "12345678", "title": "No DOI here"}]},
        }
        return httpx.Response(200, json=body)

    monkeypatch.setattr(
        cx.httpx, "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(handler)),
    )
    result = cx.europepmc_search("x")
    assert result.data["papers"][0]["url"] == "https://pubmed.ncbi.nlm.nih.gov/12345678/"


def test_clinicaltrials_rows_are_labelled_unproven(fake_http):
    """A registered trial is not evidence and must say so on every row."""
    result = cx.clinicaltrials_search("atopic dermatitis", page_size=2)
    assert result.ok
    trials = result.data["trials"]
    assert len(trials) == 2
    for trial in trials:
        assert trial["evidence_status"].startswith("registered, not published")
        assert trial["evidence_status_fa"]
        assert trial["nct_id"].startswith("NCT")


def test_clinicaltrials_extracts_phase_and_sponsor(fake_http):
    result = cx.clinicaltrials_search("atopic dermatitis")
    first = result.data["trials"][0]
    assert first["phase"] == "PHASE3"
    assert first["sponsor"] == "Sanofi"
    assert first["interventions"] == ["Amlitelimab"]
    assert first["url"] == "https://clinicaltrials.gov/study/NCT06181435"


# --------------------------------------------------------------------------- #
# 3. Failures are declared, never dressed up
# --------------------------------------------------------------------------- #

def test_http_error_becomes_a_structured_failure(fake_http, monkeypatch):
    monkeypatch.setattr(
        cx.httpx, "Client",
        lambda *a, **k: _REAL_CLIENT(
            transport=httpx.MockTransport(lambda r: httpx.Response(503))
        ),
    )
    result = cx.openfda_label("dupilumab")
    assert result.ok is False
    assert result.data is None
    assert "503" in result.error
    assert result.latency_ms >= 0


def test_transport_error_becomes_a_structured_failure(fake_http, monkeypatch):
    def boom(request):
        raise httpx.ConnectError("TLS/SSL connection has been closed")

    monkeypatch.setattr(
        cx.httpx, "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(boom)),
    )
    result = cx.europepmc_search("psoriasis")
    assert result.ok is False
    assert result.data is None
    assert "ConnectError" in result.error


def test_malformed_json_does_not_raise(fake_http, monkeypatch):
    monkeypatch.setattr(
        cx.httpx, "Client",
        lambda *a, **k: _REAL_CLIENT(
            transport=httpx.MockTransport(
                lambda r: httpx.Response(200, content=b"<html>not json</html>")
            )
        ),
    )
    result = cx.pubchem_compound("x")
    assert result.ok is False
    assert result.data is None


def test_as_dict_never_leaks_the_payload(fake_http):
    """The audit representation must not carry the full label around."""
    result = cx.openfda_label("dupilumab")
    as_dict = result.as_dict()
    assert "data" not in as_dict
    assert as_dict["ok"] is True
    assert as_dict["source_id"] == "openfda_label"
    assert as_dict["fetched_at"].endswith("Z")


def test_every_result_carries_a_timestamp(fake_http):
    for result in (
        cx.openfda_label("dupilumab"),
        cx.rxnorm_strengths("hydrocortisone"),
        cx.pubchem_compound("tacrolimus"),
    ):
        assert result.fetched_at.endswith("Z"), "provenance needs a fetch time"


# --------------------------------------------------------------------------- #
# Reachability probe
# --------------------------------------------------------------------------- #

def test_probe_reports_failure_honestly(monkeypatch):
    def boom(request):
        raise httpx.ConnectError("blocked")

    monkeypatch.setattr(
        cx.httpx, "Client",
        lambda *a, **k: _REAL_CLIENT(transport=httpx.MockTransport(boom)),
    )
    rows = cx.probe_sources(only=["openfda_label"])
    assert len(rows) == 1
    assert rows[0]["reachable"] is False
    assert "ConnectError" in rows[0]["error"]
    assert rows[0]["registered_status"] == "api_reachable"


def test_probe_reports_success(fake_http):
    rows = cx.probe_sources(only=["openfda_label", "pubchem"])
    assert {r["source_id"] for r in rows} == {"openfda_label", "pubchem"}
    assert all(r["reachable"] for r in rows)
