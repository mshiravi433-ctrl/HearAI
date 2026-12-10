"""Simulation lab.

This module simulates *reasoning*, not physiology. That distinction is the whole
design and it is worth stating plainly, because a "simulation lab" is the single
most likely place in a medical platform for a model to be mistaken for a patient.

WHAT IT DOES
    Given a disease and a set of guideline-directed treatment classes, it walks
    the knowledge graph and reports which classes the graph records as treating
    that disease, which are established versus emerging, and what the recorded
    evidence is. It also reports which classes treat the disease's downstream
    complications, so a learner sees why a therapy is chosen for a consequence
    rather than a cause.

WHAT IT DOES NOT DO
    It does not predict an outcome. It does not estimate an ejection fraction
    response, a mortality reduction, a length of stay, or a number of lives
    saved. It has no patient. There is no model of a human being in this file and
    there is no parameter pretending to be one.

The temptation with a feature called "simulation" is to invent an outcome curve,
because a graph moving in response to a checkbox looks impressive. An invented
curve is a fabricated clinical claim with a progress bar attached, and a learner
who remembers the shape of the curve will remember it as fact. So the output is
labelled `educational` everywhere, and every result carries the sentence that
says no patient outcome is being predicted.
"""

from __future__ import annotations

from typing import Any

from app.core.knowledge import KnowledgeBase
from app.core.knowledge_graph import KnowledgeGraph

LABEL = {
    "kind": "educational",
    "en": "Educational exploration of recorded evidence. This does not simulate a patient and "
    "does not predict any outcome.",
    "fa": "کاوش آموزشی در شواهد ثبت‌شده. این یک بیمار را شبیه‌سازی نمی‌کند و هیچ پیامدی را پیش‌بینی نمی‌کند.",
}

TREATMENT_KINDS = {"treated_by"}


