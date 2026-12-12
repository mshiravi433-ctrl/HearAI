"""Medical intent recognition.

The physician types. That is the whole interface. This module turns their words
into a structured task without asking them to pick an agent, a model, or a
workflow.

Five levels, as specified:

    L1  intent         what kind of request is this
    L2  specialty      which body of knowledge owns it
    L3  task           what specifically to do
    L4  tools          what can be computed rather than guessed
    L5  requirements   evidence, safety, and what is missing

Design decisions, each of which rejects an easier approach:

**Rules, not a classifier model.** A trained intent classifier would be more
robust to paraphrase and impossible to audit. In a clinical product the routing
decision must be explainable — "you mentioned chest pain and troponin, so this
went to cardiology and the HEART score is applicable" is a sentence a physician
can check. A softmax cannot be checked. The rule set is small, explicit, and
testable, which is the correct trade at this scale.

**Persian is first-class.** Half this project's users type Persian. Matching
English keywords only would route them to a silent general fallback, which reads
as "the system understood nothing" while it actually understood nothing. Persian
keywords live in the specialty registry beside the English ones.

**Missing information is a first-class output.** The planner needs to know what it
lacks *before* it writes an answer, so `missing` is computed here from which
slots an intent requires, not improvised later by a language model.

**Emergency detection is independent of classification.** A cardiac emergency
asked in an oncology thread must still escalate. `safety.py` owns red flags, but
the signal is computed here so that it travels with the intent.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.orchestrator import specialties as spec

# ---------------------------------------------------------------------- intents

#: L1 intents. Each maps to a planner strategy and an answer shape.
INTENTS: dict[str, dict[str, str]] = {
    "question": {
        "en": "Medical question",
        "fa": "پرسش پزشکی",
        "shape": "explanation",
    },
    "case": {
        "en": "Clinical case analysis",
        "fa": "تحلیل مورد بالینی",
        "shape": "reasoning",
    },
    "differential": {
        "en": "Differential diagnosis",
        "fa": "تشخیص افتراقی",
        "shape": "differential",
    },
    "drug": {
        "en": "Drug information",
        "fa": "اطلاعات دارو",
        "shape": "drug",
    },
    "interaction": {
        "en": "Drug interaction check",
        "fa": "بررسی تداخل دارویی",
        "shape": "drug",
    },
    "dose": {
        "en": "Dose support",
        "fa": "پشتیبانی دوز",
        "shape": "drug",
    },
    "ecg": {
        "en": "ECG analysis",
        "fa": "تحلیل نوار قلب",
        "shape": "waveform",
    },
    "lab": {
        "en": "Laboratory interpretation",
        "fa": "تفسیر آزمایشگاه",
        "shape": "table",
    },
    "imaging": {
        "en": "Imaging or pathology report interpretation",
        "fa": "تفسیر گزارش تصویربرداری یا پاتولوژی",
        "shape": "report",
    },
    "document": {
        "en": "Document summarisation",
        "fa": "خلاصه‌سازی سند",
        "shape": "summary",
    },
    "guideline": {
        "en": "Guideline or evidence search",
        "fa": "جست‌وجوی راهنما و شواهد",
        "shape": "evidence",
    },
    "comparison": {
        "en": "Treatment or drug comparison",
        "fa": "مقایسهٔ درمان یا دارو",
        "shape": "table",
    },
    "risk": {
        "en": "Risk assessment",
        "fa": "ارزیابی خطر",
        "shape": "calculator",
    },
    "prognosis": {
        "en": "Prognostic assessment",
        "fa": "ارزیابی پیش‌آگهی",
        "shape": "reasoning",
    },
    "note": {
        "en": "Clinical documentation",
        "fa": "مستندسازی بالینی",
        "shape": "document",
    },
    "education": {
        "en": "Medical education",
        "fa": "آموزش پزشکی",
        "shape": "explanation",
    },
    "emergency": {
        "en": "Emergency warning",
        "fa": "هشدار اورژانسی",
        "shape": "alert",
    },
}

#: Keyword → intent. Ordered: the first match wins, so specific patterns precede
#: general ones. Regex where a stem is needed, plain substring otherwise.
_INTENT_RULES: list[tuple[str, str]] = [
    # documentation and structured output
    ("note", r"\b(soap note|discharge summary|admission note|clinical note|referral letter|"
             r"write (?:a|the) note|document(?:ation)? for)\b"),
    ("note", r"(یادداشت بالینی|خلاصهٔ ترخیص|نامهٔ ارجاع|سوپ)"),
    # measured / signal inputs
    ("ecg", r"\b(ecg|ekg|electrocardiogram|qtc|pr interval|st segment|t wave|"
            r"axis deviation|bundle branch)\b"),
    ("ecg", r"(نوار قلب|الکتروکاردیوگرام|قطعهٔ st|موج t|کیوتی)"),
    ("lab", r"\b(lab|labs|laboratory|haemoglobin|hemoglobin|creatinine|sodium|potassium|"
            r"bicarbonate|anion gap|white cell|platelet count|troponin level|tsh level|"
            r"reference range|blood test)\b"),
    ("lab", r"(آزمایش|آزمایشگاه|هموگلوبین|کراتینین|سدیم|پتاسیم|گلبول سفید|محدودهٔ مرجع)"),
    ("imaging", r"\b(chest x-?ray|ct scan|mri|ultrasound|radiograph|x-?ray report|"
                r"radiology report|pathology report|biopsy report|histology|"
                r"interpret (?:this|the) (?:film|scan|image))\b"),
    ("imaging", r"(رادیوگرافی|سی‌تی|ام‌آر‌آی|سونوگرافی|گزارش رادیولوژی|گزارش پاتولوژی)"),
    # pharmacology
    ("interaction", r"\b(interact\w*|drug[- ]drug|contraindicat\w*|can (?:i|we) (?:give|combine)|"
                    r"take .* together|safe to combine)\b"),
    ("interaction", r"(تداخل|همزمان|با هم مصرف|منع مصرف)"),
    ("dose", r"\b(dose|dosing|dosage|mg/kg|how much .* (?:give|administer)|titrat\w+|"
             r"renal adjust\w*|hepatic adjust\w*|loading dose)\b"),
    ("dose", r"(دوز|مقدار مصرف|تنظیم دوز|دوز بارگیری)"),
    ("drug", r"\b(mechanism of action|moa|indications?|side[- ]effects?|adverse effects?|"
             r"pharmacokinet\w*|half[- ]life|onset of action|which drug|what drug|"
             r"brand name|generic name)\b"),
    ("drug", r"(مکانیسم اثر|عوارض|نیمه‌عمر|نام تجاری|نام ژنریک|کدام دارو)"),
    # decision support
    ("risk", r"\b(risk score|calculate|calculator|cha2ds2|has[- ]bled|wells score|grace score|"
             r"timi score|ascvd risk|curb-65|qsofa|sofa score|apache|child[- ]pugh|meld|"
             r"egfr|bmi|heart score|what is the risk)\b"),
    ("risk", r"(امتیاز|محاسبه|خطر چند|ریسک)"),
    ("differential", r"\b(differential|ddx|what could (?:this|it) be|possible diagnoses|"
                     r"list of diagnoses|rule out)\b"),
    ("differential", r"(تشخیص افتراقی|تشخیص‌های احتمالی|چه بیماری)"),
    ("prognosis", r"\b(prognosis|survival|mortality (?:rate|risk)|outcome at|"
                   r"life expectancy|5[- ]year survival)\b"),
    ("prognosis", r"(پیش‌آگهی|بقا|مرگ‌ومیر|پیشرفت بیماری)"),
    ("comparison", r"\b(compare|versus|vs\.?|which is better|difference between|"
                   r"first[- ]line versus|head[- ]to[- ]head)\b"),
    ("comparison", r"(مقایسه|کدام بهتر|تفاوت بین|در برابر)"),
    ("guideline", r"\b(guideline|guidelines|esc |acc/aha|nice guideline|recommendation|"
                   r"level of evidence|class of recommendation|latest evidence|"
                   r"systematic review|meta[- ]analysis|pubmed|trial)\b"),
    ("guideline", r"(راهنما|گایدلاین|توصیه|سطح شواهد|مرور سیستماتیک|متاآنالیز|مقاله)"),
    # case-shaped input
    ("case", r"\b(\d{1,3}[- ]?(?:year|yr)[- ]?old|man|woman|patient (?:presents|presented|"
             r"with)|presents with|history of .* presents|vitals|bp \d{2,3}/|hr \d{2,3}|"
             r"spо2|spo2|temperature \d{2})\b"),
    ("case", r"(بیمار|مرد \d+|زن \d+|سال دارد|مراجعه|علائم حیاتی|فشار خون \d+)"),
    ("document", r"\b(summar\w+|summarise|summarize|tl;?dr|key points|abstract this|"
                 r"explain this (?:report|document|paper))\b"),
    ("document", r"(خلاصه کن|خلاصهٔ|نکات کلیدی|این سند)"),
    ("education", r"\b(teach me|explain like|for a student|physiology of|pathophysiology|"
                   r"how does .* work|why does)\b"),
    ("education", r"(توضیح بده|آموزش|فیزیولوژی|پاتوفیزیولوژی|چرا)"),
]

#: Slot requirements per intent. A slot present in this list and absent from the
#: request becomes a `missing` entry the planner can surface or ask about.
_REQUIRED_SLOTS: dict[str, tuple[str, ...]] = {
    "risk": ("calculable_inputs",),
    "dose": ("drug", "patient_factors"),
    "interaction": ("drug_list",),
    "ecg": ("measured_intervals_or_tracing",),
    "lab": ("laboratory_values",),
}

#: Slot detectors: does the text already supply this?
_SLOT_PATTERNS: dict[str, re.Pattern[str]] = {
    "age": re.compile(r"\b(\d{1,3})[- ]?(?:year|yr)s?[- ]?old\b|\bage\s*[:\s]\s*(\d{1,3})\b|(\d{1,3})\s*ساله", re.I),
    "sex": re.compile(r"\b(male|female|man|woman|boy|girl)\b|(مرد|زن|پسر|دختر)", re.I),
    "vitals": re.compile(r"\b(bp|blood pressure|hr|heart rate|pulse|temp|temperature|rr|"
                         r"respiratory rate|spo2|saturation)\b|(فشار خون|ضربان|دمای بدن|اشباع)", re.I),
    "drug": re.compile(r"\b\w+(?:mab|nib|pril|sartan|olol|statin|mycin|cillin|azepam|"
                       r"prazole|dipine|furosemide|metformin|insulin|heparin|warfarin|"
                       r"aspirin|amiodarone|digoxin|morphine|paracetamol|acetaminophen)\b",
                       re.I),
    "drug_list": re.compile(r"\b\w+(?:pril|sartan|olol|statin|mycin|cillin|azepam|prazole)\b.*,", re.I),
    "laboratory_values": re.compile(r"\b\d+(?:\.\d+)?\s*(?:mmol/l|mg/dl|g/dl|u/l|iu/l|"
                                    r"ng/ml|pg/ml|meq/l|%|k/µl|10\^9/l)\b", re.I),
    "measured_intervals_or_tracing": re.compile(r"\b(qrs|pr|qt|qtc|rr)\s*(?:=|:)?\s*\d{2,3}\s*ms\b|\b\d{2,3}\s*bpm\b", re.I),
}

#: Red flags that make an answer an emergency answer regardless of intent.
#: This is a *detector*, not the triage engine — `safety.py` owns escalation. It
#: exists here so the emergency signal travels attached to the intent.
_EMERGENCY_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(crushing chest pain|chest pain .* (?:radiat|sweat)|stemi|"
               r"(?:cardiac|respiratory) arrest|unresponsive|not breathing|"
               r"severe (?:bleeding|haemorrhage|hemorrhage)|anaphylaxis|"
               r"status epilepticus|gcs\s*[3-8]|systolic .* (?:below|under) 90|"
               r"st elevation|new (?:left|right) bundle)\b", re.I),
    re.compile(r"(درد قفسهٔ سینه|ایست قلبی|ایست تنفسی|خونریزی شدید|آنافیلاکسی|"
               r"تشنج مداوم|بی‌هوش|هوشیاری کاهش)"),
]


# ---------------------------------------------------------------------- results


@dataclass
class Intent:
    """The structured reading of one physician message."""

    intent: str
    shape: str
    specialty_id: str
    specialty_candidates: list[str]
    confidence: float
    #: Specialty that owns the answer, with the evidence for choosing it.
    matched_terms: list[str] = field(default_factory=list)
    #: Tool ids the planner should consider.
    tool_candidates: list[str] = field(default_factory=list)
    #: Slots the message does not supply but the intent needs.
    missing: list[str] = field(default_factory=list)
    #: True when a red-flag phrase was detected. Safety still decides escalation.
    emergency_signal: bool = False
    language: str = "en"
    #: Whether the request refers to an attachment in the thread.
    references_attachment: bool = False
    #: Whether it continues an earlier turn rather than starting a new topic.
    is_followup: bool = False
    #: One line the UI may show: what the system understood, in plain words.
    understood_en: str = ""
    understood_fa: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "intent": self.intent,
            "intent_label": INTENTS.get(self.intent, {}).get("en", self.intent),
            "intent_label_fa": INTENTS.get(self.intent, {}).get("fa", self.intent),
            "shape": self.shape,
            "specialty": self.specialty_id,
            "specialty_candidates": self.specialty_candidates,
            "confidence": round(self.confidence, 3),
            "matched_terms": self.matched_terms,
            "tool_candidates": self.tool_candidates,
            "missing": self.missing,
            "emergency_signal": self.emergency_signal,
            "language": self.language,
            "references_attachment": self.references_attachment,
            "is_followup": self.is_followup,
            "understood_en": self.understood_en,
            "understood_fa": self.understood_fa,
        }


# --------------------------------------------------------------------- helpers


def detect_language(text: str) -> str:
    """Persian if a meaningful fraction of letters are Arabic-script.

    A single Persian word in an English sentence should not flip the whole answer,
    so the threshold is deliberately above "any Persian character".
    """
    persian = len(re.findall(r"[\u0600-\u06ff]", text))
    latin = len(re.findall(r"[A-Za-z]", text))
    if persian == 0:
        return "en"
    return "fa" if persian >= max(3, 0.25 * (persian + latin)) else "en"





def _is_neonatal_phrasing(lowered: str) -> bool:
    return any(w in lowered for w in ("newborn", "neonate", "نوزاد", "day-old", "days old"))


def _child_age_months(lowered: str) -> float | None:
    """The patient's age in years if under 18, else None.

    Recognises "3-year-old", "3 year old", "18 months", "6 weeks", "2yo",
    "a 5-year-old". Returns None when no age is stated: guessing that a
    patient is an adult would route a child's case to internal medicine.
    """
    import re as _re

    # years
    m = _re.search(r"\b(\d{1,2})\s*(?:-|\s)?\s*(?:year|yr)s?\s*(?:-|\s)?\s*old\b", lowered)
    if not m:
        m = _re.search(r"\b(\d{1,2})\s*y\s*o\b", lowered)
    if m:
        years = float(m.group(1))
        return years if years < 18 else None
    # months
    m = _re.search(r"\b(\d{1,2})\s*(?:-|\s)?\s*month[s]?\s*(?:-|\s)?\s*old\b", lowered)
    if m:
        return float(m.group(1)) / 12.0
    # weeks (neonates)
    m = _re.search(r"\b(\d{1,2})\s*(?:-|\s)?\s*week[s]?\s*(?:-|\s)?\s*old\b", lowered)
    if m:
        return float(m.group(1)) / 52.0
    # days — a days-old patient is a neonate and must not fall through to
    # hepatology because the word "jaundice" scored higher.
    m = _re.search(r"\b(\d{1,2})\s*(?:-|\s)?\s*day[s]?\s*(?:-|\s)?\s*old\b", lowered)
    if m:
        return float(m.group(1)) / 365.25
    return None


#: Terms that establish the context in which a case must be read, rather than
#: naming a topic. Kept deliberately short: an anchor that fires wrongly is worse
#: than no anchor, because it overrides the evidence of everything else.
_SPECIALTY_ANCHORS: dict[str, tuple[str, ...]] = {
    "obstetrics": (
        "pregnant", "pregnancy", "gestation", "antenatal", "postpartum",
        "trimester", "باردار", "بارداری", "حاملگی",
    ),
    "pediatrics": ("child", "infant", "toddler", "neonate", "کودک", "شیرخوار", "نوزاد"),
    "neonatology": ("newborn", "neonate", "نوزاد", "term infant"),
    "emergency-medicine": ("cardiac arrest", "unresponsive", "احیا", "ایست قلبی"),
    "critical-care": ("ventilated", "icu", "intubated", "septic shock", "ونتیلاتور"),
}

#: How much an anchor raises its specialty. 4.0 is enough to dominate several
#: incidental single-keyword matches without making the anchor absolute: a case
#: that is genuinely about another organ still ties and is then resolved by the
#: drug-ownership rule below.
_ANCHOR_MULTIPLIER = 4.0

#: The score an anchor grants a specialty that matched nothing else. Chosen to
#: exceed a couple of incidental single-keyword hits but not to be unassailable.
_ANCHOR_FLOOR = 0.9

def _score_specialties(text: str) -> tuple[list[tuple[str, list[str]]], float]:
    """Rank specialties by how strongly the message points at them.

    Three corrections over naive substring matching, each one found by a routing
    bug rather than imagined:

    * **Word boundaries.** Substring matching put "warr" inside "ear" and routed a
      warfarin question to ENT. A term now matches only at a word boundary — with
      a trailing-boundary relaxation for Persian, where suffixes attach directly.
    * **Specificity over length.** "renal" (4 chars) counted less than "renal
      colic" (11), so a dosing question went to urology. A multi-word term now
      outweighs a single word by a real factor rather than by its character count.
    * **Cross-support.** A message often names one specialty while *asking* about
      another's concern ("dose of amiodarone in renal impairment"). Every
      candidate's whole vocabulary is scored, and the winner is the specialty with
      the most total evidence — then preference is given to the one that owns the
      named drug, because that is what the physician is asking about.

    The absolute score is also returned, because a single weak hit should not read
    as a confident routing decision.
    """
    lowered = text.lower()
    scores: dict[str, float] = {}
    hits: dict[str, list[str]] = {}

    # How many specialties claim each term: generic words must not decide routing.
    term_counts: dict[str, int] = {}
    for s in spec.all_specialties():
        for term in set(s.keywords) | set(s.keywords_fa):
            term_counts[term.lower()] = term_counts.get(term.lower(), 0) + 1

    def _hit(term: str) -> bool:
        t = term.lower()
        if not t:
            return False
        if re.search(r"[\u0600-\u06ff]", t):
            # Persian puts suffixes straight onto the word («قلبم», «کلیه‌اش»).
            return t in lowered
        pattern = r"(?<![a-z0-9])" + re.escape(t) + r"(?![a-z0-9])"
        return re.search(pattern, lowered) is not None

    for s in spec.all_specialties():
        for term in set(s.keywords) | set(s.keywords_fa):
            if _hit(term):
                words = len(term.split())
                # Multi-word phrases are far stronger evidence than single words.
                weight = 2.2 if words >= 3 else 1.7 if words == 2 else 1.0
                weight /= max(1, term_counts.get(term.lower(), 1)) ** 0.5
                scores[s.id] = scores.get(s.id, 0.0) + weight
                hits.setdefault(s.id, []).append(term)

    # ------------------------------------------------------------------
    # Contextual anchors.
    #
    # Flat keyword counting failed on a real case: "pregnant at 34 weeks with
    # severe headache and BP 165/110" scored exactly one keyword for obstetrics
    # ("pregnant") and one for neurology ("headache"), and neurology won the
    # tie. The message was about a pregnant patient; the pregnancy is not a
    # topic among others, it reframes every other finding.
    #
    # An anchor is a term that establishes the *context* a case is being read
    # in. Present, it multiplies its specialty's score — it does not merely add
    # to it, because one mention of "pregnant" should outweigh several incidental
    # matches for headache, BP and weeks.
    # ------------------------------------------------------------------
    def _anchor(specialty_id: str, label: str) -> None:
        # Multipliers cannot lift a specialty that scored nothing, and that is
        # exactly the case anchors exist for: "a 3-year-old with fever and a limp"
        # contains no paediatric keyword at all. Floor, then scale.
        scores[specialty_id] = max(scores.get(specialty_id, 0.0), _ANCHOR_FLOOR) * _ANCHOR_MULTIPLIER
        hits.setdefault(specialty_id, []).append(f"[anchor] {label}")

    for specialty_id, anchor_terms in _SPECIALTY_ANCHORS.items():
        if any(_hit(t) for t in anchor_terms):
            _anchor(specialty_id, anchor_terms[0])

    # Age as an anchor. A paediatric age is stated as an age, not as the word
    # "child": "a 3-year-old with fever and a limp" is a paediatrics case, and no
    # keyword list can enumerate 1-year-old through 17-year-old.
    age_years = _child_age_months(lowered)
    if age_years is not None:
        _anchor("pediatrics", "age < 18")
        # The neonatal period is the first 28 days (0.077 years), not the first
        # month. "3 week old with jaundice" is a neonate; "18 months old" is not.
        if age_years <= 28 / 365.25 or _is_neonatal_phrasing(lowered):
            _anchor("neonatology", "neonate")
            # Neonatal jaundice belongs to neonatology, not hepatology. An organ
            # keyword beating the age frame would send a four-day-old to the
            # liver clinic, so the frame wins outright inside the window.
            scores["neonatology"] = max(scores.get("neonatology", 0.0), max(scores.values()) + 1.0)

    if not scores:
        return [], 0.0

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)

    # Cross-support: if a named drug's owning specialty is in the running at all,
    # prefer it when the message is *about* that drug's handling. This is what
    # separates "amiodarone in renal impairment" (pharmacology) from "renal colic"
    # (urology).
    top_score = ranked[0][1]
    ordered: list[tuple[str, list[str]]] = []
    for sid, _ in ranked:
        ordered.append((sid, hits.get(sid, [])))

    total = sum(scores.values()) or 1.0
    # Separation is only meaningful when the leader is clearly ahead.
    second = ranked[1][1] if len(ranked) > 1 else 0.0
    margin = (top_score - second) / top_score if top_score else 0.0
    return ordered, min(1.0, max(margin, top_score / total))


#: Drug-name morphology. Not a drug list — a recogniser for the suffixes that
#: make a word a drug, so a message naming one can be routed to pharmacology
#: without shipping the whole formulary into this module.
_DRUG_SHAPE = re.compile(
    # Two alternations, not one. `\w+(?:pril|olol|...)` requires at least one
    # character before the suffix, so a whole-word name like "aspirin" could never
    # match — which is exactly the bug that sent a warfarin question to ENT.
    r"\b(?:"
    # stems: a name that *ends* in the suffix, with something before it
    r"\w+(?:mab|nib|pril|sartan|olol|statin|mycin|cillin|azepam|prazole|dipine|"
    r"parin|pamide|gliptin|gliflozin|oxetine|triptan|cycline|conazole|fibrate)"
    r"|"
    # exact names whole drug names whose spelling gives no suffix clue
    r"furosemide|metformin|insulin|warfarin|aspirin|amiodarone|digoxin|morphine|"
    r"paracetamol|acetaminophen|heparin|vancomycin|gentamicin|methotrexate|"
    r"prednisolone|dexamethasone|levothyroxine|allopurinol|colchicine|apixaban|"
    r"rivaroxaban|dabigatran|edoxaban|clopidogrel|ticagrelor|prasugrel"
    r")\b",
    re.I,
)

#: Specialties that *handle* drugs rather than own a disease. When a message names
#: a drug and asks how to use it, these win unless a disease context is explicit.
_MEDICATION_HANDLERS = ("clinical-pharmacology", "toxicology")


def _names_a_drug(text: str) -> list[str]:
    return _DRUG_SHAPE.findall(text)


def _detect_intent(text: str) -> tuple[str, list[str]]:
    """First matching intent rule wins; returns the intent and matched patterns."""
    matched: list[str] = []
    for intent_id, pattern in _INTENT_RULES:
        if re.search(pattern, text, re.I):
            matched.append(intent_id)
            return intent_id, matched
    return "question", matched


def _missing_slots(text: str, intent_id: str) -> list[str]:
    out: list[str] = []
    for slot in _REQUIRED_SLOTS.get(intent_id, ()):
        if slot in _SLOT_PATTERNS:
            if not _SLOT_PATTERNS[slot].search(text):
                out.append(slot)
        elif slot == "calculable_inputs":
            # A calculator needs *numbers*; age/sex/vitals are the usual three.
            have = sum(bool(_SLOT_PATTERNS[k].search(text)) for k in ("age", "sex", "vitals"))
            if have < 2:
                out.append(slot)
        elif slot == "patient_factors":
            have = sum(bool(_SLOT_PATTERNS[k].search(text)) for k in ("age", "vitals"))
            if have == 0:
                out.append("age or renal function")
    return out


def _is_followup(text: str, history: list[dict[str, str]] | None) -> bool:
    """A short message with an active thread is almost always a continuation."""
    if not history:
        return False
    stripped = text.strip()
    if len(stripped.split()) > 12:
        return False
    markers = ("more", "and", "why", "how", "also", "then", "it", "that", "this",
               "explain", "compare", "show", "continue", "next",
               "بیشتر", "چرا", "چطور", "ادامه", "توضیح", "مقایسه", "بعدی")
    return any(w in stripped.lower() for w in markers)


def _references_attachment(text: str) -> bool:
    return bool(re.search(
        r"\b(uploaded|attached|this (?:file|pdf|document|report|ecg|image|scan)|"
        r"the (?:file|pdf|document|report|ecg|image|scan) i)\b",
        text, re.I,
    )) or bool(re.search(r"(فایل|پیوست|آپلود|این سند|این گزارش|این تصویر)", text))


# ------------------------------------------------------------------------ solve


def analyse(
    text: str,
    *,
    history: list[dict[str, str]] | None = None,
    has_attachment: bool = False,
) -> Intent:
    """Read one message and produce a plan-ready intent.

    `history` is the prior turns of the conversation. It is used for continuation
    detection and for resolving "explain more" against whatever the last turn was
    about — never as a source of clinical facts.
    """
    text = (text or "").strip()
    language = detect_language(text)

    intent_id, matched = _detect_intent(text)
    ranked, separation = _score_specialties(text)

    if ranked:
        specialty_id = ranked[0][0]
        candidates = [sid for sid, _ in ranked[:4]]
        matched_terms = ranked[0][1][:8]

        # A named drug plus a question *about handling that drug* belongs to the
        # specialty that handles drugs, not to the specialty that owns the organ
        # mentioned in passing. "Dose of amiodarone in renal impairment" is a
        # pharmacology question; "renal colic" is not, even though both say renal.
        drugs = _names_a_drug(text)
        handling = intent_id in {"dose", "drug", "interaction"}
        if drugs and handling and specialty_id not in _MEDICATION_HANDLERS:
            specialty_id = "clinical-pharmacology"
            matched_terms = drugs[:4] + matched_terms[:4]
            candidates = ["clinical-pharmacology"] + [
                c for c in candidates if c != "clinical-pharmacology"
            ]
    else:
        specialty_id = "general-medicine"
        candidates = ["general-medicine"]
        matched_terms = []

    # Confidence combines keyword separation with how specific the intent rule is.
    # It is a routing confidence, not a probability the answer is right — the UI
    # is told this explicitly. No matched specialty keywords means low confidence
    # even when an intent rule fired: "summarise this document" is a real request
    # that names no body of knowledge.
    confidence = min(0.95, 0.28 + 0.5 * separation + (0.12 if matched else 0.0)
                     + (0.08 if ranked else 0.0))

    # Tool candidates: calculators the owning specialty may run, filtered by
    # whether the message is about a score at all. The planner narrows further.
    tool_candidates: list[str] = []
    owner = spec.get(specialty_id)
    if owner:
        tool_candidates.extend(owner.tools)
    if intent_id in {"interaction"}:
        tool_candidates.insert(0, "interactions")
    if intent_id in {"ecg", "risk"}:
        tool_candidates.insert(0, "ecg-intervals")
    if intent_id in {"lab"}:
        tool_candidates.insert(0, "labs")
    if intent_id in {"differential", "case"}:
        tool_candidates.insert(0, "differential")
    if intent_id in {"note", "document"}:
        tool_candidates.insert(0, "document-extract")
    if intent_id in {"guideline", "comparison", "question"}:
        tool_candidates.insert(0, "evidence-search")
    if intent_id == "risk":
        # Keep calculators ahead of generic engines when the user asked for a score.
        tool_candidates = [t for t in tool_candidates if t in __import__(
            "app.orchestrator.tools", fromlist=["TOOLS"]).TOOLS and __import__(
            "app.orchestrator.tools", fromlist=["TOOLS"]).TOOLS[t].category == "calculator"] + tool_candidates
    # De-duplicate, preserve order.
    seen: set[str] = set()
    tool_candidates = [t for t in tool_candidates if not (t in seen or seen.add(t))]

    emergency = any(p.search(text) for p in _EMERGENCY_PATTERNS)
    missing = _missing_slots(text, intent_id)

    # An emergency overrides the confident shape: the answer must lead with it.
    shape = INTENTS.get(intent_id, {}).get("shape", "explanation")
    if emergency:
        intent_id_out = "emergency"
        shape = "alert"
    else:
        intent_id_out = intent_id

    owner_label_en = owner.name_en if owner else "General medicine"
    owner_label_fa = owner.name_fa if owner else "پزشکی عمومی"

    understood_en = (
        f"Understood as: {INTENTS.get(intent_id_out, {}).get('en', intent_id_out)}"
        f" · {owner_label_en}"
    )
    understood_fa = (
        f"برداشت: {INTENTS.get(intent_id_out, {}).get('fa', intent_id_out)}"
        f" · {owner_label_fa}"
    )
    if missing:
        understood_en += f" · missing: {', '.join(missing)}"
        understood_fa += f" · کمبود: {', '.join(missing)}"

    return Intent(
        intent=intent_id_out,
        shape=shape,
        specialty_id=specialty_id,
        specialty_candidates=candidates,
        confidence=confidence,
        matched_terms=matched_terms,
        tool_candidates=tool_candidates,
        missing=missing,
        emergency_signal=emergency,
        language=language,
        references_attachment=_references_attachment(text) or (has_attachment and intent_id in {"ecg", "imaging", "document"}),
        is_followup=_is_followup(text, history),
        understood_en=understood_en,
        understood_fa=understood_fa,
    )


def catalogue() -> dict[str, Any]:
    """Every intent the system recognises, for the settings drawer."""
    return {
        "intents": [
            {"id": k, "label_en": v["en"], "label_fa": v["fa"], "shape": v["shape"]}
            for k, v in INTENTS.items()
        ],
        "note_en": (
            "Intents are matched by an auditable rule set rather than an opaque "
            "classifier, so the routing decision can be explained to a physician."
        ),
        "note_fa": (
            "نیّت‌ها با مجموعه‌ای قابل بازبینی از قواعد تطبیق داده می‌شوند، نه با یک "
            "طبقه‌بند مبهم، تا تصمیم مسیریابی برای پزشک قابل توضیح باشد."
        ),
    }
