"""CARDIOAI knowledge graph — loading, validation, traversal.

Design decisions that matter
----------------------------

**In-memory, not a graph database.** The curated graph is on the order of a few
hundred nodes. Neo4j would add an operational dependency, a network hop and a
second source of truth for data that fits in a few hundred kilobytes of JSON that
reviewed in pull requests. The adjacency structures here are the same ones a
graph database would maintain; swapping the storage layer later does not change
this module's contract.

**Provenance is not optional.** Every edge must cite at least one document id
that exists in the evidence registry. `validate()` returns the violations rather
than silently dropping bad edges, because a graph with quietly missing evidence is
more dangerous than one that refuses to load.

**Direction is not assumed.** Relationships are stored once and queried in both
directions. `leads_to` and `results_from` are inverses of one another, so the
engine derives the reverse label instead of requiring the data to state every
edge twice (and eventually drift out of sync).

**No path is presented without its weakest link.** A chain through the graph is
only as trustworthy as its least-supported step, so `explain_path()` reports the
weakest tier and certainty along the route instead of the average.
"""

from __future__ import annotations

import json
from collections import deque
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

# --------------------------------------------------------------------------- data

_HERE = Path(__file__).resolve()

GRAPH_FILE = "cardiograph.json"
EVIDENCE_FILE = "evidence.json"

#: Tier ordering, most to least supported. Used to find the weakest link in a path.
TIER_RANK = {"established": 3, "supported": 2, "emerging": 1, "hypothesis": 0}
CERTAINTY_RANK = {"causal": 2, "mechanistic": 2, "associational": 1}


class GraphIntegrityError(RuntimeError):
    """Raised when the graph cannot be loaded without violating its contract."""


def _graph_dir() -> Path:
    """Locate `data/graph` without hard-coding how deep this module sits.

    The API runs from `apps/api` in development and from the repository root on a
    serverless host, and the bundler does not promise the same directory depth in
    both. Walking up from this file and stopping at the first `data/graph` is the
    only arrangement that survives both without a configuration knob.
    """
    for base in _HERE.parents:
        candidate = base / "data" / "graph"
        if candidate.is_dir():
            return candidate
    candidate = Path.cwd() / "data" / "graph"
    if candidate.is_dir():
        return candidate
    raise GraphIntegrityError(
        "data/graph was not found by walking up from "
        f"{_HERE}. The knowledge graph is loaded from the repository root so that it "
        "can be reviewed like any other source file."
    )


@dataclass(frozen=True)
class EvidenceDocument:
    id: str
    type: str
    society: str
    title_en: str
    title_fa: str
    short_en: str
    short_fa: str
    journal: str
    year: int
    doi: str | None
    pmid: str | None
    url: str
    first_author: str
    access: str
    verified_on: str | None
    topics: tuple[str, ...] = ()
    notes_en: str = ""
    notes_fa: str = ""
    has_corrigendum: bool = False
    corrigendum_doi: str | None = None
    volume: str = ""
    issue: str = ""
    pages: str = ""

    @property
    def is_guideline(self) -> bool:
        return self.type in {"guideline", "focused_update"}

    def citation(self, lang: str = "en") -> str:
        """A citation string in a form a reader could actually look up."""
        title = self.title_en if lang == "en" else self.title_fa
        where = f"{self.journal} {self.year}"
        if self.volume:
            where += f";{self.volume}"
            if self.issue:
                where += f"({self.issue})"
        if self.pages:
            where += f":{self.pages}"
        parts = [f"{self.first_author}. {title}. {where}."]
        if self.doi:
            parts.append(f"doi:{self.doi}")
        if self.pmid:
            parts.append(f"PMID {self.pmid}")
        return " ".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "type": self.type,
            "society": self.society,
            "title_en": self.title_en,
            "title_fa": self.title_fa,
            "short_en": self.short_en,
            "short_fa": self.short_fa,
            "journal": self.journal,
            "year": self.year,
            "volume": self.volume,
            "issue": self.issue,
            "pages": self.pages,
            "doi": self.doi,
            "pmid": self.pmid,
            "url": self.url,
            "first_author": self.first_author,
            "access": self.access,
            "verified_on": self.verified_on,
            "topics": list(self.topics),
            "notes_en": self.notes_en,
            "notes_fa": self.notes_fa,
            "has_corrigendum": self.has_corrigendum,
            "corrigendum_doi": self.corrigendum_doi,
            "is_guideline": self.is_guideline,
        }


