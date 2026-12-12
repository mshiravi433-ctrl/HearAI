"""Differential diagnosis engine with explicit evidence for/against.

Approach: transparent weighted scoring over the curated disease knowledge base.

- Every disease declares canonical `symptom_keys` (see data/seed/diseases.json)
  so matching is exact, auditable and language-independent.
- `key: true` symptoms carry a higher weight (pathognomonic/red-flag features).
- Risk factors, age, sex and red flags are explicit modifiers.
- For every candidate we record *supporting evidence*, *conflicting evidence*
  and *missing data* — matching the 11-point diagnostic report structure in
  Master Spec §4.2.

The output `confidence` is a calibration placeholder: it is derived from the
normalised score and is explicitly labelled `heuristic`, because no model
calibration has been performed yet.
"""

from __future__ import annotations

from typing import Any

from app.core.knowledge import KnowledgeBase

RISK_FACTOR_BOOST = {
    "hypertension": {"hfref", "hfpef", "af", "ccs", "stemi", "nstemi", "aortic-dissection"},
    "diabetes": {"ccs", "stemi", "nstemi", "hfref", "hfpef"},
    "smoking": {"ccs", "stemi", "nstemi", "aortic-dissection", "pulmonary-embolism"},
    "hyperlipidaemia": {"ccs", "stemi", "nstemi", "severe-as"},
    "family_history_scd": {"hcm", "long-qt", "vt"},
    "obesity": {"af", "hfpef"},
    "sleep_apnoea": {"af", "hfpef"},
    "immobilisation": {"pulmonary-embolism"},
    "recent_surgery": {"pulmonary-embolism"},
    "iv_drug_use": {"infective-endocarditis"},
    "prosthetic_valve": {"infective-endocarditis"},
    "viral_illness": {"acute-pericarditis"},
    "pregnancy": {"aortic-dissection", "pulmonary-embolism"},
    "alcohol_excess": {"af", "long-qt"},
    "hypothyroidism": {"hfref", "acute-pericarditis"},
}

# Aliases so UI symptom chips and free-text symptom names map onto canonical keys.
SYMPTOM_ALIASES: dict[str, str] = {
    "shortness_of_breath": "dyspnoea",
    "breathlessness": "dyspnoea",
    "chest_tightness": "chest_pain",
    "chest_discomfort": "chest_pain",
    "heart_pounding": "palpitations",
    "fainting": "syncope",
    "swelling": "oedema",
    "ankle_swelling": "oedema",
    "leg_swelling": "leg_swelling",
    "lightheadedness": "presyncope",
    "irregular": "irregular_rr",
    "irregular_rhythm": "irregular_rr",
    "tearing_pain": "back_or_tearing_pain",
    "back_pain": "back_or_tearing_pain",
    "sweating": "diaphoresis",
}

# Age priors, kept explicit and conservative (0.5–1.0 points).
YOUNGER_PATTERN = {"long-qt", "hcm", "vt"}
OLDER_PATTERN = {"severe-as", "af", "hfpef", "complete-av-block"}
ACUTE_SYNDROMES = {"stemi", "nstemi", "aortic-dissection", "pulmonary-embolism"}
CHRONIC_SYNDROMES = {"hfref", "hfpef", "ccs", "severe-as", "hcm"}


def _normalise(symptoms: list[str]) -> set[str]:
    out: set[str] = set()
    for raw in symptoms:
        key = raw.lower().strip().replace(" ", "_").replace("-", "_")
        out.add(SYMPTOM_ALIASES.get(key, key))
    return out


