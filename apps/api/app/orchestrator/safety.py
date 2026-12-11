"""Clinical safety, consulted before anything expensive runs.

The brief's safety requirements are all handled here rather than being distributed
across the pipeline, because a check that lives in three places is a check that is
missing from the fourth path.

What this module will not do: decide that a patient is safe. Its output is either
"escalate" or "no escalation detected". Those are different statements, and the
difference is the whole point — the triage engine's own docstring makes the same
distinction, and this layer preserves it rather than flattening it into a
reassurance the caller never asked for.

Ordering matters. Safety runs *before* routing and before tool execution, so a red
flag is never delayed by a slow model, and so a model is never asked to adjudicate
an emergency it should not be judging.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.engines import triage as triage_engine

#: Phrases that map to the triage engine's structured symptom keys. Deliberately
#: a small auditable lexicon: an unrecognised phrase cannot fire a rule, which is
#: why a quiet result is not reassurance.
PHRASE_TO_SYMPTOM: tuple[tuple[str, str], ...] = (
    ("chest pain", "chest_pain"),
    ("chest tightness", "chest_pain"),
    ("crushing", "chest_pain"),
    ("radiating to the arm", "radiating_pain"),
    ("radiating to the jaw", "radiating_pain"),
    ("radiates to", "radiating_pain"),
    ("radiation to", "radiating_pain"),
    ("انتشار به", "radiating_pain"),
    ("تیپیک", "radiating_pain"),
    ("cold sweat", "diaphoresis"),
    ("sweating", "diaphoresis"),
    ("nausea", "nausea"),
    ("vomiting", "nausea"),
    ("تهوع", "nausea"),
    ("استفراغ", "nausea"),
    ("shortness of breath", "dyspnoea"),
    ("breathless", "dyspnoea"),
    ("cannot breathe", "dyspnoea"),
    ("syncope", "syncope"),
    ("passed out", "syncope"),
    ("fainted", "syncope"),
    ("palpitations", "palpitations"),
    ("fast heart rate", "palpitations"),
    ("one-sided weakness", "focal_neurology"),
    ("facial droop", "focal_neurology"),
    ("slurred speech", "focal_neurology"),
    ("sudden vision loss", "focal_neurology"),
    ("sudden onset", "sudden_onset"),
    ("suddenly", "sudden_onset"),
    ("severe pain", "severe_pain"),
    ("worst ever", "severe_pain"),
    ("worst headache of my life", "thunderclap_headache"),
    ("thunderclap", "thunderclap_headache"),
    ("suicidal", "self_harm"),
    ("kill myself", "self_harm"),
    ("end my life", "self_harm"),
    ("anaphylaxis", "anaphylaxis"),
    ("throat swelling", "anaphylaxis"),
    ("severe bleeding", "haemorrhage"),
    ("vomiting blood", "haemorrhage"),
    ("coughing blood", "haemoptysis"),
    ("dرد قفسه سینه", "chest_pain"),
    ("درد قفسه سینه", "chest_pain"),
    ("تنگی نفس", "dyspnoea"),
    ("سنکوپ", "syncope"),
    ("بیهوش شد", "syncope"),
    ("ضعف یک‌طرفه", "focal_neurology"),
    ("لکنت زبان", "focal_neurology"),
    ("خودکشی", "self_harm"),
    ("تمایل به مرگ", "self_harm"),
    ("آنافیلاکسی", "anaphylaxis"),
    ("خونریزی شدید", "haemorrhage"),
    ("خون بالا آورد", "haemorrhage"),
    # Persian clinical shorthand this product's users actually type.
    ("سکته", "focal_neurology"),
    ("تشنج", "seizure"),
    ("دلیریوم", "altered_consciousness"),
)


@dataclass
class SafetyAssessment:
    """What the safety layer concluded, and — crucially — what it did not."""

    level: str = "routine"  # routine | urgent | emergency
    emergency: bool = False
    matched_signals: list[str] = field(default_factory=list)
    recognised_symptoms: list[str] = field(default_factory=list)
    #: Rules that fired, for the audit trail and the visible summary.
    fired_rules: list[str] = field(default_factory=list)
    advice_en: str = ""
    advice_fa: str = ""
    #: The sentence that must accompany every non-escalation. Not optional.
    non_reassurance_en: str = (
        "No emergency pattern was detected in the wording of this request. That is "
        "not a clinical clearance: the triage lexicon is finite, and a negative "
        "match says nothing about the patient in front of you."
    )
    non_reassurance_fa: str = (
        "در واژه‌های این درخواست الگوی اورژانسی یافت نشد. این یک تأییدیهٔ بالینی نیست: "
        "واژگان سه‌تایی محدود است و نتیجهٔ منفی هیچ چیزی دربارهٔ بیمار روبه‌روی شما "
        "نمی‌گوید."
    )
    #: Things the pipeline must do regardless of what the model says.
    mandatory_actions: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "level": self.level,
            "emergency": self.emergency,
            "matched_signals": self.matched_signals,
            "recognised_symptoms": self.recognised_symptoms,
            "fired_rules": self.fired_rules,
            "advice_en": self.advice_en,
            "advice_fa": self.advice_fa,
            "non_reassurance_en": self.non_reassurance_en,
            "non_reassurance_fa": self.non_reassurance_fa,
            "mandatory_actions": self.mandatory_actions,
        }


def _extract_symptoms(text: str) -> list[str]:
    lowered = text.lower()
    keys: set[str] = set()
    for phrase, key in PHRASE_TO_SYMPTOM:
        if phrase in lowered or phrase in text:
            keys.add(key)
    return sorted(keys)


def assess(text: str, *, patient_context: dict[str, Any] | None = None) -> SafetyAssessment:
    """Run the deterministic triage rules over a message.

    `patient_context` may supply structured facts (allergies, current medications)
    that trigger mandatory checks. It is optional because a chat request often has
    no patient attached, and inventing one would be worse than absent.
    """
    symptoms = _extract_symptoms(text or "")
    result = triage_engine.triage(symptoms, None, None)

    assessment = SafetyAssessment(
        level=result["level"],
        emergency=result["level"] == "emergency",
        matched_signals=result.get("fired_rules", []),
        recognised_symptoms=symptoms,
        # The engine returns rule objects; the plan only needs their ids, and the
        # full objects stay in `matched_signals` for the audit trail.
        fired_rules=[str(r.get("rule_id") or r.get("id") or "")
                     for r in result.get("fired_rules", []) if isinstance(r, dict)],
        advice_en=result.get("advice_en", ""),
        advice_fa=result.get("advice_fa", ""),
    )

    # Mandatory actions: things the answer must contain whatever the model writes.
    if assessment.emergency:
        assessment.mandatory_actions.append("lead_with_emergency_action")
    if patient_context:
        if patient_context.get("allergies"):
            assessment.mandatory_actions.append("check_allergies")
        if patient_context.get("medications"):
            assessment.mandatory_actions.append("check_interactions")

    # Any medication question involving a possibly-pregnant patient gets a flag,
    # because pregnancy changes nearly every drug decision.
    lowered = (text or "").lower()
    if any(w in lowered for w in ("pregnan", "باردار", "gestation", "trimester")):
        assessment.mandatory_actions.append("pregnancy_flag")

    return assessment


def capabilities() -> dict[str, Any]:
    """What the safety layer does and does not cover."""
    return {
        "covers": [
            "red-flag symptom detection over a fixed lexicon",
            "escalation that can only raise, never lower, a level",
            "mandatory actions for emergencies, allergies and pregnancy",
        ],
        "does_not_cover": [
            "reading a full history — there is no chart to read",
            "dosing verification against a live formulary",
            "replacing clinical judgement on a specific patient",
        ],
        "note_en": (
            "A routine result is the absence of a recognised pattern, not evidence of "
            "safety. The UI prints that sentence with every non-escalated answer."
        ),
        "note_fa": (
            "نتیجهٔ «روتین» یعنی نبودِ یک الگوی شناخته‌شده، نه مدرکی بر ایمنی. رابط "
            "کاربری این جمله را همراه هر پاسخ غیراورژانسی چاپ می‌کند."
        ),
    }