@dataclass(frozen=True)
class GraphNode:
    id: str
    kind: str
    en: str
    fa: str
    slug: str = ""
    seed_ref: str = ""

    def label(self, lang: str = "en") -> str:
        return self.en if lang == "en" else self.fa

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "en": self.en,
            "fa": self.fa,
            "slug": self.slug,
            "seed_ref": self.seed_ref,
        }


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    kind: str
    tier: str
    certainty: str
    sources: tuple[str, ...]
    #: Set when the edge is being presented in the reverse of its stored
    #: direction, so callers can render the correct label.
    reversed: bool = False

    @property
    def weakest_rank(self) -> int:
        return min(TIER_RANK.get(self.tier, 0), CERTAINTY_RANK.get(self.certainty, 0))

    def to_dict(self, evidence: dict[str, EvidenceDocument] | None = None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "source": self.source,
            "target": self.target,
            "kind": self.kind,
            "tier": self.tier,
            "certainty": self.certainty,
            "sources": list(self.sources),
            "reversed": self.reversed,
        }
        if evidence is not None:
            payload["evidence"] = [
                evidence[s].to_dict() for s in self.sources if s in evidence
            ]
        return payload


@dataclass
class GraphPath:
    """A chain of nodes and the edges that connect them."""

    nodes: list[str]
    edges: list[GraphEdge] = field(default_factory=list)

    @property
    def length(self) -> int:
        return len(self.edges)

    @property
    def weakest_tier(self) -> str:
        if not self.edges:
            return "established"
        return min(self.edges, key=lambda e: e.weakest_rank).tier

    @property
    def weakest_certainty(self) -> str:
        if not self.edges:
            return "mechanistic"
        order = {"associational": 1, "mechanistic": 2, "causal": 2}
        return min(self.edges, key=lambda e: order.get(e.certainty, 0)).certainty

    def to_dict(self) -> dict[str, Any]:
        return {
            "nodes": list(self.nodes),
            "edges": [e.to_dict() for e in self.edges],
            "length": self.length,
            "weakest_tier": self.weakest_tier,
            "weakest_certainty": self.weakest_certainty,
        }