def diagnose(
    kb: KnowledgeBase,
    symptoms: list[str],
    age: int | None = None,
    sex: str | None = None,
    risk_factors: list[str] | None = None,
    red_flags: list[str] | None = None,
    duration_days: int | None = None,
) -> dict[str, Any]:
    present = _normalise(symptoms)
    rf = {r.lower().strip() for r in (risk_factors or [])}
    flags = {f.lower().strip() for f in (red_flags or [])}

    scored: list[dict[str, Any]] = []

    for disease in kb.diseases:
        slug = disease["slug"]
        canonical = disease.get("symptom_keys") or []
        if not canonical:
            continue

        support: list[str] = []
        conflict: list[str] = []
        missing: list[str] = []
        score = 0.0

        # Symptom weighting: canonical key symptoms weigh more than supportive ones.
        # `key: true` symptoms dominate the top of each disease’s symptom list,
        # so position in `symptom_keys` encodes importance: the first N keys
        # align with the flagged key symptoms.
        key_symptoms = disease.get("key_symptom_keys") or canonical[:2]
        for key in canonical:
            if key in present:
                weight = 3.0 if key in key_symptoms else 1.5
                score += weight
                support.append(key.replace("_", " "))
            else:
                missing.append(key.replace("_", " "))

        if not support:
            # Risk factors alone should not surface a candidate in a symptom-led
            # differential: keep the list honest about the missing evidence.
            continue

        # Risk-factor evidence
        for factor in rf:
            if slug in RISK_FACTOR_BOOST.get(factor, set()):
                score += 1.25
                support.append(f"risk factor: {factor}")

        # Red flags escalate acute categories only
        if flags:
            if disease.get("category") in {"acute-coronary-syndrome", "vascular-disease", "arrhythmia"}:
                score += 0.75 * min(len(flags), 3)
                support.append(f"red flags: {', '.join(sorted(flags))}")
            else:
                conflict.append("red flags present but atypical for this diagnosis")

        # Age priors
        if age is not None:
            if slug in OLDER_PATTERN and age >= 65:
                score += 1.0
                support.append(f"age {age} raises the prior")
            if slug in YOUNGER_PATTERN and age < 40:
                score += 0.75
                support.append(f"younger age ({age}) fits an inherited/channelopathy pattern")
            if slug == "aortic-dissection" and age > 60 and "hypertension" in rf:
                score += 1.0
                support.append("older age with hypertension raises dissection risk")

        if slug == "takotsubo" and sex and sex.lower().startswith("f") and age and age > 50:
            score += 0.75
            support.append("postmenopausal pattern consistent with stress cardiomyopathy")

        # Time course
        if duration_days is not None:
            if slug in ACUTE_SYNDROMES and duration_days >= 2:
                score -= 1.0
                conflict.append("acute syndromes usually present within hours")
            if slug in CHRONIC_SYNDROMES and duration_days >= 14:
                score += 0.5
                support.append("subacute/chronic course fits better")

        scored.append(
            {
                "slug": slug,
                "name_en": disease["name_en"],
                "name_fa": disease["name_fa"],
                "category": disease["category"],
                "raw_score": round(score, 2),
                "matched_symptoms": len(support),
                "supporting_evidence": support,
                "conflicting_evidence": conflict,
                "missing_data": missing[:6],
            }
        )

    scored.sort(key=lambda x: (x["raw_score"], x["matched_symptoms"]), reverse=True)
    top = scored[:6]
    total = sum(max(0.0, t["raw_score"]) for t in top) or 1.0

    for index, item in enumerate(top, start=1):
        item["rank"] = index
        item["heuristic_confidence"] = round(50.0 * max(0.0, item["raw_score"]) / total, 1)
        item["confidence_type"] = "heuristic-uncalibrated"

    data_gaps = sorted({m for t in top for m in t["missing_data"]})[:10]

    return {
        "engine": "rules+weighted-evidence",
        "disclaimer_en": (
            "This differential is a heuristic hypothesis list generated from a curated knowledge base. "
            "It is not a diagnosis, is not calibrated, and must be reviewed by a clinician."
        ),
        "disclaimer_fa": (
            "این تشخیص‌های افتراقی فهرست فرضیه‌های ابتکاری از یک پایگاه دانش محدود است؛ تشخیص نیست، "
            "کالیبره نشده و باید توسط پزشک بررسی شود."
        ),
        "input": {
            "symptoms": sorted(present),
            "risk_factors": sorted(rf),
            "red_flags": sorted(flags),
            "age": age,
            "sex": sex,
            "duration_days": duration_days,
        },
        "differential": top,
        "missing_information": data_gaps,
        "next_steps_en": [
            "Record vital signs: BP in both arms, HR, SpO2, temperature, respiratory rate.",
            "12-lead ECG within 10 minutes if chest pain or palpitations.",
            "High-sensitivity troponin if ACS is considered; NT-proBNP if heart failure is considered.",
            "Review prior ECGs, echocardiograms and medication lists.",
        ],
        "next_steps_fa": [
            "ثبت علائم حیاتی: فشار خون در هر دو بازو، ضربان، SpO2، دما و تعداد تنفس.",
            "نوار قلب ۱۲ لید در ۱۰ دقیقه در صورت درد قفسه سینه یا تپش قلب.",
            "تروپونین با حساسیت بالا در شک به ACS؛ NT-proBNP در شک به نارسایی قلبی.",
            "بازبینی نوارهای قبلی، اکو و فهرست داروهای بیمار.",
        ],
    }
