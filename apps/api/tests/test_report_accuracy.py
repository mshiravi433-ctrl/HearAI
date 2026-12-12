"""
The classification report must not lie about itself.

A document whose whole purpose is to say which claims are verified cannot have an
unverified summary table. These tests re-derive the counts from the item tables in
docs/CLASSIFICATION_REPORT.md and compare them against the summary, so editing a
classification without updating the totals fails the build.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

REPORT = Path(__file__).resolve().parents[3] / "docs" / "CLASSIFICATION_REPORT.md"

STATES = [
    "IMPLEMENTED AND TESTED",
    "IMPLEMENTED BUT NOT FULLY VALIDATED",
    "INTEGRATION READY",
    "BLOCKED BY EXTERNAL DEPENDENCY",
    "NOT IMPLEMENTED",
]


def _report() -> str:
    return REPORT.read_text(encoding="utf-8")


def _item_states() -> list[str]:
    text = _report()
    body = text.split("## A. Central chat")[1].split("## What this document")[0]
    rows = re.findall(r"^\| ([A-M]\d+) \| .*? \| \*\*(.+?)\*\* \|", body, re.M)
    return [state for _, state in rows]


def test_every_item_uses_one_of_the_five_states() -> None:
    states = _item_states()
    assert states, "the report has no item rows; the parser or the tables broke"
    unknown = sorted(set(states) - set(STATES))
    assert not unknown, f"states outside the required five: {unknown}"


def test_item_ids_are_unique_and_cover_all_thirteen_workstreams() -> None:
    body = _report().split("## A. Central chat")[1].split("## What this document")[0]
    ids = re.findall(r"^\| ([A-M]\d+) \|", body, re.M)
    assert len(ids) == len(set(ids)), "duplicate item ids"
    assert set(i[0] for i in ids) == set("ABCDEFGHIJKLM"), "a workstream has no items"


def test_summary_counts_match_the_tables() -> None:
    counts = Counter(_item_states())
    text = _report()
    for state in STATES:
        row = re.search(rf"^\| {re.escape(state)} \| (\d+) \|", text, re.M)
        assert row, f"the summary has no row for {state}"
        assert int(row.group(1)) == counts[state], (
            f"summary says {state} = {row.group(1)}, tables say {counts[state]}"
        )
    total = re.search(r"^\| \*\*Total\*\* \| \*\*(\d+)\*\* \|", text, re.M)
    assert total and int(total.group(1)) == sum(counts.values())


def test_the_report_states_the_coverage_gap_it_measures() -> None:
    """
    The one number that matters most is easy to omit, because it is unflattering.
    """
    text = _report()
    assert "15 of 50" in text
    assert "35" in text


def test_the_report_does_not_claim_clinical_validation() -> None:
    """
    A passing test suite proves behaviour, not safety. The report must say so.
    """
    text = _report()
    assert "clinically validated" in text
    assert "NOT IMPLEMENTED" in text
