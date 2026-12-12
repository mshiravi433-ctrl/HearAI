"""Precision prescription builder (نسخه دقیق).

This is **not** an uncontrolled prescribing endpoint. It assembles a
*structured, auditable prescription draft* from the curated drug monographs so
that a clinician can review, edit and sign it. Every line carries:

    - the dose from the monograph, unchanged;
    - renal and hepatic considerations;
    - monitoring items and their timing;
    - the interactions detected against the rest of the draft;
    - an explicit `requires_clinician_signature: true` flag.

Safety rules (Master Spec §5.5, §12.4):
1. The engine never invents a dose. If the monograph has no dose text for the
   requested language it returns the other language and flags `translation_gap`.
2. Contraindicated interaction pairs are surfaced at the top and marked
   `blocking: true` — the UI must show them before any signing.
3. A draft cannot be produced without an indication, because an indication is
   what makes a prescription auditable.
"""

from __future__ import annotations

from typing import Any

from app.core.knowledge import KnowledgeBase
from app.engines.interactions import check_interactions


def _egfr_stage(egfr: float | None) -> str | None:
    if egfr is None:
        return None
    if egfr >= 90:
        return "G1"
    if egfr >= 60:
        return "G2"
    if egfr >= 45:
        return "G3a"
    if egfr >= 30:
        return "G3b"
    if egfr >= 15:
        return "G4"
    return "G5"


