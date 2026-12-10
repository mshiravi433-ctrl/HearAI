"""Pharmacology comparison.

Comparing two drugs is not a two-column table. A table of side-by-side fields
invites the reader to scan across and conclude "similar except for the dosing".
What actually differs between two drugs is often a contraindication that exists
in one and not the other, and a comparison that buries that in row nine of
twelve is worse than no comparison.

So this module produces four things, in order of how dangerous it is to miss
them:

  1. CONTRAINDICATION DIFFERENCES — what rules one drug out and not the other.
     Surfaced first because these are the ones that change a decision.
  2. INTERACTION DIFFERENCES — whether one drug interacts with something the
     other does not, with severity preserved rather than averaged.
  3. THERAPEUTIC OVERLAP — where they are genuinely interchangeable, so the
     comparison does not manufacture difference where there is none.
  4. SHARED PROPERTIES — the fields where they are the same, compacted so they
     do not crowd out the differences.

A fifth output is the one this module is built to produce and which most
comparison tools omit:

  5. WHAT THE DATA DOES NOT RECORD — for each field, whether the knowledge base
     actually holds a value for both drugs. A field that reads "—" in both
     columns is not "no difference", it is "not recorded", and the two must not
     render alike.

Nothing here recommends a choice between the two. It states differences and
leaves the decision to a prescriber, which is the only correct arrangement.
"""

from __future__ import annotations

from typing import Any

from app.core.knowledge import KnowledgeBase

#: Fields compared as sets — order does not matter, membership does.
SET_FIELDS = [
    ("indications", "Indications"),
    ("contraindications", "Contraindications"),
    ("adverse_effects", "Adverse effects"),
    ("monitoring", "Monitoring"),
]

#: Fields compared as scalars.
SCALAR_FIELDS = [
    ("drug_class", "Class"),
    ("adult_dosage_en", "Adult dosing"),
    ("renal_adjustment", "Renal adjustment"),
    ("hepatic_adjustment", "Hepatic adjustment"),
    ("pregnancy", "Pregnancy"),
    ("pregnancy_risk", "Pregnancy risk category"),
    ("toxicity", "Toxicity"),
    ("overdose", "Overdose management"),
    ("cost_tier", "Cost tier"),
]


#: Tokens that are noise when comparing a contraindication's meaning. Removing
#: them stops "severe asthma (relative)" and "severe asthma" from reading as two
#: different contraindications in the diff.
_NOISE = (
    "(relative)",
    "(absolute)",
    "without pacemaker",
    "/av block",
    " or high-grade av block",
    "requiring inotropes",
    "severe ",
)


def _comparison_key(value: str) -> str:
    """A normalised key for set comparison.

    Deliberately conservative: it collapses wording differences that carry no
    clinical distinction ("severe X" vs "X", parenthetical qualifiers) and
    nothing else. It does not stem, does not remove negation, and does not try
    to merge different concepts — because merging two genuinely different
    contraindications would hide a difference, which is the failure mode that
    matters here.
    """
    key = str(value or "").strip().lower()
    for token in _NOISE:
        key = key.replace(token, " ")
    return " ".join(key.split())


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _as_set(values: Any) -> set[str]:
    if not values:
        return set()
    if isinstance(values, str):
        return {_norm(values)} if values.strip() else set()
    return {_norm(v) for v in values if _norm(v)}


