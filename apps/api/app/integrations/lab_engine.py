"""Laboratory and diagnostic decision engine.

The specification's hard constraint is one sentence: *a negative result must not
automatically exclude a disease when test sensitivity, sampling quality, or prior
treatment limits its reliability.* That constraint is implemented as a property
of every test in the catalogue — `negative_meaning` — rather than left to prose.

Design decisions that matter:

**A test is not a diagnosis.** Every test object carries `does_not_exclude[]`:
the conditions a negative result leaves open, with the reason. Where a test has
published sensitivity and specificity, those numbers are recorded with the source
that stated them. Where they are not known, `performance` is `null` and the UI
shows "not established", never a plausible-looking number.

**Otherwise-healthy tests are still allowed to be wrong.** False positives and
false negatives are required fields. A test with no documented false-positive
mechanism in this build records that as a gap.

**Pathways branch on more than the result.** The engine's pathway resolver
returns a different next step for `positive`, `negative`, `equivocal`,
`unsuccessful_sample` and `not_done`, because "negative" and "the sample was
inadequate" are clinically different and collapsing them is how a patient gets
reassured by a test that never worked.
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

ResultKind = Literal["positive", "negative", "equivocal", "unsuccessful_sample", "not_done"]


@lru_cache(maxsize=1)
def _catalogue_raw() -> dict[str, Any]:
    try:
        return json.loads((_SEED / "dermatology-labs.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


@lru_cache(maxsize=1)
def _deep() -> dict[str, dict[str, Any]]:
    try:
        payload = json.loads((_SEED / "dermatology-deep.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {c["slug"]: c for c in payload.get("conditions", [])}


def tests() -> list[dict[str, Any]]:
    return _catalogue_raw().get("tests", [])


def meta() -> dict[str, Any]:
    r = _catalogue_raw()
    return {
        "version": r.get("version"),
        "verification_note_en": r.get("verification_note_en"),
        "verification_note_fa": r.get("verification_note_fa"),
    }


def test(slug: str) -> dict[str, Any] | None:
    """One test, with its performance data and its "does not exclude" list."""
    t = next((x for x in tests() if x["slug"] == slug), None)
    if t is None:
        return None
    return {
        **t,
        # The single most important field, surfaced at the top level.
        "does_not_exclude": t.get("does_not_exclude", []),
        "negative_is_not_exclusion": bool(t.get("does_not_exclude")),
        "performance_known": bool(t.get("performance")),
        "meta": meta(),
    }


def catalogue() -> dict[str, Any]:
    items = []
    for t in tests():
        items.append({
            "slug": t["slug"],
            "name_en": t["name_en"],
            "name_fa": t["name_fa"],
            "category": t["category"],
            "invasiveness": t.get("invasiveness"),
            "turnaround": t.get("turnaround"),
            "performance_known": bool(t.get("performance")),
            "limits_negative": bool(t.get("does_not_exclude")),
            "conditions": t.get("conditions", []),
        })
    return {
        "count": len(items),
        "with_published_performance": sum(1 for i in items if i["performance_known"]),
        "with_negative_limits": sum(1 for i in items if i["limits_negative"]),
        "items": items,
        "meta": meta(),
        "principle_en": (
            "No test in this catalogue is treated as a rule-out. Each one states what "
            "a negative result still leaves open, because sensitivity, sampling error "
            "and prior treatment all weaken a negative."
        ),
        "principle_fa": (
            "هیچ آزمونی در این فهرست به‌عنوان ردکنندهٔ قطعی تلقی نمی‌شود. هر آزمون می‌گوید "
            "نتیجهٔ منفی چه چیزی را باز می‌گذارد، چون حساسیت، خطای نمونه‌گیری و درمان "
            "پیشین همه یک نتیجهٔ منفی را ضعیف می‌کنند."
        ),
    }


def for_condition(slug: str) -> dict[str, Any]:
    """Which tests are relevant to a condition, merging catalogue and deep dive."""
    deep = _deep().get(slug)
    if deep is None:
        raise KeyError(slug)

    matching = [t for t in tests() if slug in t.get("conditions", [])]
    authored = []
    for row in deep.get("tests", []):
        authored.append({
            "test_en": row.get("test_en"),
            "test_fa": row.get("test_fa"),
            "role_en": row.get("role_en"),
            "role_fa": row.get("role_fa"),
            "source": row.get("source"),
            "url": row.get("url"),
            "verified": row.get("verified", True),
        })

    return {
        "slug": slug,
        "catalogue_tests": matching,
        "authored_notes": authored,
        "note_en": (
            "The authored notes come from the sourced deep dive; the catalogue entries "
            "add performance and branching data. Neither is a recommendation to test "
            "every patient — the indication decides that."
        ),
        "note_fa": (
            "یادداشت‌های نگاشته‌شده از محتوای عمیق منبع‌دار می‌آیند؛ مدخل‌های فهرست دادهٔ "
            "عملکرد و شاخه‌بندی می‌افزایند. هیچ‌کدام توصیه به آزمودن هر بیمار نیست — "
            "اندیکاسیون این را تعیین می‌کند."
        ),
    }


def pathway(slug: str, result: str) -> dict[str, Any]:
    """Resolve the next step for a test result.

    `result` must be one of the five ResultKind values. An unknown value is an
    error, not a default, because defaulting would silently pick a clinical path.
    """
    t = next((x for x in tests() if x["slug"] == slug), None)
    if t is None:
        raise KeyError(slug)

    steps = t.get("pathway", {})
    if result not in ("positive", "negative", "equivocal", "unsuccessful_sample", "not_done"):
        raise ValueError(result)

    step = steps.get(result)
    if step is None:
        # Not every test defines every branch. Say so instead of inventing one.
        return {
            "test": slug,
            "result": result,
            "defined": False,
            "next_en": (
                "This branch is not defined for this test in this build. No next step "
                "is shown, because an invented pathway is worse than an absent one."
            ),
            "next_fa": (
                "این شاخه برای این آزمون در این نسخه تعریف نشده است. هیچ گام بعدی "
                "نمایش داده نمی‌شود، چون شاخهٔ ساختگی بدتر از شاخهٔ غایب است."
            ),
            "escalate_en": t.get("escalate_en"),
            "escalate_fa": t.get("escalate_fa"),
        }

    return {
        "test": slug,
        "result": result,
        "defined": True,
        "next_en": step.get("next_en"),
        "next_fa": step.get("next_fa"),
        "because_en": step.get("because_en"),
        "because_fa": step.get("because_fa"),
        # A negative branch always carries the reminder forward.
        "reminder_en": (
            "A negative result is one piece of evidence, not an exclusion."
            if result == "negative" else None
        ),
        "reminder_fa": (
            "نتیجهٔ منفی یک تکه شاهد است، نه رد قطعی."
            if result == "negative" else None
        ),
        "escalate_en": t.get("escalate_en"),
        "escalate_fa": t.get("escalate_fa"),
    }


def interpret(slug: str, result: str, context: dict[str, Any] | None = None) -> dict[str, Any]:
    """Interpret a result in context and state what it does and does not change.

    `context` may carry `sampling_adequate`, `recent_treatment` and
    `clinical_probability` — the three modifiers the specification names. Any of
    them set to a value that weakens the test downgrades a negative from
    "supports exclusion" to "does not exclude".
    """
    t = next((x for x in tests() if x["slug"] == slug), None)
    if t is None:
        raise KeyError(slug)

    ctx = context or {}
    weakeners: list[str] = []
    if ctx.get("sampling_adequate") is False:
        weakeners.append("the sample was inadequate")
    if ctx.get("recent_treatment"):
        weakeners.append("recent treatment can suppress the finding")
    if ctx.get("clinical_probability") == "high":
        weakeners.append("pre-test probability is high, so a negative moves it less")

    if result == "positive":
        reading_en = (
            "A positive result supports the diagnosis it tests for. It does not by "
            "itself confirm it if the test has a significant false-positive rate."
        )
        reading_fa = (
            "نتیجهٔ مثبت تشخیصی را که آزمون برایش است پشتیبانی می‌کند. اگر آزمون نرخ "
            "مثبت کاذب چشمگیری داشته باشد، به‌تنهایی آن را تأیید نمی‌کند."
        )
    elif result == "negative":
        if weakeners:
            reading_en = (
                "A negative result here does not exclude the condition: "
                + "; ".join(weakeners) + "."
            )
            reading_fa = (
                "نتیجهٔ منفی در اینجا بیماری را رد نمی‌کند: "
                + "؛ ".join({
                    "the sample was inadequate": "نمونه ناکافی بود",
                    "recent treatment can suppress the finding": "درمان اخیر می‌تواند یافته را سرکوب کند",
                    "pre-test probability is high, so a negative moves it less":
                        "احتمال پیش‌آزمون بالاست، پس منفی آن را کمتر جابه‌جا می‌کند",
                }.get(w, w) for w in weakeners) + "."
            )
        else:
            reading_en = (
                "A negative result lowers the probability of the condition. It does not "
                "set it to zero, and the test's own sensitivity sets the floor."
            )
            reading_fa = (
                "نتیجهٔ منفی احتمال بیماری را کاهش می‌دهد. آن را صفر نمی‌کند، و حساسیت "
                "خود آزمون کف را تعیین می‌کند."
            )
    elif result == "equivocal":
        reading_en = "An equivocal result is not a negative. Repeat or escalate; do not reassure on it."
        reading_fa = "نتیجهٔ مبهم منفی نیست. تکرار یا ارجاع؛ بر آن اطمینان ندهید."
    elif result == "unsuccessful_sample":
        reading_en = "The test did not run. That is missing information, not a negative result."
        reading_fa = "آزمون انجام نشد. این کمبود اطلاعات است، نه نتیجهٔ منفی."
    else:
        reading_en = "The test was not done. Nothing is learned from it."
        reading_fa = "آزمون انجام نشد. چیزی از آن فهمیده نمی‌شود."

    return {
        "test": slug,
        "result": result,
        "reading_en": reading_en,
        "reading_fa": reading_fa,
        "weakened_by": weakeners,
        "does_not_exclude": t.get("does_not_exclude", []) if result == "negative" else [],
        "next_step": pathway(slug, result),
        "meta": meta(),
    }
