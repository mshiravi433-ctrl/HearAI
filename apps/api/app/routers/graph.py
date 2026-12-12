"""Knowledge graph and evidence registry API.

Every response that describes a medical relationship carries the documents that
support it, because a relationship without provenance is a rumour. The endpoints
are deliberately read-only: the reviewed JSON under `data/graph` is the source of
truth, and it changes through pull requests where a clinician can see the diff.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from app.core.guidelines import get_comparator
from app.core.knowledge_graph import get_graph

router = APIRouter(prefix="/graph", tags=["graph"])


def _audit(request: Request, action: str, detail: dict[str, Any] | None = None) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail or {})


@router.get("/stats")
def graph_stats() -> dict[str, Any]:
    """Size, composition and provenance coverage of the graph."""
    return get_graph().stats()


@router.get("/schema")
def graph_schema() -> dict[str, Any]:
    """The declared vocabulary: node kinds, relationship kinds, evidence tiers.

    Exposed so the client renders labels from the data rather than duplicating
    them, and so a reviewer can see what the graph claims to be able to express.
    """
    graph = get_graph()
    return {
        "node_kinds": graph.node_kinds,
        "edge_kinds": graph.edge_kinds,
        "evidence_tiers": graph.tiers,
        "certainty_levels": graph.certainties,
        "version": graph.version,
        "review_status": graph.review_status,
    }


@router.get("/nodes")
def list_nodes(
    kind: str | None = Query(None, description="Filter by node kind, e.g. mechanism"),
    q: str | None = Query(None, min_length=1, description="Search both languages"),
    limit: int = Query(200, ge=1, le=500),
) -> dict[str, Any]:
    graph = get_graph()
    if q:
        nodes = graph.search(q, limit=limit)
    else:
        nodes = [n for n in graph.nodes.values() if kind is None or n.kind == kind]
        nodes.sort(key=lambda n: n.en)
        nodes = nodes[:limit]
    return {
        "count": len(nodes),
        "nodes": [n.to_dict() for n in nodes],
    }


@router.get("/nodes/{node_id}")
def get_node(node_id: str, request: Request) -> dict[str, Any]:
    """A node with every relationship touching it, in both directions."""
    graph = get_graph()
    node = graph.node(node_id)
    if node is None:
        raise HTTPException(status_code=404, detail=f"unknown node '{node_id}'")
    _audit(request, "graph.node", {"node": node_id})

    edges = graph.neighbours(node_id)
    return {
        "node": node.to_dict(),
        "outgoing": [e.to_dict() for e in graph.outgoing(node_id)],
        "incoming": [
            e.to_dict(graph.evidence) for e in graph.incoming(node_id)
        ],
        "edge_count": len(edges),
    }


@router.get("/focus/{node_id}")
def focus(node_id: str, depth: int = Query(1, ge=1, le=3)) -> dict[str, Any]:
    """A node and its neighbourhood, shaped for the force-directed view."""
    graph = get_graph()
    try:
        return graph.focus(node_id, depth=depth)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=f"unknown node '{node_id}'") from exc


@router.get("/path")
def path(
    start: str = Query(..., description="Node id or slug"),
    goal: str = Query(..., description="Node id or slug"),
    max_hops: int = Query(5, ge=1, le=8),
    mode: str = Query("mechanism", pattern="^(mechanism|shortest)$"),
) -> dict[str, Any]:
    """Trace how one entity leads to another, with the evidence for every step.

    `mode=mechanism` prefers the route that explains *how* (hypertension →
    hypertrophy → diastolic dysfunction → HFpEF); `mode=shortest` returns the
    fewest hops. Both report the weakest link in the chain, because a chain is
    only as trustworthy as its least-supported step.
    """
    graph = get_graph()
    start_id = start if start in graph.nodes else getattr(graph.by_slug(start), "id", None)
    goal_id = goal if goal in graph.nodes else getattr(graph.by_slug(goal), "id", None)
    if start_id is None:
        raise HTTPException(status_code=404, detail=f"unknown start '{start}'")
    if goal_id is None:
        raise HTTPException(status_code=404, detail=f"unknown goal '{goal}'")

    result = graph.explain_path(
        start_id, goal_id, max_hops=max_hops, mechanism=(mode == "mechanism")
    )
    if result is None:
        return {
            "found": False,
            "start": start_id,
            "goal": goal_id,
            "message_en": (
                "No chain of established relationships connects these two entities "
                f"within {max_hops} steps. The platform does not synthesise one."
            ),
            "message_fa": (
                f"هیچ زنجیره‌ای از روابط موجود این دو را در {max_hops} گام به هم متصل نمی‌کند. "
                "پلتفرم زنجیره ساختگی نمی‌سازد."
            ),
        }
    return {"found": True, **result}


@router.get("/downstream/{node_id}")
def downstream(
    node_id: str,
    depth: int = Query(2, ge=1, le=4),
) -> dict[str, Any]:
    """What this entity can lead to, following causal relationships forward."""
    graph = get_graph()
    if node_id not in graph.nodes:
        raise HTTPException(status_code=404, detail=f"unknown node '{node_id}'")
    reached = graph.downstream(node_id, max_depth=depth)
    return {
        "node": node_id,
        "depth": depth,
        "results": [
            {"node": graph.nodes[target].to_dict(), "distance": distance}
            for target, distance in reached
            if target in graph.nodes
        ],
    }


@router.get("/upstream/{node_id}")
def upstream(node_id: str, depth: int = Query(2, ge=1, le=4)) -> dict[str, Any]:
    """What can produce this entity."""
    graph = get_graph()
    if node_id not in graph.nodes:
        raise HTTPException(status_code=404, detail=f"unknown node '{node_id}'")
    reached = graph.upstream(node_id, max_depth=depth)
    return {
        "node": node_id,
        "depth": depth,
        "results": [
            {"node": graph.nodes[target].to_dict(), "distance": distance}
            for target, distance in reached
            if target in graph.nodes
        ],
    }


# ------------------------------------------------------------------ evidence


@router.get("/evidence")
def list_evidence(
    q: str | None = Query(None, description="Match title, society or topic"),
    topic: str | None = Query(None),
) -> dict[str, Any]:
    """The full registry of verified documents."""
    graph = get_graph()
    documents = list(graph.evidence.values())
    if q:
        needle = q.lower()
        documents = [
            d
            for d in documents
            if needle in d.title_en.lower()
            or needle in d.title_fa.lower()
            or needle in d.society.lower()
        ]
    if topic:
        documents = [d for d in documents if topic in d.topics]
    documents.sort(key=lambda d: (-d.year, d.short_en))
    return {
        "count": len(documents),
        "documents": [d.to_dict() for d in documents],
        "gaps": graph.gaps,
        "registry_note_en": (
            "Only documents verified against the publisher or PubMed are listed. "
            "Full text is not mirrored; each entry links to the publisher."
        ),
        "registry_note_fa": (
            "فقط اسنادی فهرست شده‌اند که در برابر ناشر یا PubMed تأیید شده‌اند. "
            "متن کامل بازنشر نمی‌شود و هر مدخل به ناشر پیوند دارد."
        ),
    }


@router.get("/evidence/{document_id}")
def get_evidence(document_id: str) -> dict[str, Any]:
    graph = get_graph()
    document = graph.evidence.get(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail=f"unknown document '{document_id}'")

    # Which relationships does this document actually support?
    supported = [
        e
        for e in graph.edges
        if document_id in e.sources
    ]
    return {
        "document": document.to_dict(),
        "citation_en": document.citation("en"),
        "citation_fa": document.citation("en"),
        "supports_edges": len(supported),
        "edges": [e.to_dict() for e in supported[:50]],
    }


@router.get("/gaps")
def gaps() -> dict[str, Any]:
    """What this platform knows it does not yet cover.

    Published as a first-class endpoint rather than a footnote: a reference work
    that cannot list its own holes should not be trusted about its contents.
    """
    graph = get_graph()
    return {"count": len(graph.gaps), "gaps": graph.gaps}


# ------------------------------------------------------- guideline comparison


@router.get("/guidelines/compare")
def list_comparisons() -> dict[str, Any]:
    """ESC vs ACC/AHA comparisons, with coverage stated up front.

    `fully_compared` is the honest headline number. A caller that renders the
    list without reading the summary will still see an explicit status on every
    row, which is the point.
    """
    comparator = get_comparator()
    evidence = get_graph().evidence
    return {
        "summary": comparator.summarise(),
        "comparisons": [c.to_dict(evidence) for c in comparator.list()],
        "class_systems": comparator.class_systems,
    }


@router.get("/guidelines/compare/{comparison_id}")
def get_comparison(comparison_id: str) -> dict[str, Any]:
    comparator = get_comparator()
    comparison = comparator.get(comparison_id)
    if comparison is None:
        raise HTTPException(status_code=404, detail=f"unknown comparison '{comparison_id}'")
    return comparison.to_dict(get_graph().evidence)
