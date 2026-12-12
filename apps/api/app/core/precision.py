"""Precision cardiology: longitudinal observations and their interpretation.

The governing rule of this module is in the brief and it is the reason the
module exists at all:

    do not assume missing = normal.

A flat patient record cannot honour that rule. If a record says "labs: {}" there
is no way to distinguish "the labs were not done" from "the labs were done and
were unremarkable". Those are clinically opposite statements and a system that
merges them will tell a clinician a patient has been investigated when they have
not.

So observations are stored as individual, timestamped, typed facts, each with an
explicit source, and the absence of an observation is a first-class result
(`not_recorded`) rather than a gap to be filled in.

WHAT THIS MODULE DOES NOT DO
    It does not diagnose, it does not assess a patient as stable or unstable,
    and it does not decide that a value is safe. It computes trends in recorded
    numbers and it reports what is missing. A trajectory is a fact about a set
    of measurements, not a statement about a person.

RANGES
    Reference ranges are supplied with each observation by the caller, because
    the correct range depends on the assay, the laboratory and the population.
    The module carries a small set of *illustrative* default ranges for a few
    common analytes so demo data is legible, but every result computed against a
    default is flagged `reference_source: "illustrative-default"` and a caller
    that cares about correctness supplies its own. Lab-specific ranges are the
    only ones that should ever be used for a real decision.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Literal

ObservationKind = Literal[
    "vital",
    "lab",
    "ecg",
    "echo",
    "imaging",
    "medication",
    "symptom",
    "procedure",
    "note",
]

#: Trend direction is a description of the numbers, nothing more.
TREND_LABELS = {
    "rising": {"en": "Rising", "fa": "صعودی"},
    "falling": {"en": "Falling", "fa": "نزولی"},
    "stable": {"en": "Stable", "fa": "ثابت"},
    "insufficient": {"en": "Insufficient data", "fa": "داده ناکافی"},
}

# Conservative illustrative ranges. Every use is flagged.
DEFAULT_RANGES: dict[str, tuple[float, float, str]] = {
    # analyte: (low, high, unit)
    "nt_probnp": (0, 125, "pg/mL"),
    "troponin_t": (0, 14, "ng/L"),
    "creatinine": (60, 110, "µmol/L"),
    "potassium": (3.5, 5.0, "mmol/L"),
    "sodium": (135, 145, "mmol/L"),
    "haemoglobin": (120, 170, "g/L"),
    "egfr": (90, 200, "mL/min/1.73m²"),
    "ldl": (0, 3.0, "mmol/L"),
    "hba1c": (0, 5.7, "%"),
}

#: The clinically important direction for each analyte. Used only to decide
#: whether a value outside its range warrants attention — never to interpret it.
HIGH_CONCERN = {
    "nt_probnp",
    "troponin_t",
    "creatinine",
    "potassium",
    "sodium",
    "ldl",
    "hba1c",
}
LOW_CONCERN = {"haemoglobin", "egfr", "potassium", "sodium"}

#: When a value demands its own confirmation rather than a trend.
CRITICAL_HIGH: dict[str, float] = {
    "potassium": 6.5,
    "sodium": 160.0,
    "creatinine": 500.0,
}
CRITICAL_LOW: dict[str, float] = {
    "potassium": 2.5,
    "sodium": 120.0,
    "haemoglobin": 70.0,
}


def _parse_ts(value: str) -> datetime:
    text = value.strip().replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed


@dataclass
class Observation:
    id: str
    kind: ObservationKind
    label: str
    value: float | str | None
    unit: str
    recorded_at: str
    source: str
    reference_low: float | None = None
    reference_high: float | None = None
    reference_source: str = ""
    note: str = ""

    def numeric(self) -> float | None:
        if isinstance(self.value, (int, float)):
            return float(self.value)
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "label": self.label,
            "value": self.value,
            "unit": self.unit,
            "recorded_at": self.recorded_at,
            "source": self.source,
            "reference_low": self.reference_low,
            "reference_high": self.reference_high,
            "reference_source": self.reference_source,
            "note": self.note,
            "interpretation": self.interpretation(),
        }

    def interpretation(self) -> dict[str, Any]:
        """Where the value sits relative to its own range.

        Deliberately returns `not_recorded` rather than 'normal' when there is no
        value. This is the single most important distinction in the module.
        """
        number = self.numeric()
        if number is None:
            return {
                "position": "not_recorded",
                "en": "No numeric value recorded. This is not a normal result.",
                "fa": "هیچ مقدار عددی ثبت نشده است. این یک نتیجه طبیعی نیست.",
            }

        if self.reference_low is None or self.reference_high is None:
            return {
                "position": "no_reference",
                "en": "Recorded, but no reference range is available for this observation, so it cannot be positioned.",
                "fa": "ثبت شده، اما بازه مرجع برای این مشاهده موجود نیست و بنابراین موقعیت آن تعیین نمی‌شود.",
            }

        critical_high = CRITICAL_HIGH.get(self.label)
        critical_low = CRITICAL_LOW.get(self.label)
        if critical_high is not None and number >= critical_high:
            position = "critical_high"
        elif critical_low is not None and number <= critical_low:
            position = "critical_low"
        elif number > self.reference_high:
            position = "above"
        elif number < self.reference_low:
            position = "below"
        else:
            position = "within"

        labels = {
            "critical_high": ("Critically above the reference range", "به‌طور بحرانی بالاتر از بازه مرجع"),
            "critical_low": ("Critically below the reference range", "به‌طور بحرانی پایین‌تر از بازه مرجع"),
            "above": ("Above the reference range", "بالاتر از بازه مرجع"),
            "below": ("Below the reference range", "پایین‌تر از بازه مرجع"),
            "within": ("Within the reference range", "در محدوده بازه مرجع"),
        }
        en, fa = labels[position]
        if self.reference_source == "illustrative-default":
            en += ". The range is an illustrative default, not this laboratory's range."
            fa += ". این بازه یک پیش‌فرض نمونه است، نه بازه مربوط به این آزمایشگاه."
        return {
            "position": position,
            "en": en,
            "fa": fa,
            "reference_flagged": self.reference_source == "illustrative-default",
        }


def build_observation(payload: dict[str, Any], index: int) -> Observation:
    label = str(payload.get("label", "")).strip().lower().replace(" ", "_")
    low = payload.get("reference_low")
    high = payload.get("reference_high")
    unit = str(payload.get("unit") or "")
    reference_source = str(payload.get("reference_source") or "")

    if (low is None or high is None) and label in DEFAULT_RANGES:
        default_low, default_high, default_unit = DEFAULT_RANGES[label]
        low = default_low if low is None else low
        high = default_high if high is None else high
        unit = unit or default_unit
        reference_source = "illustrative-default"
    elif not reference_source and low is not None and high is not None:
        reference_source = "provided"

    recorded_at = payload.get("recorded_at") or datetime.now(UTC).isoformat(timespec="minutes")
    # Validate the timestamp here so a malformed one fails at the boundary
    # rather than silently sorting to the wrong place in a trend.
    _parse_ts(recorded_at)

    return Observation(
        id=str(payload.get("id") or f"obs-{index}"),
        kind=payload.get("kind", "lab"),
        label=label,
        value=payload.get("value"),
        unit=unit,
        recorded_at=recorded_at,
        source=str(payload.get("source") or "unspecified"),
        reference_low=low,
        reference_high=high,
        reference_source=reference_source,
        note=str(payload.get("note") or ""),
    )


def trend_for(observations: list[Observation]) -> dict[str, Any]:
    """Direction of a series, with an explicit minimum.

    Two points are not a trend and one point is not a trend. The output says
    `insufficient` rather than drawing a line through two dots.
    """
    numeric = [o for o in observations if o.numeric() is not None]
    numeric.sort(key=lambda o: _parse_ts(o.recorded_at))

    if len(numeric) < 3:
        return {
            "direction": "insufficient",
            "label": TREND_LABELS["insufficient"],
            "n": len(numeric),
            "reason_en": (
                "At least three numeric observations are required before a direction "
                "is reported. Two points can be joined into any line."
            ),
            "reason_fa": (
                "برای گزارش جهت، حداقل سه مشاهده عددی لازم است. دو نقطه را می‌توان به هر خطی وصل کرد."
            ),
        }

    values = [o.numeric() for o in numeric if o.numeric() is not None]
    span = max(values) - min(values)
    first, last = values[0], values[-1]
    scale = abs(first) if abs(first) > 1e-9 else 1.0
    change = (last - first) / scale

    # A 10% band either way is 'stable'. This is a presentation threshold to
    # stop noise being drawn as a trend; it is not a clinical significance test.
    if abs(change) <= 0.10:
        direction = "stable"
    elif change > 0:
        direction = "rising"
    else:
        direction = "falling"

    return {
        "direction": direction,
        "label": TREND_LABELS[direction],
        "n": len(numeric),
        "first": numeric[0].to_dict(),
        "last": numeric[-1].to_dict(),
        "absolute_change": round(last - first, 4),
        "percent_change": round(change * 100, 1),
        "span": round(span, 4),
        "threshold_note_en": (
            "Direction uses a ±10% presentation band around the first value. That band "
            "is a display convention, not a test of clinical significance, and no "
            "statistical claim is made."
        ),
        "threshold_note_fa": (
            "جهت با یک باند نمایشی ±۱۰٪ حول مقدار نخست تعیین می‌شود. این باند یک قرارداد نمایشی "
            "است، نه آزمون معناداری بالینی، و هیچ ادعای آماری مطرح نمی‌شود."
        ),
    }


def build_timeline(observations: list[Observation]) -> list[dict[str, Any]]:
    """Observations in time order, grouped by calendar day.

    Grouping by day is deliberate: it is the resolution at which a clinical
    story is usually told, and it stops a same-day cluster from reading as a
    progression when it is really one round of bloods.
    """
    ordered = sorted(observations, key=lambda o: _parse_ts(o.recorded_at))
    day_map: dict[str, list[Observation]] = {}
    for observation in ordered:
        day = _parse_ts(observation.recorded_at).date().isoformat()
        day_map.setdefault(day, []).append(observation)

    timeline: list[dict[str, Any]] = []
    for day, items in day_map.items():
        timeline.append(
            {
                "date": day,
                "count": len(items),
                "observations": [o.to_dict() for o in items],
                "kinds": sorted({o.kind for o in items}),
            }
        )
    return timeline


class PrecisionRecord:
    """Interpretation layer over a set of observations for one patient."""

    def __init__(self, observations: list[Observation]):
        self.observations = observations

    # ------------------------------------------------------------ summary

    def coverage(self, expected_labels: list[str]) -> dict[str, Any]:
        """Which expected observations exist, and which are simply absent.

        `absent` is not `normal`. The whole point is to report the difference.
        """
        present = {o.label for o in self.observations if o.numeric() is not None}
        recorded = []
        absent = []
        for label in expected_labels:
            key = label.strip().lower().replace(" ", "_")
            bucket = recorded if key in present else absent
            bucket.append(key)
        return {
            "expected": len(expected_labels),
            "recorded": len(recorded),
            "recorded_labels": recorded,
            "absent_labels": absent,
            "statement_en": (
                f"{len(recorded)} of {len(expected_labels)} expected measurements are recorded. "
                + (
                    f"{len(absent)} are not recorded — this is not the same as normal: "
                    + ", ".join(absent) + "."
                    if absent
                    else "All expected measurements are recorded."
                )
            ),
            "statement_fa": (
                f"{len(recorded)} از {len(expected_labels)} اندازه‌گیری مورد انتظار ثبت شده است. "
                + (
                    f"{len(absent)} ثبت نشده‌اند — این با «طبیعی» یکی نیست: " + ", ".join(absent) + "."
                    if absent
                    else "همه اندازه‌گیری‌های مورد انتظار ثبت شده‌اند."
                )
            ),
        }

    def trends(self, expected_labels: list[str] | None = None) -> dict[str, Any]:
        grouped: dict[str, list[Observation]] = {}
        for observation in self.observations:
            grouped.setdefault(observation.label, []).append(observation)

        result: dict[str, Any] = {
            label: {"unit": series[0].unit, **trend_for(series)}
            for label, series in sorted(grouped.items())
        }

        # An expected measurement that was never recorded must appear in the
        # trend view as insufficient, not disappear. Omitting it would let a row
        # of clean trends imply a fully investigated patient.
        for label in expected_labels or []:
            key = label.strip().lower().replace(" ", "_")
            if key and key not in result:
                result[key] = {
                    "unit": "",
                    "direction": "insufficient",
                    "label": TREND_LABELS["insufficient"],
                    "n": 0,
                    "reason_en": "This measurement was expected and is not recorded.",
                    "reason_fa": "این اندازه‌گیری انتظار می‌رفت و ثبت نشده است.",
                    "not_recorded": True,
                }
        return dict(sorted(result.items()))

    def critical_values(self) -> list[dict[str, Any]]:
        """Observations outside a range in a direction that matters.

        These are surfaced loudly but never acted on by the system. A critical
        potassium is a reason for a human to look immediately, not a trigger.
        """
        flagged = []
        for observation in self.observations:
            position = observation.interpretation().get("position")
            if position in {"critical_high", "critical_low"}:
                flagged.append(observation.to_dict())
        flagged.sort(key=lambda o: o["recorded_at"], reverse=True)
        return flagged

    def render(self, expected_labels: list[str] | None = None) -> dict[str, Any]:
        expected = expected_labels or []
        coverage = self.coverage(expected) if expected else None
        return {
            "observation_count": len(self.observations),
            "kinds_present": sorted({o.kind for o in self.observations}),
            "timeline": build_timeline(self.observations),
            "trends": self.trends(expected),
            "critical_values": self.critical_values(),
            "coverage": coverage,
            "rule": {
                "en": "An observation that is not recorded is reported as not recorded. "
                "It is never treated as a normal result, and no value is imputed.",
                "fa": "مشاهده‌ای که ثبت نشده، به‌عنوان «ثبت‌نشده» گزارش می‌شود. هرگز نتیجه طبیعی "
                "در نظر گرفته نمی‌شود و هیچ مقدار جایگزینی ساخته نمی‌شود.",
            },
            "limits": {
                "en": "This view describes recorded measurements. It does not assess the patient, "
                "does not decide stability, and does not recommend action.",
                "fa": "این نما اندازه‌گیری‌های ثبت‌شده را توصیف می‌کند. بیمار را ارزیابی نمی‌کند، "
                "درباره پایداری تصمیم نمی‌گیرد و اقدامی توصیه نمی‌کند.",
            },
        }