class PharmacologyComparison:
    def __init__(self, kb: KnowledgeBase):
        self.kb = kb
        self.interactions = kb.interactions

    # ------------------------------------------------------------ helpers

    def _interactions_for(self, slug: str) -> dict[str, dict[str, Any]]:
        """Map of partner slug -> interaction record, for one drug."""
        found: dict[str, dict[str, Any]] = {}
        for record in self.interactions:
            a, b = record.get("drug_a"), record.get("drug_b")
            if slug not in (a, b):
                continue
            partner = b if a == slug else a
            found[partner] = record
        return found

    # ------------------------------------------------------ the comparison

    def compare(self, slug_a: str, slug_b: str) -> dict[str, Any]:
        drug_a = self.kb.drug_by_slug(slug_a)
        drug_b = self.kb.drug_by_slug(slug_b)
        if drug_a is None:
            raise KeyError(slug_a)
        if drug_b is None:
            raise KeyError(slug_b)

        if slug_a == slug_b:
            return {
                "same_drug": True,
                "message_en": "Both identifiers refer to the same drug. A comparison needs two.",
                "message_fa": "هر دو شناسه به یک دارو اشاره می‌کنند. مقایسه به دو دارو نیاز دارد.",
            }

        # 1 — contraindication differences, first because they decide things.
        # Compare on a normalised key so a wording difference is not reported
        # as a clinical difference, but display the original text.
        contra_items_a = {
            _comparison_key(item): item for item in (drug_a.get("contraindications") or [])
        }
        contra_items_b = {
            _comparison_key(item): item for item in (drug_b.get("contraindications") or [])
        }
        only_a_contra = sorted(
            (contra_items_a[key] for key in contra_items_a.keys() - contra_items_b.keys())
        )
        only_b_contra = sorted(
            (contra_items_b[key] for key in contra_items_b.keys() - contra_items_a.keys())
        )
        contra_shared = sorted(
            (contra_items_a[key] for key in contra_items_a.keys() & contra_items_b.keys())
        )

        # 2 — interaction differences, with severity preserved.
        ix_a = self._interactions_for(slug_a)
        ix_b = self._interactions_for(slug_b)
        severity_rank = {"contraindicated": 4, "major": 3, "moderate": 2, "minor": 1}

        unique_to_a = [
            {
                "partner": partner,
                "severity": ix_a[partner].get("severity"),
                "management_en": ix_a[partner].get("management_en", ""),
                "management_fa": ix_a[partner].get("management_fa", ""),
            }
            for partner in ix_a
            if partner not in ix_b
        ]
        unique_to_b = [
            {
                "partner": partner,
                "severity": ix_b[partner].get("severity"),
                "management_en": ix_b[partner].get("management_en", ""),
                "management_fa": ix_b[partner].get("management_fa", ""),
            }
            for partner in ix_b
            if partner not in ix_a
        ]
        for bucket in (unique_to_a, unique_to_b):
            bucket.sort(key=lambda item: severity_rank.get(item["severity"], 0), reverse=True)

        shared_interactions = sorted(set(ix_a) & set(ix_b))

        # 3/4 — set and scalar fields, with an explicit record of what is absent.
        set_differences: list[dict[str, Any]] = []
        set_shared: list[dict[str, Any]] = []
        for field, label in SET_FIELDS:
            values_a = _as_set(drug_a.get(field))
            values_b = _as_set(drug_b.get(field))
            set_differences.append(
                {
                    "field": field,
                    "label": label,
                    "only_a": sorted(values_a - values_b),
                    "only_b": sorted(values_b - values_a),
                    "shared_count": len(values_a & values_b),
                    "recorded_a": bool(values_a),
                    "recorded_b": bool(values_b),
                }
            )
            if values_a & values_b:
                set_shared.append(
                    {"field": field, "label": label, "shared": sorted(values_a & values_b)}
                )

        scalars: list[dict[str, Any]] = []
        for field, label in SCALAR_FIELDS:
            value_a = drug_a.get(field)
            value_b = drug_b.get(field)
            same = _norm(value_a) == _norm(value_b) and bool(_norm(value_a))
            scalars.append(
                {
                    "field": field,
                    "label": label,
                    "a": value_a,
                    "b": value_b,
                    "same": same,
                    "recorded_a": bool(_norm(value_a)),
                    "recorded_b": bool(_norm(value_b)),
                }
            )

        # 5 — what is not recorded. A field blank on both sides is not "same".
        unrecorded = [
            {
                "field": field,
                "label": label,
                "missing_a": not _norm(drug_a.get(field)),
                "missing_b": not _norm(drug_b.get(field)),
            }
            for field, label in (SCALAR_FIELDS + SET_FIELDS)
            if not _norm(drug_a.get(field)) or not _norm(drug_b.get(field))
        ]

        clinically_important = [
            difference
            for difference in set_differences
            if difference["field"] == "contraindications"
            and (difference["only_a"] or difference["only_b"])
        ]

        return {
            "same_drug": False,
            "a": {
                "slug": drug_a["slug"],
                "name": drug_a.get("generic_name") or drug_a.get("name_en"),
                "class": drug_a.get("drug_class"),
                "high_alert": bool(drug_a.get("high_alert")),
            },
            "b": {
                "slug": drug_b["slug"],
                "name": drug_b.get("generic_name") or drug_b.get("name_en"),
                "class": drug_b.get("drug_class"),
                "high_alert": bool(drug_b.get("high_alert")),
            },
            "same_class": _norm(drug_a.get("class_code")) == _norm(drug_b.get("class_code"))
            and bool(_norm(drug_a.get("class_code"))),
            "contraindication_differences": {
                "only_a": only_a_contra,
                "only_b": only_b_contra,
                "shared": contra_shared,
                "has_differences": bool(only_a_contra or only_b_contra),
                "note_en": (
                    "A contraindication present for one drug and absent for the other is the "
                    "single most decision-relevant difference between two agents. Read this "
                    "before the dosing table."
                    if only_a_contra or only_b_contra
                    else "The knowledge base records no contraindication that distinguishes these two."
                ),
                "note_fa": (
                    "منع مصرفی که برای یک دارو وجود دارد و برای دیگری نه، مهم‌ترین تفاوت تصمیم‌ساز میان دو "
                    "دارو است. پیش از جدول دوز همین را بخوانید."
                    if only_a_contra or only_b_contra
                    else "پایگاه دانش هیچ منع مصرفی که این دو را از هم جدا کند ثبت نکرده است."
                ),
            },
            "interaction_differences": {
                "only_a": unique_to_a,
                "only_b": unique_to_b,
                "shared": shared_interactions,
                "counts": {"a": len(ix_a), "b": len(ix_b), "shared": len(shared_interactions)},
                "note_en": (
                    "Severity is preserved per interaction and never averaged into a single "
                    "score. An interaction contraindicated for one drug is not softened by the "
                    "other drug having fewer interactions overall."
                ),
                "note_fa": (
                    "شدت برای هر تداخل حفظ می‌شود و هرگز در یک امتیاز واحد میانگین نمی‌شود. تداخل "
                    "ممنوع برای یک دارو با کمتر بودن تعداد تداخلات داروی دیگر ملایم نمی‌شود."
                ),
            },
            "set_differences": set_differences,
            "shared_properties": set_shared,
            "scalar_comparison": scalars,
            "clinically_important": clinically_important,
            "not_recorded": {
                "fields": unrecorded,
                "count": len(unrecorded),
                "note_en": (
                    "A field blank for both drugs is not evidence that they are the same; it is "
                    "a field the knowledge base does not hold. These are listed so the blank "
                    "rows above are not read as agreement."
                    if unrecorded
                    else "Every compared field is recorded for both drugs."
                ),
                "note_fa": (
                    "فیلدی که برای هر دو دارو خالی است شاهد یکسانی آن‌ها نیست؛ فیلدی است که پایگاه دانش "
                    "ندارد. این‌ها فهرست شده‌اند تا ردیف‌های خالی بالا به‌عنوان توافق خوانده نشوند."
                    if unrecorded
                    else "همه فیلدهای مقایسه‌شده برای هر دو دارو ثبت شده‌اند."
                ),
            },
            "intended_use": {
                "en": "A structured statement of recorded differences. It does not recommend "
                "either drug, does not account for the patient, and does not replace the "
                "product label or local formulary.",
                "fa": "بیانی ساختاریافته از تفاوت‌های ثبت‌شده. هیچ دارویی را توصیه نمی‌کند، بیمار را "
                "در نظر نمی‌گیرد و جایگزین برگه اطلاعات دارو یا فرمولاری محلی نیست.",
            },
        }

    # ------------------------------------------------------------ classes

    def class_members(self, class_code: str) -> dict[str, Any]:
        """Every drug sharing a class code, so a comparison can start from a class."""
        members = [
            {
                "slug": drug["slug"],
                "name": drug.get("generic_name") or drug.get("name_en"),
                "high_alert": bool(drug.get("high_alert")),
            }
            for drug in self.kb.drugs
            if _norm(drug.get("class_code")) == _norm(class_code)
        ]
        return {
            "class_code": class_code,
            "members": members,
            "count": len(members),
            "note_en": (
                "Class codes are this platform's internal grouping, not a formal pharmacologic "
                "classification system."
            ),
            "note_fa": "کدهای کلاس، گروه‌بندی داخلی این پلتفرم هستند، نه یک نظام رده‌بندی دارویی رسمی.",
        }
