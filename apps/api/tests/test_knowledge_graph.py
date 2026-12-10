"""Tests for the knowledge graph and its evidence registry.

These tests exist because the failures that matter here are not crashes. They are
*quiet* failures: a citation that looks plausible, a mechanism chain that reads
well but is clinically wrong, a document labelled a guideline that is actually a
position statement. Each test below pins one of those.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.core.knowledge_graph import (
    TIER_RANK,
    GraphIntegrityError,
    KnowledgeGraph,
    get_graph,
)


@pytest.fixture(scope="module")
def graph() -> KnowledgeGraph:
    return get_graph()


@pytest.fixture(scope="module")
def graph_dir() -> Path:
    from app.core.knowledge_graph import _graph_dir

    return _graph_dir()


# ---------------------------------------------------------------- integrity


def test_graph_loads_and_is_connected(graph: KnowledgeGraph) -> None:
    assert len(graph.nodes) >= 200, "the graph should cover far more than the disease list"
    assert len(graph.edges) >= 300, "edges are what make it a graph rather than a glossary"
    problems = graph.validate()
    assert not problems, f"graph integrity violations: {problems}"


def test_every_edge_cites_registered_verified_evidence(graph: KnowledgeGraph) -> None:
    for edge in graph.edges:
        assert edge.sources, f"edge {edge.source}->{edge.target} cites nothing"
        for source in edge.sources:
            assert source in graph.evidence, (
                f"edge {edge.source}->{edge.target} cites unregistered document '{source}'"
            )
            document = graph.evidence[source]
            assert document.verified_on, (
                f"document '{source}' has no verification date; it cannot be presented "
                "as evidence"
            )


def test_no_orphan_nodes(graph: KnowledgeGraph) -> None:
    connected: set[str] = set()
    for edge in graph.edges:
        connected.add(edge.source)
        connected.add(edge.target)
    orphans = sorted(set(graph.nodes) - connected)
    assert not orphans, f"nodes defined but never connected: {orphans}"


def test_relationship_kinds_are_declared(graph: KnowledgeGraph) -> None:
    for edge in graph.edges:
        assert edge.kind in graph.edge_kinds, f"undeclared relationship kind '{edge.kind}'"


# ---------------------------------------------------------------- evidence honesty


def test_every_document_is_traceable(graph: KnowledgeGraph) -> None:
    """A citation without a DOI, PMID, or explicit note is not traceable."""
    for doc in graph.evidence.values():
        assert doc.url.startswith("https://"), f"{doc.id}: no https source URL"
        assert doc.doi or doc.pmid, f"{doc.id}: has neither a DOI nor a PMID"
        assert doc.verified_on, f"{doc.id}: never verified"


def test_dois_are_well_formed(graph: KnowledgeGraph) -> None:
    # 10.<registrant>/<suffix>. This catches typos and truncated identifiers.
    pattern = re.compile(r"^10\.\d{4,9}/\S+$")
    for doc in graph.evidence.values():
        if doc.doi:
            assert pattern.match(doc.doi), f"{doc.id}: malformed DOI {doc.doi!r}"


def test_pmids_are_numeric(graph: KnowledgeGraph) -> None:
    for doc in graph.evidence.values():
        if doc.pmid:
            assert doc.pmid.isdigit(), f"{doc.id}: PMID {doc.pmid!r} is not numeric"


def test_guideline_documents_are_labelled_as_guidelines(graph: KnowledgeGraph) -> None:
    """Guard against authority inflation.

    A position statement or scientific statement must not be presented as a
    clinical practice guideline, because the interface ranks them differently and
    a reader is entitled to know which one they are looking at.
    """
    for doc in graph.evidence.values():
        title = doc.title_en.lower()
        if doc.type == "guideline":
            assert "position statement" not in title
            assert "scientific statement" not in title
        if "position statement" in title:
            assert doc.type == "position_statement", (
                f"{doc.id} is titled a position statement but typed {doc.type!r}"
            )


def test_known_traps_are_recorded(graph: KnowledgeGraph) -> None:
    """Three specific errors this project has already made once.

    Each was caught by verifying against the publisher. Pinning them keeps a
    future edit from quietly reintroducing them.
    """
    htn = graph.evidence["esh-htn-2023"]
    assert htn.society == "ESH"
    assert "Journal of Hypertension" in htn.journal
    assert "not" in htn.notes_en.lower() and "esc" in htn.notes_en.lower(), (
        "the ESH guideline's record must keep the note distinguishing it from ESC"
    )

    takotsubo = graph.evidence["hfa-takotsubo-2016"]
    assert takotsubo.type == "position_statement"
    assert "Heart Failure" in takotsubo.journal

    # There is no separate 2023 HCM guideline; it is embedded in the
    # cardiomyopathy guideline. The registry must not invent one.
    ids = set(graph.evidence)
    assert "esc-hcm-2023" not in ids, "no standalone 2023 HCM guideline exists"
    assert "esc-cardiomyopathy-2023" in ids


def test_gaps_are_stated_not_hidden(graph: KnowledgeGraph) -> None:
    """The platform must be able to enumerate what it does not yet cover."""
    assert graph.gaps, "the evidence registry must admit its gaps"
    gap_ids = {gap["id"] for gap in graph.gaps}
    assert "gap-trials" in gap_ids, (
        "the registry cites guidelines only, and must say so rather than implying "
        "trial-level provenance"
    )


# ---------------------------------------------------------------- traversal


def test_mechanism_chain_hypertension_to_hfpef(graph: KnowledgeGraph) -> None:
    """The worked example from the specification, pinned as a test.

    The point is not that a path exists — a single risk-factor edge would satisfy
    that — but that the engine finds the *explanatory* path.
    """
    result = graph.explain_path("rf:hypertension", "disease:hfpef")
    assert result is not None
    intermediate = [step["to"]["id"] for step in result["steps"][:-1]]
    assert "mech:lv-hypertrophy" in intermediate, (
        "hypertension reaches HFpEF through hypertrophy; the engine returned a path "
        f"that skipped it: {intermediate}"
    )
    assert result["hops"] >= 2, "a single edge is an assertion, not a mechanism"


def test_mechanism_chain_atherosclerosis_to_stemi(graph: KnowledgeGraph) -> None:
    result = graph.explain_path("mech:atherosclerosis", "disease:stemi")
    assert result is not None
    visited = [step["to"]["id"] for step in result["steps"]]
    for required in ("mech:plaque-rupture", "mech:coronary-thrombosis"):
        assert required in visited, (
            f"the canonical ACS cascade must include {required}; got {visited}"
        )


def test_mechanism_chain_af_to_stroke(graph: KnowledgeGraph) -> None:
    """AF causes stroke through the left atrial appendage, not directly."""
    result = graph.explain_path("disease:af", "comp:stroke")
    assert result is not None
    visited = [step["to"]["id"] for step in result["steps"]]
    assert "mech:la-appendage-thrombus" in visited
    assert result["weakest_tier"] in TIER_RANK


def test_mechanisms_do_not_pass_through_drugs_or_procedures(graph: KnowledgeGraph) -> None:
    """A treatment is never a step *inside* a pathophysiology chain.

    This was a real defect: hypertrophic cardiomyopathy reached sudden cardiac
    death via 'beta-blocker', because the drug acted on the sympathetic nervous
    system, which in turn was a step toward heart failure. Every edge was true and
    the answer was nonsense.
    """
    pairs = [
        ("disease:hcm", "comp:scd"),
        ("disease:hfref", "comp:scd"),
        ("disease:af", "disease:hfref"),
        ("disease:stemi", "comp:cardiogenic-shock"),
        ("disease:long-qt", "comp:scd"),
    ]
    for start, goal in pairs:
        result = graph.explain_path(start, goal)
        assert result is not None, f"no path {start} -> {goal}"
        for step in result["steps"][:-1]:
            assert step["to"]["kind"] not in {"drug_class", "procedure"}, (
                f"{start} -> {goal} routed through {step['to']['id']}, which is a therapy, "
                "not a mechanism"
            )


def test_paths_state_their_weakest_link(graph: KnowledgeGraph) -> None:
    result = graph.explain_path("rf:hypertension", "disease:hfpef")
    assert result is not None
    assert result["weakest_tier"] in TIER_RANK
    assert result["caveat_en"], "a chain without a stated caveat reads as proof"
    assert result["caveat_fa"], "the caveat must exist in both languages"


def test_unreachable_pair_returns_none_rather_than_inventing_a_route(
    graph: KnowledgeGraph,
) -> None:
    """No path must be reported as no path."""
    assert graph.explain_path("disease:af", "anatomy:pericardium", max_hops=1) is None


def test_focus_view_is_bounded(graph: KnowledgeGraph) -> None:
    view = graph.focus("disease:hfpef", depth=1)
    assert view["nodes"], "a focus view must contain at least the node itself"
    assert len(view["nodes"]) < len(graph.nodes), "a depth-1 view must not return the whole graph"
    ids = {n["id"] for n in view["nodes"]}
    assert view["focus"]["id"] in ids
    for edge in view["edges"]:
        assert edge["source"] in ids and edge["target"] in ids


def test_search_finds_both_languages(graph: KnowledgeGraph) -> None:
    assert graph.search("hypertrophy")
    assert graph.search("هیپرتروفی")


def test_downstream_of_hypertension_includes_hypertrophy(graph: KnowledgeGraph) -> None:
    reachable = dict(graph.downstream("rf:hypertension", max_depth=2))
    assert "mech:lv-hypertrophy" in reachable


# ---------------------------------------------------------------- loading contract


def test_graph_refuses_to_load_a_citation_that_does_not_resolve(
    graph_dir: Path, tmp_path: Path
) -> None:
    """A broken citation is an integrity error, not a warning.

    Silently dropping an edge with a bad source would hide exactly the bug this
    system exists to prevent.
    """
    raw = json.loads((graph_dir / "cardiograph.json").read_text(encoding="utf-8"))
    evidence = json.loads((graph_dir / "evidence.json").read_text(encoding="utf-8"))

    raw["edges"][0]["sources"] = ["a-document-that-does-not-exist"]
    (tmp_path / "cardiograph.json").write_text(json.dumps(raw), encoding="utf-8")
    (tmp_path / "evidence.json").write_text(json.dumps(evidence), encoding="utf-8")

    graph = KnowledgeGraph.load(tmp_path)
    problems = graph.validate()
    assert "unknown_source" in problems
    assert problems["unknown_source"]


def test_graph_exposes_its_version_and_review_state(graph: KnowledgeGraph) -> None:
    stats = graph.stats()
    assert stats["version"]
    assert stats["review_status"]
    # Honesty: this content has not been signed off by a clinician yet.
    assert "seeded" in stats["review_status"] or "review" in stats["review_status"]


def test_every_node_kind_is_used_or_documented(graph: KnowledgeGraph) -> None:
    declared = set(graph.node_kinds)
    used = {node.kind for node in graph.nodes.values()}
    unused = declared - used
    assert not unused, f"declared node kinds with no nodes: {unused}"


# ---------------------------------------------------------------- HTTP surface


def test_graph_endpoints_serve_the_real_graph() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)

    stats = client.get("/api/v1/graph/stats")
    assert stats.status_code == 200
    assert stats.json()["nodes"] == len(get_graph().nodes)

    schema = client.get("/api/v1/graph/schema")
    assert schema.status_code == 200
    assert "evidence_tiers" in schema.json()

    node = client.get("/api/v1/graph/nodes/disease:hfpef")
    assert node.status_code == 200
    # Both directions must be visible: "what causes this" and "what this causes".
    body = node.json()
    assert body["outgoing"] or body["incoming"]

    path = client.get("/api/v1/graph/path", params={"start": "rf:hypertension", "goal": "disease:hfpef"})
    assert path.status_code == 200
    payload = path.json()
    assert payload["found"] is True
    assert payload["steps"]
    assert payload["caveat_fa"]


def test_graph_endpoints_reject_unknown_identifiers() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    assert client.get("/api/v1/graph/nodes/not-a-node").status_code == 404
    assert client.get("/api/v1/graph/focus/not-a-node").status_code == 404
    assert client.get("/api/v1/graph/evidence/not-a-document").status_code == 404


def test_path_without_route_says_so_instead_of_guessing() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    response = client.get(
        "/api/v1/graph/path",
        params={"start": "disease:af", "goal": "anatomy:pericardium", "max_hops": 1},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["found"] is False
    assert body["message_fa"]


def test_evidence_endpoint_reports_what_each_document_supports() -> None:
    from fastapi.testclient import TestClient

    from app.main import app

    client = TestClient(app)
    response = client.get("/api/v1/graph/evidence/esc-hf-2021")
    assert response.status_code == 200
    body = response.json()
    assert body["document"]["doi"] == "10.1093/eurheartj/ehab368"
    assert body["supports_edges"] > 0, "a registered guideline should back at least one edge"
    assert "doi:" in body["citation_en"]