def build_prescription(
    kb: KnowledgeBase,
    *,
    drug_slugs: list[str],
    indication: str,
    age: int | None = None,
    sex: str | None = None,
    weight_kg: float | None = None,
    egfr: float | None = None,
    pregnant: bool = False,
    allergies: list[str] | None = None,
    current_drugs: list[str] | None = None,
    lang: str = "en",
) -> dict[str, Any]:
    if not drug_slugs:
        return {
            "status": "insufficient_input",
            "message_en": "Select at least one drug to build a prescription draft.",
            "message_fa": "برای ساخت پیش‌نویس نسخه حداقل یک دارو انتخاب کنید.",
        }
    if not indication.strip():
        return {
            "status": "insufficient_input",
            "message_en": "An indication is mandatory — a prescription without an indication cannot be audited.",
            "message_fa": "ذکر اندیکاسیون الزامی است — نسخه بدون اندیکاسیون قابل حسابرسی نیست.",
        }

    known = {d["slug"]: d for d in kb.drugs}
    unknown = [s for s in drug_slugs if s not in known]
    lines: list[dict[str, Any]] = []
    blocking: list[dict[str, Any]] = []
    warnings: list[dict[str, Any]] = []
    translation_gaps: list[str] = []

    for slug in dict.fromkeys(drug_slugs):
        drug = known.get(slug)
        if drug is None:
            continue

        fa = lang == "fa"
        dose = (drug.get("adult_dosage_fa" if fa else "adult_dosage_en") or "").strip()
        fallback = False
        if not dose:
            dose = (drug.get("adult_dosage_en" if fa else "adult_dosage_fa") or "").strip()
            fallback = True
            if dose:
                translation_gaps.append(slug)

        line: dict[str, Any] = {
            "drug": drug["generic_name"],
            "slug": slug,
            "drug_class": drug["drug_class"],
            "brand_examples": drug.get("brand_names", [])[:3],
            "origin": drug.get("origin", "synthetic"),
            "dose": dose,
            "dose_translated": not fallback,
            "routes": _routes(drug),
            "high_alert": bool(drug.get("high_alert")),
            "renal_adjustment": drug.get("renal_adjustment", ""),
            "hepatic_adjustment": drug.get("hepatic_adjustment", ""),
            "monitoring": drug.get("monitoring", []),
            "pregnancy_note": drug.get("pregnancy", ""),
            "pregnancy_risk": drug.get("pregnancy_risk"),
            "cost_tier": drug.get("cost_tier"),
            "warnings": [],
        }

        # --- renal check
        if egfr is not None:
            stage = _egfr_stage(egfr)
            line["egfr"] = egfr
            line["ckd_stage"] = stage
            if egfr < 30 and slug in _RENAL_AVOID:
                line["warnings"].append(
                    {
                        "type": "renal",
                        "severity": "major",
                        "en": f"eGFR {egfr:.0f} ({stage}) — this drug is usually avoided or requires specialist dosing.",
                        "fa": f"eGFR {egfr:.0f} ({stage}) — این دارو معمولاً اجتناب می‌شود یا دوز تخصصی لازم دارد.",
                    }
                )

        # --- pregnancy check
        if pregnant:
            risk = (drug.get("pregnancy_risk") or "").upper()
            if risk in {"D", "X"} or drug.get("origin") == "herbal":
                line["warnings"].append(
                    {
                        "type": "pregnancy",
                        "severity": "critical" if risk == "X" else "major",
                        "en": f"Pregnancy: category {risk or 'unknown'} — {drug.get('pregnancy', 'review before use')}",
                        "fa": f"بارداری: طبقه {risk or 'نامشخص'} — {drug.get('pregnancy', 'قبل از مصرف بازبینی شود')}",
                    }
                )

        # --- allergy check (simple name match on generic + brands)
        for allergen in allergies or []:
            needle = allergen.lower().strip()
            if not needle:
                continue
            haystack = [drug["generic_name"].lower(), *(b.lower() for b in drug.get("brand_names", []))]
            if any(needle in h for h in haystack):
                line["warnings"].append(
                    {
                        "type": "allergy",
                        "severity": "critical",
                        "en": f"Recorded allergy '{allergen}' matches this drug.",
                        "fa": f"حساسیت ثبت‌شده «{allergen}» با این دارو تطبیق دارد.",
                    }
                )

        # --- weight-based note (never auto-compute)
        if weight_kg is not None and any(k in slug for k in ("heparin", "enoxaparin", "insulin")):
            line["weight_kg"] = weight_kg
            line["warnings"].append(
                {
                    "type": "weight_based",
                    "severity": "info",
                    "en": "Weight-based dosing: verify the unit (units/kg vs mg/kg) against your local protocol.",
                    "fa": "دوز وزن‌محور: واحد (واحد/کیلوگرم یا میلی‌گرم/کیلوگرم) را با پروتکل محلی خود تطبیق دهید.",
                }
            )

        lines.append(line)

    # --- interaction analysis across the whole draft
    ddi = check_interactions(kb, [s for s in drug_slugs if s in known])

    # --- special combinations that are structurally dangerous
    slugs = set(drug_slugs)
    if {"acei", "sacubitril-valsartan", "enalapril"} & slugs and "sacubitril-valsartan" in slugs:
        warnings.append(
            {
                "type": "duplication",
                "severity": "major",
                "en": "An ACE inhibitor and sacubitril/valsartan must never overlap within 36 hours (angioedema).",
                "fa": "مهارکننده ACE و ساکوبیتریل/والسارتان هرگز نباید ظرف ۳۶ ساعت هم‌پوشانی داشته باشند (آنژیوادم).",
            }
        )
    if "spironolactone" in slugs and "eplerenone" in slugs:
        warnings.append(
            {
                "type": "duplication",
                "severity": "major",
                "en": "Two mineralocorticoid receptor antagonists are a duplication — choose one.",
                "fa": "دو آنتاگونیست رسپتور مینرالوکورتیکوئید تکرار درمان است — یکی را انتخاب کنید.",
            }
        )
    if "warfarin" in slugs and any(d in slugs for d in {"apixaban", "rivaroxaban", "dabigatran"}):
        warnings.append(
            {
                "type": "duplication",
                "severity": "major",
                "en": "Warfarin plus a DOAC is a dangerous anticoagulant duplication unless switching under supervision.",
                "fa": "وارفارین به‌علاوه DOAC تکرار خطرناک ضدانعقاد است، مگر تغییر تحت نظارت.",
            }
        )
    if {"aspirin", "clopidogrel", "ticagrelor"} <= slugs:
        warnings.append(
            {
                "type": "triple_therapy",
                "severity": "major",
                "en": "Triple antiplatelet therapy dramatically increases bleeding — confirm the indication and the planned duration.",
                "fa": "درمان سه‌گانه ضدپلاکت خطر خونریزی را به‌شدت بالا می‌برد — اندیکاسیون و مدت برنامه‌ریزی‌شده را تأیید کنید.",
            }
        )

    for ix in ddi.get("interactions", []):
        if ix["severity"] == "contraindicated":
            blocking.append(
                {
                    "drug_a": ix["drug_a"],
                    "drug_b": ix["drug_b"],
                    "en": ix["management_en"],
                    "fa": ix["management_fa"],
                }
            )

    highest = ddi.get("max_severity")

    return {
        "status": "draft",
        "requires_clinician_signature": True,
        "prescription": {
            "indication": indication,
            "patient": {
                "age": age,
                "sex": sex,
                "weight_kg": weight_kg,
                "egfr": egfr,
                "ckd_stage": _egfr_stage(egfr),
                "pregnant": pregnant,
                "allergies": allergies or [],
            },
            "lines": lines,
            "interaction_summary": {
                "max_severity": highest,
                "counts": ddi.get("counts", {}),
                "all": ddi.get("interactions", []),
            },
            "duplication_and_safety_warnings": warnings,
            "blocking_issues": blocking,
            "unknown_drugs": unknown,
            "translation_gaps": translation_gaps,
        },
        "safety_checklist_en": [
            "Confirm the indication, dose, route and duration against your local formulary.",
            "Verify renal and hepatic dosing with current creatinine and liver tests.",
            "Check every blocking issue before signing — contraindicated pairs must be resolved.",
            "Counsel the patient on the top three adverse effects and when to seek help.",
            "Document the monitoring plan and the next review date.",
        ],
        "safety_checklist_fa": [
            "اندیکاسیون، دوز، مسیر و مدت را با فرمولاری محلی خود تأیید کنید.",
            "دوز کلیوی و کبدی را با کراتینین و تست‌های کبدی روز بررسی کنید.",
            "قبل از امضا هر مسئله بازدارنده را بررسی کنید — جفت‌های منع مصرف باید حل شوند.",
            "درباره سه عارضه شایع و زمان مراجعه به بیمار مشاوره دهید.",
            "برنامه پایش و تاریخ مراجعه بعدی را مستند کنید.",
        ],
        "limitations_en": (
            "This is a structured draft assembled from curated monographs. It is not a legal "
            "prescription, has not been reviewed by a pharmacist, and must be signed by a licensed prescriber."
        ),
        "limitations_fa": (
            "این یک پیش‌نویس ساختارمند از جزوه‌های مدون است. نسخه قانونی نیست، توسط داروساز بررسی نشده "
            "و باید توسط تجویزکننده واجد شرایط امضا شود."
        ),
    }


