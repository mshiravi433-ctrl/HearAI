"""The canonical dermatology knowledge schema.

Every disease in the vertical is stored against **one** schema, and this module is
the definition of what that schema is. The point is not tidiness: a clinician who
learns where to look for "genetics" on one disease page must find it in the same
place on the next, and a gap in one disease must be comparable to a gap in
another. Both fail if each condition invents its own shape.

Two rules are enforced here rather than left to authoring discipline:

**1. Every claim carries its provenance.** A claim is a dict with `text_en`,
`text_fa`, `source`, `url`, `year`. A claim without a source is not a claim; it is
`verified: false` and renders as a declared gap. There is no third state.

**2. Silence is named.** Each section records `declared_gaps` — the fields the
schema asks for that this build does not have a source for. A reader must be able
to see *which* part of the profile is missing, not just that the profile is thin.

The `verified` flag is the honest baseline: `true` means the claim came from the
named source during authoring; `false` means the field was left empty rather than
filled from recall. Nothing is marked `true` because it is probably right.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

#: The required top-level sections of a disease profile, in display order.
#: The UI iterates this list, so adding a section here adds it everywhere.
SECTIONS: list[tuple[str, str, str]] = [
    ("identity", "Identity", "هویت"),
    ("overview", "Clinical overview", "نمای بالینی"),
    ("pathophysiology", "Pathophysiology", "پاتوفیزیولوژی"),
    ("histopathology", "Histopathology", "هیستوپاتولوژی"),
    ("diagnosis", "Diagnosis", "تشخیص"),
    ("tests", "Laboratory & tests", "آزمون‌های آزمایشگاهی"),
    ("treatment", "Treatment", "درمان"),
    ("home_care", "Home care", "مراقبت خانگی"),
    ("images", "Images", "تصاویر"),
    ("references", "References", "منابع"),
]

#: Fields the schema asks for, per section. Anything absent from the data is
#: reported as a declared gap rather than silently skipped.
REQUIRED_FIELDS: dict[str, list[str]] = {
    "identity": [
        "name_en", "name_fa", "name_latin", "synonyms_en", "synonyms_fa",
        "icd10", "icd11", "classification", "course_forms",
    ],
    "overview": [
        "definition", "summary", "etiology", "risk_factors", "epidemiology",
        "incidence_prevalence", "age_sex", "geography", "genetics",
        "comorbidities", "complications", "prognosis",
    ],
    "pathophysiology": [
        "molecular", "immune", "cytokines", "genetic", "cellular",
        "epidermal_dermal", "progression",
    ],
    "histopathology": [
        "macroscopic", "microscopic", "epidermal", "dermal", "infiltrate",
        "biomarkers", "he_findings", "differential_histopath",
    ],
    "diagnosis": ["clinical_criteria", "differential_clinical", "severity_scales"],
    "treatment": ["lines"],
    "home_care": ["items"],
    "images": ["items"],
}

#: Human labels for each field, so a gap can be rendered as a sentence rather
#: than as a snake_case key leaking into the UI.
FIELD_LABELS: dict[str, tuple[str, str]] = {
    "name_en": ("English name", "نام انگلیسی"),
    "name_fa": ("Persian name", "نام فارسی"),
    "name_latin": ("Latin terminology", "اصطلاح لاتین"),
    "synonyms_en": ("Synonyms", "مترادف‌ها"),
    "synonyms_fa": ("Persian synonyms", "مترادف‌های فارسی"),
    "icd10": ("ICD-10", "ICD-10"),
    "icd11": ("ICD-11", "ICD-11"),
    "classification": ("Classification", "طبقه‌بندی"),
    "course_forms": ("Acute / subacute / chronic forms", "فرم حاد / تحت‌حاد / مزمن"),
    "definition": ("Definition", "تعریف"),
    "summary": ("Executive summary", "خلاصهٔ اجرایی"),
    "etiology": ("Etiology", "علت‌شناسی"),
    "risk_factors": ("Risk factors", "عوامل خطر"),
    "epidemiology": ("Epidemiology", "اپیدمیولوژی"),
    "incidence_prevalence": ("Incidence and prevalence", "بروز و شیوع"),
    "age_sex": ("Age and sex distribution", "توزیع سنی و جنسی"),
    "geography": ("Geographic distribution", "توزیع جغرافیایی"),
    "genetics": ("Genetic factors", "عوامل ژنتیکی"),
    "comorbidities": ("Comorbidities", "بیماری‌های همراه"),
    "complications": ("Complications", "عوارض"),
    "prognosis": ("Prognosis", "پیش‌آگهی"),
    "molecular": ("Molecular mechanisms", "مکانیسم‌های مولکولی"),
    "immune": ("Immune mechanisms", "مکانیسم‌های ایمنی"),
    "cytokines": ("Cytokines and inflammatory pathways", "سیتوکین‌ها و مسیرهای التهابی"),
    "genetic": ("Genetic associations", "پیوندهای ژنتیکی"),
    "cellular": ("Cellular mechanisms", "مکانیسم‌های سلولی"),
    "epidermal_dermal": ("Epidermal and dermal alterations", "تغییرات اپیدرمی و درمی"),
    "progression": ("Disease progression", "پیشرفت بیماری"),
    "macroscopic": ("Macroscopic appearance", "ظاهر ماکروسکوپی"),
    "microscopic": ("Microscopic findings", "یافته‌های میکروسکوپی"),
    "epidermal": ("Epidermal changes", "تغییرات اپیدرمی"),
    "dermal": ("Dermal changes", "تغییرات درمی"),
    "infiltrate": ("Inflammatory infiltrate", "نفوذ التهابی"),
    "biomarkers": ("Biomarkers", "نشانگرهای زیستی"),
    "he_findings": ("H&E findings", "یافته‌های H&E"),
    "differential_histopath": ("Differential histopathology", "هیستوپاتولوژی افتراقی"),
    "clinical_criteria": ("Clinical criteria", "معیارهای بالینی"),
    "differential_clinical": ("Clinical differential diagnosis", "تشخیص افتراقی بالینی"),
    "severity_scales": ("Severity scales", "مقیاس‌های شدت"),
}

#: Evidence strengths, ordered weakest to strongest. Used to prevent a review
#: from being rendered with the same weight as a randomised trial.
EVIDENCE_ORDER: list[str] = [
    "traditional",
    "in_vitro",
    "animal",
    "case_report",
    "observational",
    "rct",
    "systematic_review",
    "guideline",
]

EVIDENCE_LABELS: dict[str, tuple[str, str]] = {
    "traditional": ("Traditional use only", "فقط مصرف سنتی"),
    "in_vitro": ("Laboratory (in vitro)", "آزمایشگاهی (درون‌کشت)"),
    "animal": ("Animal study", "مطالعهٔ حیوانی"),
    "case_report": ("Case report", "گزارش مورد"),
    "observational": ("Observational study", "مطالعهٔ مشاهده‌ای"),
    "rct": ("Randomised controlled trial", "کارآزمایی تصادفی‌شده"),
    "systematic_review": ("Systematic review / meta-analysis", "مرور نظام‌مند / فراتحلیل"),
    "guideline": ("Guideline recommendation", "توصیهٔ راهنما"),
}

#: Recommendation strength, kept separate from evidence strength because a
#: guideline-grade recommendation can rest on moderate evidence and vice versa.
RECOMMENDATION_CLASSES: dict[str, tuple[str, str]] = {
    "standard": ("Standard of care", "استاندارد درمان"),
    "conditional": ("Conditional recommendation", "توصیهٔ مشروط"),
    "experimental": ("Experimental", "آزمایشی"),
    "off_label": ("Off-label", "خارج از برچسب"),
}


@dataclass
class Claim:
    """One sourced statement. The atomic unit of the knowledge base."""

    text_en: str
    text_fa: str
    source: str | None = None
    url: str | None = None
    year: int | None = None
    verified: bool = True
    evidence: str | None = None
    caveat_en: str | None = None
    caveat_fa: str | None = None

    @property
    def is_gap(self) -> bool:
        return not self.verified or not self.source

    def as_dict(self) -> dict[str, Any]:
        return {
            "text_en": self.text_en,
            "text_fa": self.text_fa,
            "source": self.source,
            "url": self.url,
            "year": self.year,
            "verified": self.verified and bool(self.source),
            "evidence": self.evidence,
            "evidence_label_en": EVIDENCE_LABELS.get(self.evidence or "", ("", ""))[0] or None,
            "evidence_label_fa": EVIDENCE_LABELS.get(self.evidence or "", ("", ""))[1] or None,
            "caveat_en": self.caveat_en,
            "caveat_fa": self.caveat_fa,
            "is_gap": self.is_gap,
        }


@dataclass
class ProfileAudit:
    """The result of checking a profile against the schema."""

    slug: str
    filled: list[str] = field(default_factory=list)
    gaps: list[str] = field(default_factory=list)
    unverified_claims: list[str] = field(default_factory=list)
    unsourced_claims: int = 0
    total_claims: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "slug": self.slug,
            "filled_fields": len(self.filled),
            "declared_gaps": len(self.gaps),
            "gap_fields": self.gaps,
            "gap_labels_en": [FIELD_LABELS.get(g, (g, g))[0] for g in self.gaps],
            "gap_labels_fa": [FIELD_LABELS.get(g, (g, g))[1] for g in self.gaps],
            "total_claims": self.total_claims,
            "unsourced_claims": self.unsourced_claims,
            # The one number a reader should look at when judging depth.
            "completeness": round(100 * len(self.filled) / max(1, len(self.filled) + len(self.gaps))),
        }


def _count_claims(value: Any) -> tuple[int, int]:
    """Walk a profile fragment and count (claims, unsourced claims)."""
    total = unsourced = 0
    if isinstance(value, list):
        for item in value:
            t, u = _count_claims(item)
            total += t
            unsourced += u
    elif isinstance(value, dict):
        if "text_en" in value and "text_fa" in value:
            total += 1
            if not value.get("source") or value.get("verified") is False:
                unsourced += 1
        else:
            for item in value.values():
                t, u = _count_claims(item)
                total += t
                unsourced += u
    return total, unsourced


def audit_profile(slug: str, profile: dict[str, Any]) -> ProfileAudit:
    """Check one profile against REQUIRED_FIELDS.

    A field counts as *filled* when it has content with at least one sourced
    claim. Content that exists but has no source is counted as a gap **and**
    reported in `unverified_claims`, because presence is not provenance.
    """
    result = ProfileAudit(slug=slug)

    for section, fields in REQUIRED_FIELDS.items():
        block = profile.get(section) or {}
        for name in fields:
            value = block.get(name) if isinstance(block, dict) else None

            if value in (None, "", [], {}):
                result.gaps.append(name)
                continue

            total, unsourced = _count_claims(value)
            result.total_claims += total
            result.unsourced_claims += unsourced

            if total == 0:
                # e.g. a plain string like name_en: present but not a claim.
                result.filled.append(name)
            elif unsourced == total:
                # Everything here lacks a source. That is a gap wearing content.
                result.gaps.append(name)
                result.unverified_claims.append(name)
            else:
                result.filled.append(name)
                if unsourced:
                    result.unverified_claims.append(name)

    return result


def compare_profiles(audits: list[ProfileAudit]) -> list[dict[str, Any]]:
    """Rank profiles by completeness so the thinnest disease is visible first.

    A platform that advertises eight conditions but sources one of them properly
    should say so at the top of the list, not bury it.
    """
    rows = [a.as_dict() for a in audits]
    rows.sort(key=lambda r: (r["completeness"], r["slug"]))
    return rows
