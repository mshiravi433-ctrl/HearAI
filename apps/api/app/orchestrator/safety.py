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
    ("radiating to arm", "radiating_pain"),
    ("arm pain", "radiating_pain"),
    ("jaw pain", "radiating_pain"),
    ("درد بازو", "radiating_pain"),
    ("درد فک", "radiating_pain"),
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
    # Obstetric emergencies. Added after a real query — "pregnant ... severe
    # headache and BP 165/110" — routed to neurology and fired no rule. Severe
    # hypertension with headache after 20 weeks is pre-eclampsia until excluded,
    # and the eclamptic seizure is what the rule exists to pre-empt.
    ("preeclampsia", "obstetric_hypertension"),
    ("pre-eclampsia", "obstetric_hypertension"),
    ("eclampsia", "obstetric_hypertension"),
    ("پره\u200cاکلامپسی", "obstetric_hypertension"),
    ("پره اکلامپسی", "obstetric_hypertension"),
    ("اکلامپسی", "obstetric_hypertension"),
    ("severe headache in pregnancy", "obstetric_hypertension"),
    ("headache in pregnancy", "obstetric_hypertension"),
    ("سردرد در بارداری", "obstetric_hypertension"),
    ("vaginal bleeding in pregnancy", "obstetric_haemorrhage"),
    ("خونریزی در بارداری", "obstetric_haemorrhage"),
    ("placental abruption", "obstetric_haemorrhage"),
    ("جفت سرراهی", "obstetric_haemorrhage"),
    ("no fetal movement", "reduced_fetal_movement"),
    ("reduced fetal movement", "reduced_fetal_movement"),
    ("حرکت جنین", "reduced_fetal_movement"),
    ("vomiting blood", "haemorrhage"),
    ("coughing blood", "haemoptysis"),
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


#: Symptom keys that require two facts to be present but never adjacent.
#:
#: A clinician writes "pregnant at 34 weeks with severe headache and BP 165/110".
#: The dangerous combination is pregnancy *and* a severe headache *and* high
#: blood pressure, written in three separate clauses. Phrase matching cannot see
#: that: it looks for the literal string "headache in pregnancy", which nobody
#: types. Each entry below fires when every group has at least one hit anywhere
#: in the message.
CONJUNCTION_RULES: tuple[tuple[str, tuple[tuple[str, ...], ...]], ...] = (
    (
        "obstetric_hypertension",
        (
            ("pregnan", "باردار", "gestation", "antenatal", "postpartum", "weeks gestation"),
            ("headache", "سردرد", "blurred vision", "visual disturbance", "دوبینی"),
        ),
    ),
    (
        "obstetric_hypertension",
        (
            ("pregnan", "باردار", "gestation", "antenatal", "postpartum", "weeks gestation"),
            ("bp 1", "blood pressure", "فشار خون", "/110", "/100", "/105", "/120"),
        ),
    ),
    (
        "obstetric_haemorrhage",
        (
            ("pregnan", "باردار", "gestation", "antenatal", "postpartum"),
            ("bleeding", "blood loss", "خونریزی", "hemorrhage", "haemorrhage"),
        ),
    ),
    (
        "reduced_fetal_movement",
        (
            ("pregnan", "باردار", "gestation", "antenatal"),
            ("no movement", "reduced movement", "حرکت نمی", "کم شده", "not moving"),
        ),
    ),
)


#: Negations that invert a clinical finding when they sit right before it.
#:
#: "headache for 3 days, no pregnancy" fired a pre-eclampsia emergency, because
#: the substring "pregnan" is inside "no pregnancy". A false emergency is not a
#: safe error: it teaches the reader that the banner means nothing, and the next
#: real one gets ignored. Only a short window is checked — "no chest pain but
#: crushing arm pain" must still fire on the arm pain.
_NEGATIONS = (
    "no ", "not ", "non-", "without ", "denies ", "negative for ", "ruled out ",
    "بدون ", "ندارد", "نفی ", "خیر",
)


#: Clause separators. A negation must not reach across one of these, or
#: "not pregnant, sudden chest pain radiating to arm" loses the cardiac
#: emergency because the "not" is borrowed from the previous clause.
_CLAUSE_BREAKS = (",", ".", ";", " but ", " however ", "،", "؛")


def _clause_before(lowered: str, pos: int) -> str:
    """The text between the previous clause boundary and `pos`."""
    start = 0
    for sep in _CLAUSE_BREAKS:
        idx = lowered.rfind(sep, 0, pos)
        # rfind returns -1 when absent, and -1 + len(sep) is a *valid* index for
        # any separator longer than one character: the absent ' but ' moved
        # `start` to 4 and swallowed the "no " that negated the next term. The
        # sentinel has to be checked, not arithmetic'd.
        if idx >= 0:
            start = max(start, idx + len(sep))
    return lowered[start:pos]


def _negated(lowered: str, term: str) -> bool:
    """True when every occurrence of `term` is negated within its own clause."""
    start = 0
    positions: list[int] = []
    while True:
        i = lowered.find(term, start)
        if i < 0:
            break
        positions.append(i)
        start = i + 1
    if not positions:
        return False
    for pos in positions:
        window = _clause_before(lowered, pos)[-24:]
        if not any(neg in window for neg in _NEGATIONS):
            return False  # at least one un-negated occurrence
    return True


def _present(lowered: str, term: str) -> bool:
    return term in lowered and not _negated(lowered, term)


def _extract_symptoms(text: str) -> list[str]:
    lowered = text.lower()
    keys: set[str] = set()
    # A symptom asserted anywhere outranks the same symptom denied elsewhere.
    # "no chest pain but crushing arm pain" denies chest pain and asserts it in
    # the same breath; the assertion is the clinically relevant half.
    asserted: set[str] = set()
    denied: set[str] = set()
    for phrase, key in PHRASE_TO_SYMPTOM:
        if phrase in lowered or phrase in text:
            if _negated(lowered, phrase):
                denied.add(key)
            else:
                asserted.add(key)
    keys.update(asserted)
    keys.update(denied - asserted)

    # Co-occurrence. See CONJUNCTION_RULES: the facts are real and present, just
    # not adjacent, and a rule that only reads adjacency misses them.
    for key, groups in CONJUNCTION_RULES:
        if all(any(_present(lowered, term) for term in group) for group in groups):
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