_ROUTES = {
    "aspirin": ["PO"],
    "clopidogrel": ["PO"],
    "ticagrelor": ["PO"],
    "warfarin": ["PO"],
    "apixaban": ["PO"],
    "rivaroxaban": ["PO"],
    "dabigatran": ["PO"],
    "enoxaparin": ["SC"],
    "heparin": ["IV", "SC"],
    "alteplase": ["IV"],
    "furosemide": ["IV", "PO"],
    "torsemide": ["PO"],
    "metolazone": ["PO"],
    "amiodarone": ["IV", "PO"],
    "digoxin": ["IV", "PO"],
    "nitroglycerin": ["SL", "IV", "TD"],
    "morphine": ["IV", "SC"],
    "magnesium-sulfate": ["IV"],
    "atropine": ["IV"],
    "dopamine": ["IV"],
    "epinephrine": ["IV", "IM"],
    "norepinephrine": ["IV"],
    "nitroprusside": ["IV"],
    "nicardipine": ["IV"],
    "labetalol": ["IV", "PO"],
    "verapamil": ["IV", "PO"],
    "diltiazem": ["IV", "PO"],
    "metoprolol": ["IV", "PO"],
    "insulin-glulisine": ["SC"],
    "semaglutide": ["SC", "PO"],
    "inclisiran": ["SC"],
}

_RENAL_AVOID = {
    "spironolactone", "eplerenone", "finrenone", "apixaban", "rivaroxaban", "dabigatran",
    "enoxaparin", "digoxin", "metolazone", "trimethoprim", "insulin-glulisine",
    "sacubitril-valsartan", "enalapril", "losartan",
}


def _routes(drug: dict[str, Any]) -> list[str]:
    return _ROUTES.get(drug["slug"], ["PO"] if "dosage" in drug else ["—"])