class KnowledgeGraph:
    """A curated, versioned, provenance-bearing cardiovascular graph."""

    def __init__(self, raw: dict[str, Any], evidence: dict[str, EvidenceDocument]):
        self.raw = raw
        self.evidence = evidence
        self.version: str = raw.get("version", "0")
        self.review_status: str = raw.get("review_status", "unknown")
        self.last_reviewed: str | None = raw.get("last_reviewed")
        self.node_kinds: dict[str, dict[str, str]] = raw.get("node_kinds", {})
        self.edge_kinds: dict[str, dict[str, str]] = raw.get("edge_kinds", {})
        self.tiers: dict[str, dict[str, str]] = raw.get("evidence_tiers", {})
        self.certainties: dict[str, dict[str, str]] = raw.get("certainty_levels", {})

        self.nodes: dict[str, GraphNode] = {}
        for entry in raw.get("nodes", []):
            node = GraphNode(
                id=entry["id"],
                kind=entry["kind"],
                en=entry["en"],
                fa=entry.get("fa", entry["en"]),
                slug=entry.get("slug", ""),
                seed_ref=entry.get("seed_ref", ""),
            )
            self.nodes[node.id] = node

        self.edges: list[GraphEdge] = []
        self._out: dict[str, list[int]] = {}
        self._in: dict[str, list[int]] = {}
        for entry in raw.get("edges", []):
            edge = GraphEdge(
                source=entry["from"],
                target=entry["to"],
                kind=entry["kind"],
                tier=entry.get("tier", "hypothesis"),
                certainty=entry.get("certainty", "associational"),
                sources=tuple(entry.get("sources", ())),
            )
            position = len(self.edges)
            self.edges.append(edge)
            self._out.setdefault(edge.source, []).append(position)
            self._in.setdefault(edge.target, []).append(position)

        self.gaps: list[dict[str, str]] = raw.get("gaps", []) or []

    # ------------------------------------------------------------------ loading

    @classmethod
    def load(cls, graph_dir: Path | None = None) -> KnowledgeGraph:
        directory = graph_dir or _graph_dir()
        with (directory / GRAPH_FILE).open(encoding="utf-8") as handle:
            raw = json.load(handle)
        with (directory / EVIDENCE_FILE).open(encoding="utf-8") as handle:
            evidence_raw = json.load(handle)

        documents: dict[str, EvidenceDocument] = {}
        for entry in evidence_raw.get("documents", []):
            doc = EvidenceDocument(
                id=entry["id"],
                type=entry["type"],
                society=entry["society"],
                title_en=entry["title_en"],
                title_fa=entry.get("title_fa", entry["title_en"]),
                short_en=entry.get("short_en", entry["title_en"]),
                short_fa=entry.get("short_fa", entry.get("title_fa", entry["title_en"])),
                journal=entry["journal"],
                year=entry["year"],
                doi=entry.get("doi"),
                pmid=entry.get("pmid"),
                url=entry["url"],
                first_author=entry.get("first_author", ""),
                access=entry.get("access", "unknown"),
                verified_on=entry.get("verified_on"),
                topics=tuple(entry.get("topics", ())),
                notes_en=entry.get("notes_en", ""),
                notes_fa=entry.get("notes_fa", ""),
                has_corrigendum=bool(entry.get("has_corrigendum", False)),
                corrigendum_doi=entry.get("corrigendum_doi"),
                volume=str(entry.get("volume", "")),
                issue=str(entry.get("issue", "")),
                pages=str(entry.get("pages", "")),
            )
            documents[doc.id] = doc

        graph = cls(raw, documents)
        # The gaps live in the evidence file, not the graph file.
        graph.gaps = evidence_raw.get("gaps", []) or []
        return graph

    # --------------------------------------------------------------- validation

    def validate(self) -> dict[str, list[str]]:
        """Check the invariants the graph claims to satisfy.

        Returns a mapping of problem class to a list of human-readable
        descriptions. An empty mapping means the graph is sound. Callers decide
        whether a given problem is fatal — the tests treat any problem as fatal.
        """
        problems: dict[str, list[str]] = {
            "unknown_node": [],
            "unknown_source": [],
            "no_source": [],
            "bad_kind": [],
            "bad_tier": [],
            "bad_certainty": [],
            "dangling_edge_kind": [],
            "duplicate_node": [],
            "orphan_node": [],
            "self_loop": [],
            "unverified_source": [],
        }

        for edge_index, edge in enumerate(self.edges):
            label = f"edge {edge_index} ({edge.source} --{edge.kind}--> {edge.target})"
            if edge.source not in self.nodes:
                problems["unknown_node"].append(f"{label}: source node missing")
            if edge.target not in self.nodes:
                problems["unknown_node"].append(f"{label}: target node missing")
            if edge.source == edge.target:
                problems["self_loop"].append(label)
            if edge.kind not in self.edge_kinds:
                problems["dangling_edge_kind"].append(f"{label}: unknown relationship kind")
            if edge.tier not in self.tiers:
                problems["bad_tier"].append(f"{label}: tier '{edge.tier}' is not declared")
            if edge.certainty not in self.certainties:
                problems["bad_certainty"].append(
                    f"{label}: certainty '{edge.certainty}' is not declared"
                )
            if not edge.sources:
                problems["no_source"].append(f"{label}: cites no evidence")
            for source in edge.sources:
                if source not in self.evidence:
                    problems["unknown_source"].append(f"{label}: cites unknown document '{source}'")
                elif not self.evidence[source].verified_on:
                    problems["unverified_source"].append(
                        f"{label}: cites '{source}', which has no verification date"
                    )

        seen: set[str] = set()
        for node in self.nodes.values():
            if node.id in seen:
                problems["duplicate_node"].append(node.id)
            seen.add(node.id)
            if node.kind not in self.node_kinds:
                problems["bad_kind"].append(f"{node.id}: kind '{node.kind}' is not declared")

        connected: set[str] = set()
        for edge in self.edges:
            connected.add(edge.source)
            connected.add(edge.target)
        for node_id in self.nodes:
            if node_id not in connected:
                problems["orphan_node"].append(node_id)

        return {key: value for key, value in problems.items() if value}

    # --------------------------------------------------------------- querying

    def node(self, node_id: str) -> GraphNode | None:
        return self.nodes.get(node_id)

    def by_slug(self, slug: str) -> GraphNode | None:
        for node in self.nodes.values():
            if node.slug and node.slug == slug:
                return node
        return None

    def outgoing(self, node_id: str, kinds: Iterable[str] | None = None) -> list[GraphEdge]:
        wanted = set(kinds) if kinds else None
        result = []
        for position in self._out.get(node_id, ()):
            edge = self.edges[position]
            if wanted is None or edge.kind in wanted:
                result.append(edge)
        return result

    def incoming(self, node_id: str, kinds: Iterable[str] | None = None) -> list[GraphEdge]:
        """Edges pointing at this node, labelled in their inverse direction."""
        wanted = set(kinds) if kinds else None
        result = []
        for position in self._in.get(node_id, ()):
            edge = self.edges[position]
            # The inverse of an edge reads in the opposite direction, so an
            # edge stored as A --caused_by--> B comes back as B --causes--> A.
            # Filtering on the stored kind would silently drop exactly the
            # edges a caller asking for "causes" wants, so the filter has to
            # be applied to the inverse, after it is computed.
            inverse = self.edge_kinds.get(edge.kind, {}).get("inverse", edge.kind)
            if wanted is not None and inverse not in wanted:
                continue
            result.append(
                GraphEdge(
                    source=edge.target,
                    target=edge.source,
                    kind=inverse,
                    tier=edge.tier,
                    certainty=edge.certainty,
                    sources=edge.sources,
                    reversed=True,
                )
            )
        return result

    def neighbours(self, node_id: str, kinds: Iterable[str] | None = None) -> list[GraphEdge]:
        """Every relationship touching this node, in the direction that reads
        correctly from the node's own point of view."""
        return self.outgoing(node_id, kinds) + self.incoming(node_id, kinds)

    def shortest_path(self, start: str, goal: str, max_hops: int = 6) -> GraphPath | None:
        """Breadth-first search over the undirected view of the graph.

        Undirected because a clinician asking "how does hypertension get to
        HFpEF" does not care which way an edge was authored. The returned edges
        carry their display direction.
        """
        if start not in self.nodes or goal not in self.nodes:
            return None
        if start == goal:
            return GraphPath(nodes=[start], edges=[])

        queue: deque[tuple[str, list[str], list[GraphEdge]]] = deque([(start, [start], [])])
        visited = {start}
        while queue:
            current, path_nodes, path_edges = queue.popleft()
            if len(path_edges) >= max_hops:
                continue
            for edge in self.neighbours(current):
                nxt = edge.target
                if nxt in visited:
                    continue
                next_nodes = path_nodes + [nxt]
                next_edges = path_edges + [edge]
                if nxt == goal:
                    return GraphPath(nodes=next_nodes, edges=next_edges)
                visited.add(nxt)
                queue.append((nxt, next_nodes, next_edges))
        return None

    def mechanism_path(
        self, start: str, goal: str, max_hops: int = 5
    ) -> GraphPath | None:
        """Find the most explanatory route, not merely the shortest one.

        A one-hop edge saying "hypertension is a risk factor for HFpEF" is true
        and useless: it hides the mechanism. This search scores a route by how
        many *mechanistic* steps it contains, then by how short it is. That is
        what makes the answer to "how does hypertension cause HFpEF" read as
        LVH -> diastolic dysfunction -> HFpEF rather than a single assertion.

        The result is still bounded by `max_hops`: the longest honest chain is
        better than an unbounded tour of the graph.
        """
        if start not in self.nodes or goal not in self.nodes:
            return None
        if start == goal:
            return GraphPath(nodes=[start], edges=[])

        # Mechanisms are the middle of a causal explanation. Risk-factor and
        # association edges are context, so they earn less.
        weight = {
            "mechanism": 3.0,
            "pathway": 3.0,
            "gene": 3.0,
            "anatomy": 1.5,
            "biomarker": 1.5,
            "ecg_finding": 1.5,
            "echo_finding": 1.5,
            "imaging_finding": 1.5,
            "sign": 1.0,
            "symptom": 1.0,
            "complication": 1.5,
            "procedure": 1.0,
            "drug_class": 1.0,
            "risk_factor": 0.4,
            "prognostic_factor": 0.5,
            "disease": 0.8,
            "syndrome": 0.8,
        }

        best: tuple[float, int, list[str], list[GraphEdge]] | None = None

        def walk(current: str, nodes: list[str], edges: list[GraphEdge], score: float) -> None:
            nonlocal best
            if len(edges) > max_hops:
                return
            if current == goal:
                candidate = (score, -len(edges), list(nodes), list(edges))
                if best is None or (candidate[0], candidate[1]) > (best[0], best[1]):
                    best = candidate
                return
            for edge in self.neighbours(current):
                if edge.target in nodes:
                    continue
                node = self.nodes.get(edge.target)
                if node is None:
                    continue

                # A causal explanation follows the direction the mechanism was
                # authored in. Walking an edge backwards flips its meaning: the
                # graph stores "HCM causes LV hypertrophy", and reversing that
                # into "LV hypertrophy is caused by HCM" is only true for one
                # disease out of several that thicken the ventricle. Chaining
                # those reversals produced nonsense such as HCM → sudden death
                # via aortic stenosis. Only symmetric relationships may be
                # traversed against their stored direction.
                symmetric = {
                    "associated_with",
                    "involved_in",
                    "involves",
                    "contains",
                    "located_in",
                }
                if edge.reversed and edge.kind not in symmetric:
                    continue

                # A mechanism does not run through a therapy. "HCM → sudden
                # death" must not route via a beta-blocker, and "HFrEF → sudden
                # death" must not route via ivabradine and a pacemaker node:
                # those are things we do *about* the disease, not steps in it.
                # Drug and procedure nodes are legitimate endpoints (the user
                # asked what treats this) but never stepping stones.
                if node.kind in {"drug_class", "procedure"} and edge.target != goal:
                    continue

                # Reaching the goal along a reversed causal edge asserts the
                # opposite of what the source says. "Type 2 diabetes → HFpEF"
                # was arriving via "STEMI is caused by diabetes": true, and
                # nothing to do with the question. The final step has to follow
                # the authored direction unless the relationship is symmetric.
                if edge.reversed and edge.target == goal and edge.kind not in symmetric:
                    continue
                # Score a route by three things, in this order of importance:
                #
                #  1. Reach the goal. Every hop costs, so a direct true edge
                #     beats a scenic tour. An earlier version rewarded any long
                #     chain of mechanism→mechanism steps and routed hypertrophic
                #     cardiomyopathy to sudden death *through aortic stenosis* —
                #     individually true edges, clinically wrong answer.
                #  2. Causal relationships explain; associations and treatments
                #     are context, not mechanism.
                #  3. Intermediate mechanism nodes add explanatory value — but
                #     only when they are on the way, not as a detour.
                #
                # The hop penalty carries the most weight, the mechanism bonus
                # the least, which is what keeps the answer shortest-path-shaped
                # while still preferring the version that explains *how*.
                hop_penalty = 1.55
                edge_weight = {
                    "causes": 2.2,
                    "leads_to": 2.2,
                    "results_from": 2.0,
                    "caused_by": 2.0,
                    "complicated_by": 1.2,
                    "involves": 1.5,
                    "acts_on": 1.0,
                    "risk_factor_for": 0.7,
                    "associated_with": 0.4,
                    "detected_by": 0.3,
                    "treated_by": 0.25,
                    "treats": 0.25,
                    "predicts": 0.15,
                    "predicted_by": 0.15,
                    "presents_with": 0.2,
                    "symptom_of": 0.2,
                    "located_in": 0.2,
                    "contains": 0.2,
                }
                tier_factor = {
                    "established": 1.0,
                    "supported": 0.7,
                    "emerging": 0.3,
                    "hypothesis": 0.05,
                }
                # Intermediate mechanisms are what make a chain an explanation.
                # Endpoints never earn this bonus, or every route would end on
                # whichever node happened to be typed 'mechanism'.
                mechanism_bonus = (
                    weight.get(node.kind, 0.0) * 0.35
                    if edge.target != goal
                    else 0.0
                )
                step = (
                    edge_weight.get(edge.kind, 0.4)
                    * tier_factor.get(edge.tier, 0.1)
                    + mechanism_bonus
                    - hop_penalty
                )
                nodes.append(edge.target)
                edges.append(edge)
                walk(edge.target, nodes, edges, score + step)
                nodes.pop()
                edges.pop()

        walk(start, [start], [], 0.0)
        if best is None:
            return None
        return GraphPath(nodes=best[2], edges=best[3])

    def all_paths(self, start: str, goal: str, max_hops: int = 4, limit: int = 8) -> list[GraphPath]:
        """Up to `limit` distinct simple paths, shortest first.

        Useful for mechanism explanations that have more than one route — for
        example hypertension reaching heart failure through hypertrophy *and*
        through atrial fibrillation.
        """
        if start not in self.nodes or goal not in self.nodes:
            return []
        found: list[GraphPath] = []

        def walk(current: str, nodes: list[str], edges: list[GraphEdge]) -> None:
            if len(found) >= limit or len(edges) > max_hops:
                return
            if current == goal:
                found.append(GraphPath(nodes=list(nodes), edges=list(edges)))
                return
            for edge in self.neighbours(current):
                if edge.target in nodes:
                    continue
                nodes.append(edge.target)
                edges.append(edge)
                walk(edge.target, nodes, edges)
                nodes.pop()
                edges.pop()

        walk(start, [start], [])
        found.sort(key=lambda path: (path.length, -sum(e.weakest_rank for e in path.edges)))
        return found[:limit]

    def downstream(self, node_id: str, max_depth: int = 2) -> list[tuple[str, int]]:
        """Nodes reachable by following causal relationships outward."""
        causal = {
            "causes",
            "leads_to",
            "risk_factor_for",
            "complicates",
            "results_from",
            "caused_by",
        }
        seen: dict[str, int] = {}
        frontier = [(node_id, 0)]
        while frontier:
            current, depth = frontier.pop(0)
            if depth >= max_depth:
                continue
            for edge in self.outgoing(current, causal):
                if edge.target in seen or edge.target == node_id:
                    continue
                seen[edge.target] = depth + 1
                frontier.append((edge.target, depth + 1))
        return sorted(seen.items(), key=lambda pair: pair[1])

    def upstream(self, node_id: str, max_depth: int = 2) -> list[tuple[str, int]]:
        """Nodes that causally feed into this one."""
        seen: dict[str, int] = {}
        frontier = [(node_id, 0)]
        while frontier:
            current, depth = frontier.pop(0)
            if depth >= max_depth:
                continue
            for edge in self.incoming(current):
                if edge.kind not in {
                    "caused_by",
                    "results_from",
                    "has_risk_factor",
                    "complicated_by",
                }:
                    continue
                if edge.target in seen or edge.target == node_id:
                    continue
                seen[edge.target] = depth + 1
                frontier.append((edge.target, depth + 1))
        return sorted(seen.items(), key=lambda pair: pair[1])

    def search(self, query: str, limit: int = 12) -> list[GraphNode]:
        """Substring search over both languages, ranked by closeness of match."""
        needle = query.strip().lower()
        if not needle:
            return []
        scored: list[tuple[int, GraphNode]] = []
        for node in self.nodes.values():
            en = node.en.lower()
            fa = node.fa.lower()
            score = 0
            if en == needle or fa == needle:
                score = 100
            elif en.startswith(needle) or fa.startswith(needle):
                score = 80
            elif needle in en or needle in fa:
                score = 60
            elif node.slug and needle in node.slug:
                score = 40
            if score:
                scored.append((score, node))
        scored.sort(key=lambda pair: (-pair[0], pair[1].en))
        return [node for _, node in scored[:limit]]

    # ------------------------------------------------------------------ views

    def focus(self, node_id: str, depth: int = 1) -> dict[str, Any]:
        """A node with its immediate neighbourhood, for the graph view."""
        node = self.nodes.get(node_id)
        if node is None:
            raise KeyError(node_id)

        included: dict[str, GraphNode] = {node.id: node}
        edges = self.neighbours(node_id)
        frontier_ids = {e.target for e in edges}

        for _ in range(max(0, depth - 1)):
            next_layer: set[str] = set()
            for neighbour_id in frontier_ids:
                if neighbour_id in included:
                    continue
                for edge in self.neighbours(neighbour_id):
                    if edge.target not in included and edge.target != node_id:
                        edges.append(edge)
                        next_layer.add(edge.target)
            for extra in next_layer:
                if extra in self.nodes:
                    included[extra] = self.nodes[extra]
            frontier_ids = next_layer

        for neighbour_id in frontier_ids:
            if neighbour_id in self.nodes and neighbour_id not in included:
                included[neighbour_id] = self.nodes[neighbour_id]

        # Keep only edges whose endpoints are both present.
        edges = [e for e in edges if e.source in included and e.target in included]

        return {
            "focus": node.to_dict(),
            "nodes": [n.to_dict() for n in included.values()],
            "edges": [e.to_dict() for e in edges],
            "truncated": len(included) < len(self.nodes),
        }

    def explain_path(
        self, start: str, goal: str, max_hops: int = 5, mechanism: bool = True
    ) -> dict[str, Any] | None:
        """Trace a mechanism end to end, reporting the weakest link.

        This is the structure behind 'hypertension → LVH → diastolic dysfunction
        → HFpEF'. The wording is assembled from the graph's own edge labels and
        source titles; nothing here is generated prose.
        """
        path = (
            self.mechanism_path(start, goal, max_hops=max_hops)
            if mechanism
            else self.shortest_path(start, goal, max_hops=max_hops)
        )
        if path is None:
            return None

        steps: list[dict[str, Any]] = []
        for edge in path.edges:
            source_node = self.nodes.get(edge.source)
            target_node = self.nodes.get(edge.target)
            if source_node is None or target_node is None:
                continue
            label = self.edge_kinds.get(edge.kind, {})
            steps.append(
                {
                    "from": source_node.to_dict(),
                    "to": target_node.to_dict(),
                    "relationship_en": label.get("en", edge.kind),
                    "relationship_fa": label.get("fa", edge.kind),
                    "tier": edge.tier,
                    "certainty": edge.certainty,
                    "reversed": edge.reversed,
                    "evidence": [
                        self.evidence[s].to_dict() for s in edge.sources if s in self.evidence
                    ],
                }
            )

        return {
            "start": self.nodes[start].to_dict(),
            "goal": self.nodes[goal].to_dict(),
            "steps": steps,
            "hops": path.length,
            "mode": "mechanism" if mechanism else "shortest",
            "weakest_tier": path.weakest_tier,
            "weakest_certainty": path.weakest_certainty,
            "caveat_en": self._caveat(path),
            "caveat_fa": self._caveat(path, "fa"),
        }

    def _caveat(self, path: GraphPath, lang: str = "en") -> str:
        """State the limitation of a chain rather than letting it read as proof."""
        weakest = path.weakest_tier
        if weakest == "established":
            return (
                "Every step in this chain is established in the cited guidelines."
                if lang == "en"
                else "همه مراحل این زنجیره در راهنماهای ارجاع‌شده مستند است."
            )
        if weakest == "supported":
            return (
                "At least one step is supported but not established; treat the chain as a "
                "plausible mechanism rather than a confirmed one."
                if lang == "en"
                else "حداقل یک مرحله پشتیبانی‌شده است اما مستند نیست؛ این زنجیره را مکانیسمی محتمل بدانید نه تأییدشده."
            )
        if weakest == "emerging":
            return (
                "At least one step rests on emerging evidence. The chain is a research "
                "hypothesis, not clinical guidance."
                if lang == "en"
                else "حداقل یک مرحله بر شواهد در حال شکل‌گیری استوار است. این زنجیره فرضیه پژوهشی است، نه توصیه بالینی."
            )
        return (
            "At least one step is an unproven hypothesis. Do not use this chain to guide care."
            if lang == "en"
            else "حداقل یک مرحله فرضیه اثبات‌نشده است. از این زنجیره برای تصمیم درمانی استفاده نکنید."
        )

    def stats(self) -> dict[str, Any]:
        kind_counts: dict[str, int] = {}
        for node in self.nodes.values():
            kind_counts[node.kind] = kind_counts.get(node.kind, 0) + 1

        tier_counts: dict[str, int] = {}
        for edge in self.edges:
            tier_counts[edge.tier] = tier_counts.get(edge.tier, 0) + 1

        certainty_counts: dict[str, int] = {}
        for edge in self.edges:
            certainty_counts[edge.certainty] = certainty_counts.get(edge.certainty, 0) + 1

        documents_with_doi = sum(1 for d in self.evidence.values() if d.doi)
        documents_with_pmid = sum(1 for d in self.evidence.values() if d.pmid)

        return {
            "version": self.version,
            "review_status": self.review_status,
            "last_reviewed": self.last_reviewed,
            "nodes": len(self.nodes),
            "edges": len(self.edges),
            "node_kinds": kind_counts,
            "edge_tiers": tier_counts,
            "edge_certainty": certainty_counts,
            "documents": len(self.evidence),
            "documents_with_doi": documents_with_doi,
            "documents_with_pmid": documents_with_pmid,
            "guidelines": sum(1 for d in self.evidence.values() if d.is_guideline),
            "gaps": len(self.gaps),
            "avg_out_degree": round(len(self.edges) / max(1, len(self.nodes)), 2),
        }


@lru_cache(maxsize=1)
def get_graph() -> KnowledgeGraph:
    """The process-wide graph instance."""
    return KnowledgeGraph.load()