class SimulationLab:
    def __init__(self, kb: KnowledgeBase, graph: KnowledgeGraph):
        self.kb = kb
        self.graph = graph

    # ------------------------------------------------------------- helpers

    def _class_summary(self, edge: Any) -> dict[str, Any]:
        node = self.graph.node(edge.target)
        docs = [
            self.graph.evidence[source].citation()
            for source in edge.sources
            if source in self.graph.evidence
        ]
        return {
            "id": edge.target,
            "label_en": node.en if node else edge.target,
            "label_fa": node.fa if node else edge.target,
            "tier": edge.tier,
            "evidence_count": len(edge.sources),
            "evidence": docs,
        }

    def scenario(self, slug: str) -> dict[str, Any]:
        """The recorded treatment landscape for one disease."""
        node = self.graph.by_slug(slug)
        if node is None or node.kind != "disease":
            raise KeyError(slug)

        disease = self.kb.disease_by_slug(slug) or {}

        # Directly recorded treatment classes.
        direct = [
            self._class_summary(edge)
            for edge in self.graph.outgoing(node.id, kinds=TREATMENT_KINDS)
        ]
        direct.sort(key=lambda item: (item["evidence_count"], item["tier"]), reverse=True)

        # Procedures that treat it — a different decision, so kept apart.
        procedures = [
            self._class_summary(edge)
            for edge in self.graph.outgoing(node.id, kinds={"treated_by"})
            if self.graph.node(edge.target) is not None
            and self.graph.node(edge.target).kind == "procedure"
        ]

        # What the disease leads to, and how those complications are treated.
        complications: list[dict[str, Any]] = []
        for edge in self.graph.outgoing(node.id, kinds={"complicated_by", "leads_to"}):
            complication = self.graph.node(edge.target)
            if complication is None:
                continue
            downstream = [
                self._class_summary(inner)
                for inner in self.graph.outgoing(complication.id, kinds=TREATMENT_KINDS)
            ]
            complications.append(
                {
                    "id": complication.id,
                    "label_en": complication.en,
                    "label_fa": complication.fa,
                    "kind": complication.kind,
                    "tier": edge.tier,
                    "treated_by": downstream,
                }
            )

        # Contradictions and absences are part of the lesson.
        gaps: list[str] = []
        if not direct:
            gaps.append(
                "No treatment class is recorded for this disease in the graph. That is a gap "
                "in the graph, not evidence that no treatment exists."
            )
        unrecorded = [c["label_en"] for c in direct if c["evidence_count"] == 0]
        if unrecorded:
            gaps.append(
                "These classes are recorded without a source document: " + ", ".join(unrecorded)
            )

        return {
            "kind": "scenario",
            "label": LABEL,
            "disease": {
                "slug": slug,
                "name_en": disease.get("name_en", node.en),
                "name_fa": disease.get("name_fa", node.fa),
                "category": disease.get("category"),
                "icd10": disease.get("icd10"),
                "summary_en": disease.get("summary_en", ""),
                "summary_fa": disease.get("summary_fa", ""),
            },
            "treatment_classes": direct,
            "procedures": procedures,
            "complications": complications,
            "gaps": gaps,
            "teaching_point": {
                "en": "The classes above are what the guideline literature records as treating "
                "this disease, each with its evidence tier. Choosing among them requires the "
                "patient, which this scenario does not have.",
                "fa": "کلاس‌های بالا همان‌هایی هستند که متون راهنما به‌عنوان درمان این بیماری ثبت "
                "می‌کنند، هر یک با رتبه شواهد. انتخاب میان آن‌ها به بیمار نیاز دارد که این سناریو ندارد.",
            },
        }

    def explore(self, slug: str, remove_classes: list[str] | None = None) -> dict[str, Any]:
        """A scenario with some classes withheld, to show what the graph then lacks.

        The "simulation" is of the *reasoning state*, not the patient: with a
        class removed, the graph no longer connects the disease to that therapy,
        and the learner sees the dependency. No physiological variable moves.
        """
        base = self.scenario(slug)
        removed = set(remove_classes or [])

        kept = [item for item in base["treatment_classes"] if item["id"] not in removed]
        withdrawn = [item for item in base["treatment_classes"] if item["id"] in removed]

        return {
            **base,
            "kind": "exploration",
            "withheld": {
                "classes": withdrawn,
                "count": len(withdrawn),
                "note_en": (
                    "These classes were withheld from the displayed plan. Nothing about the "
                    "patient changed, because there is no patient — the change is only in what "
                    "the graph connects."
                    if withdrawn
                    else "No classes were withheld."
                ),
                "note_fa": (
                    "این کلاس‌ها از طرح نمایش‌داده‌شده حذف شدند. هیچ‌چیز درباره بیمار تغییر نکرد، چون "
                    "بیماری وجود ندارد — تغییر فقط در آن چیزی است که گراف به هم متصل می‌کند."
                    if withdrawn
                    else "هیچ کلاسی حذف نشد."
                ),
            },
            "treatment_classes": kept,
            "no_outcome_prediction": {
                "en": "No mortality, ejection fraction, hospitalisation or length-of-stay figure "
                "is produced by this exploration. The platform has no model that could produce "
                "one honestly.",
                "fa": "هیچ رقم مرگ‌ومیر، کسر جهشی، بستری یا مدت اقامت توسط این کاوش تولید نمی‌شود. "
                "پلتفرم هیچ مدلی ندارد که بتواند چنین چیزی را صادقانه تولید کند.",
            },
        }

    def catalogue(self) -> dict[str, Any]:
        """Which diseases have a usable scenario."""
        entries = []
        for node in self.graph.nodes.values():
            if node.kind != "disease":
                continue
            classes = self.graph.outgoing(node.id, kinds=TREATMENT_KINDS)
            entries.append(
                {
                    "slug": node.slug,
                    "name_en": node.en,
                    "name_fa": node.fa,
                    "treatment_classes": len(classes),
                    "has_scenario": len(classes) > 0,
                }
            )
        entries.sort(key=lambda item: item["treatment_classes"], reverse=True)
        return {
            "label": LABEL,
            "scenarios": entries,
            "count": len(entries),
            "note_en": "A scenario shows recorded treatment relationships. It is not a patient "
            "simulation and produces no outcome estimate.",
            "note_fa": "سناریو روابط درمانی ثبت‌شده را نشان می‌دهد. شبیه‌سازی بیمار نیست و هیچ "
            "برآورد پیامد تولید نمی‌کند.",
        }
