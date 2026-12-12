"""Retrieval-augmented generation over the curated knowledge base.

This is a real retriever, not a placeholder:

* Every document is a *passage* taken from the versioned seed JSON
  (`data/seed/*.json`) — diseases, drugs, interactions, procedures, monographs,
  calculators. Those files are reviewed in pull requests, so every citation
  points at a reviewable artefact.
* Ranking is **BM25** (the standard lexical relevance function) over a
  language-aware token stream, with bilingual expansion: a Persian query also
  matches English passages through a curated medical term lexicon, because the
  seed content is mixed-language.
* Scores are normalised and reported. A passage that does not clear
  `rag_min_score` is not returned — the caller must then say "not found"
  instead of inventing an answer.

Scope note, stated plainly: this retrieves from the project's own curated
corpus. It does not and cannot reproduce copyrighted textbooks. See
`docs/AI_ARCHITECTURE.md`.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Iterable

from app.core.config import settings
from app.core.knowledge import KnowledgeBase

# --------------------------------------------------------------------------- text

# Latin words *and* Perso-Arabic words. The Persian range must be matched or
# every Persian query token is silently dropped (that bug made `fa` retrieval
# rank English-only documents first).
_WORD = re.compile(
    r"[a-z0-9]+(?:[-'][a-z0-9]+)*|[\u0621-\u064A\u0670-\u06D3]+", re.IGNORECASE
)
_FA_CHARS = re.compile(r"[\u0600-\u06FF]")

_STOP = {
    "the", "a", "an", "and", "or", "of", "in", "on", "for", "with", "to", "is",
    "are", "was", "were", "be", "been", "that", "this", "it", "as", "at", "by",
    "from", "has", "have", "had", "not", "but", "can", "may", "should", "we",
    "you", "i", "do", "does", "did", "if", "then", "than", "so", "which", "who",
    "what", "when", "how", "why", "there", "their", "his", "her", "its", "our",
}


def _normalise_fa(text: str) -> str:
    """Unify Arabic/Persian letter variants so matching is not defeated by
    keyboard differences (ي/ی, ك/ک, ة/ه) or Arabic-Indic digits."""
    table = str.maketrans(
        {
            "ي": "ی", "ك": "ک", "ة": "ه", "ۀ": "ه", "أ": "ا", "إ": "ا",
            "آ": "ا", "ؤ": "و", "ئ": "ی", "۰": "0", "۱": "1", "۲": "2",
            "۳": "3", "۴": "4", "۵": "5", "۶": "6", "۷": "7", "۸": "8",
            "۹": "9", "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
            "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
        }
    )
    return text.translate(table)


def tokenize(text: str) -> list[str]:
    if not text:
        return []
    text = _normalise_fa(str(text)).lower()
    tokens = [t for t in _WORD.findall(text) if len(t) > 1 and t not in _STOP]
    # Persian words are matched as whole tokens (no stemming available offline).
    return tokens


#: Bilingual medical lexicon. A Latin query that mentions any Persian term — or
#: vice versa — is expanded so cross-language retrieval works without a
#: translation model. Kept deliberately small and clinical.
_LEXICON: dict[str, list[str]] = {
    "heart": ["قلب", "قلبی"],
    "cardiac": ["قلب", "قلبی"],
    "failure": ["نارسایی", "نارسائی"],
    "atrial": ["دهلیزی", "دهلیز"],
    "fibrillation": ["فیبریلاسیون"],
    "ventricular": ["بطنی", "بطن"],
    "tachycardia": ["تاکی‌کاردی", "ضربان"],
    "bradycardia": ["برادی‌کاردی"],
    "hypertension": ["فشار", "پرفشاری", "هیپرتانسیون"],
    "blood": ["خون"],
    "pressure": ["فشار"],
    "chest": ["قفسه", "سینه"],
    "pain": ["درد"],
    "dyspnoea": ["تنگی", "نفس"],
    "dyspnea": ["تنگی", "نفس"],
    "breath": ["نفس", "تنفس"],
    "oedema": ["ادم", "خیز"],
    "edema": ["ادم", "خیز"],
    "stroke": ["سکته", "مغزی"],
    "myocardial": ["میوکارد", "قلبی"],
    "infarction": ["انفارکتوس", "سکته"],
    "coronary": ["کرونر", "عروق"],
    "artery": ["شریان", "سرخرگ"],
    "valve": ["دریچه"],
    "aortic": ["آئورت", "آاورت"],
    "mitral": ["میترال"],
    "stenosis": ["تنگي", "تنگی"],
    "regurgitation": ["نارسایی", "برگشت"],
    "stenosis_fa": ["تنگي"],
    "warfarin": ["وارفارین"],
    "aspirin": ["آسپرین"],
    "digoxin": ["دیگوکسین"],
    "amiodarone": ["آمیودارون"],
    "statin": ["استاتین"],
    "diuretic": ["ادرارآور", "دیورتیک"],
    "beta": ["بتا"],
    "blocker": ["بلوکر", "مسدودکننده"],
    "anticoagulant": ["ضدانعقاد", "ضد انعقاد"],
    "antiplatelet": ["ضدپلاکت", "ضد پلاکت"],
    "pregnancy": ["بارداری", "حاملگی"],
    "renal": ["کلیوی", "کلیه"],
    "kidney": ["کلیه", "کلیوی"],
    "dose": ["دوز", "مقدار"],
    "dosing": ["دوز"],
    "interaction": ["تداخل"],
    "bleeding": ["خونریزی"],
    "emergency": ["اورژانس", "فوری"],
    "surgery": ["جراحی"],
    "procedure": ["پروسیجر", "اقدام"],
    "ecg": ["نوار", "الکتروکاردیوگرام"],
    "echo": ["اکو", "اکوکاردیوگرافی"],
    "echo2": ["اکوکاردیوگرافی"],
    "troponin": ["تروپونین"],
    "potassium": ["پتاسیم"],
    "sodium": ["سدیم"],
    "creatinine": ["کراتینین"],
    "shock": ["شوک"],
    "dissection": ["دایسکشن", "پارگی"],
    "aneurysm": ["آنوریسم"],
    "embolism": ["آمبولی"],
    "heart_failure": ["نارسایی قلبی"],
    "guideline": ["گایدلاین", "راهنما"],
    "treatment": ["درمان"],
    "diagnosis": ["تشخیص"],
    "symptom": ["علامت", "نشانه"],
    "complication": ["عوارض"],
    "prognosis": ["پیش‌آگهی"],
    "child": ["کودک"],
    "congenital": ["مادرزادی"],
}

#: Keys whose Persian equivalents are too generic to expand on a substring hit
#: (e.g. "قلبی" appears inside many unrelated Persian words). Expansion for
#: these still happens on an exact token match, just not on a substring.
_NO_SUBSTRING = {"heart", "cardiac", "pain", "blood", "pressure", "artery", "beta"}

_FA_TO_EN: dict[str, str] = {}
for _en, _fas in _LEXICON.items():
    for _fa in _fas:
        _FA_TO_EN.setdefault(_fa, _en)


def expand_query(query: str) -> list[str]:
    """Original tokens plus bilingual synonyms, so either language retrieves."""
    return [t for t, _ in weighted_query(query)]


#: Expansion terms are down-weighted: a document that matches what the user
#: literally typed must outrank one that only matches a synonym.
#: Relative score below which a hit is dropped once stronger hits exist.
_TAIL_CUTOFF = 0.52

_ORIGINAL_WEIGHT = 2.0
_EXPANSION_WEIGHT = 1.0


def weighted_query(query: str) -> list[tuple[str, float]]:
    """Query tokens with BM25 term weights (originals > expansions)."""
    base = tokenize(query)
    seen = set(base)
    extra: list[str] = []
    lowered = _normalise_fa(query).lower()
    lowered_tokens = set(tokenize(query))
    for key, fas in _LEXICON.items():
        en = key.rstrip("_0123456789")
        if en in _NO_SUBSTRING:
            hit_fa = any(fa in lowered_tokens for fa in fas)
        else:
            hit_fa = any(fa in lowered for fa in fas)
        hit_en = re.search(rf"\b{re.escape(en)}", lowered) is not None
        if hit_fa or hit_en:
            extra.append(en)
            extra.extend(fas)
    out: list[tuple[str, float]] = [(t, _ORIGINAL_WEIGHT) for t in base]
    for t in tokenize(" ".join(extra)):
        if t not in seen:
            seen.add(t)
            out.append((t, _EXPANSION_WEIGHT))
    return out


# --------------------------------------------------------------------------- docs


@dataclass
class Passage:
    doc_id: str
    kind: str  # disease | drug | interaction | procedure | monograph | calculator
    title_en: str
    title_fa: str
    route: str  # web/API path for the citation link
    text_en: str
    text_fa: str
    meta: dict[str, Any] = field(default_factory=dict)
    #: Canonical machine name (the URL slug). Used for exact-match ranking so
    #: "metoprolol" resolves to the drug page even though its seed title is
    #: "Metoprolol succinate (ER)".
    alias: str = ""

    def tokens(self, lang: str = "both") -> list[str]:
        if lang == "en":
            return tokenize(self.text_en)
        if lang == "fa":
            return tokenize(self.text_fa)
        return tokenize(self.text_en + " " + self.text_fa)

    def snippet(self, lang: str, limit: int = 420) -> str:
        body = self.text_fa if lang == "fa" and self.text_fa else self.text_en
        body = re.sub(r"\s+", " ", body).strip()
        return body[:limit] + ("…" if len(body) > limit else "")


def _join(*parts: Any) -> str:
    out: list[str] = []
    for p in parts:
        if isinstance(p, str):
            out.append(p)
        elif isinstance(p, (list, tuple)):
            for item in p:
                if isinstance(item, str):
                    out.append(item)
                elif isinstance(item, dict):
                    out.extend(str(v) for v in item.values() if isinstance(v, str))
    return " ".join(out)


def build_corpus(kb: KnowledgeBase) -> list[Passage]:
    """Flatten the curated knowledge base into retrievable passages."""
    docs: list[Passage] = []

    for d in kb.diseases:
        docs.append(
            Passage(
                doc_id=f"disease:{d['slug']}",
                kind="disease",
                title_en=d.get("name_en", d["slug"]),
                title_fa=d.get("name_fa", d["slug"]),
                route=f"/diseases/{d['slug']}",
                text_en=_join(
                    d.get("name_en"), d.get("summary_en"), d.get("pathophysiology_en"),
                    d.get("symptoms"), d.get("red_flags"), d.get("diagnostics"),
                    d.get("treatment"), d.get("pearls"),
                ),
                text_fa=_join(
                    d.get("name_fa"), d.get("summary_fa"), d.get("symptoms"),
                    d.get("red_flags"),
                ),
                meta={"category": d.get("category"), "icd10": d.get("icd10")},
                alias=d["slug"],
            )
        )

    for g in kb.drugs:
        # The seed uses `generic_name` / `brand_names`; earlier code guessed
        # `name_en`, which silently produced drug passages with no drug name in
        # them — they could never be retrieved.
        name = g.get("generic_name") or g.get("name_en") or g["slug"]
        # The Persian name now lives in the seed data. Before this, every drug
        # document's Persian title was empty unless it was an herbal entry, so a
        # Persian query could only reach a drug through the hand-written lexicon
        # — which covered four of eighty-one drugs.
        name_fa = g.get("name_fa") or g.get("herbal_name") or ""
        herbal = g.get("herbal_name") or ""
        docs.append(
            Passage(
                doc_id=f"drug:{g['slug']}",
                kind="drug",
                title_en=name,
                title_fa=name_fa or name,
                route=f"/drugs/{g['slug']}",
                text_en=_join(
                    name, g.get("brand_names"), g.get("drug_class"),
                    g.get("mechanism_en"), g.get("indications"),
                    g.get("contraindications"), g.get("adult_dosage_en"),
                    g.get("adverse_effects"), g.get("monitoring"), g.get("toxicity"),
                    g.get("overdose"), g.get("renal_adjustment"),
                ),
                text_fa=_join(
                    name_fa, herbal, g.get("mechanism_fa"), g.get("adult_dosage_fa"),
                ),
                meta={
                    "drug_class": g.get("drug_class"),
                    "pregnancy_risk": g.get("pregnancy_risk"),
                    "herbal": bool(herbal),
                },
                alias=g["slug"],
            )
        )

    for i in kb.interactions:
        a, b = i.get("drug_a", ""), i.get("drug_b", "")
        docs.append(
            Passage(
                doc_id=f"interaction:{a}+{b}",
                kind="interaction",
                title_en=f"{a} + {b}",
                title_fa=f"{a} + {b}",
                route=f"/interactions?drug={a}",
                text_en=_join(
                    a, b, i.get("severity"), i.get("mechanism"),
                    i.get("effect"), i.get("management"),
                ),
                text_fa=_join(i.get("effect_fa"), i.get("management_fa")),
                meta={"severity": i.get("severity")},
                alias=f"{a}-{b}",
            )
        )

    for p in kb.procedures:
        pearls = p.get("pearls") or []
        pearls_en = " ".join(x.get("en", "") for x in pearls if isinstance(x, dict))
        pearls_fa = " ".join(x.get("fa", "") for x in pearls if isinstance(x, dict))
        docs.append(
            Passage(
                doc_id=f"procedure:{p['slug']}",
                kind="procedure",
                title_en=p.get("name_en", p["slug"]),
                title_fa=p.get("name_fa", p["slug"]),
                route=f"/procedures/{p['slug']}",
                text_en=_join(
                    p.get("name_en"), p.get("summary"), p.get("indications"),
                    p.get("risks"), p.get("pearls"),
                ),
                text_fa=_join(p.get("name_fa"), pearls_fa),
                meta={"category": p.get("category"), "cpt": p.get("cpt")},
                alias=p["slug"],
            )
        )

    for m in kb.monographs:
        body = " ".join(
            _join(s.get("heading"), s.get("body"), s.get("bullets"))
            for s in m.get("sections", [])
            if isinstance(s, dict)
        )
        body_fa = " ".join(
            _join(s.get("heading"), s.get("body"), s.get("bullets_fa"))
            for s in m.get("sections", [])
            if isinstance(s, dict)
        )
        docs.append(
            Passage(
                doc_id=f"monograph:{m['slug']}",
                kind="monograph",
                title_en=m.get("title", m["slug"]),
                title_fa=m.get("title", m["slug"]),
                route=f"/monographs/{m['slug']}",
                text_en=_join(m.get("title"), m.get("summary"), body, m.get("key_points")),
                text_fa=_join(m.get("summary"), body_fa, m.get("key_points")),
                meta={"topic": m.get("topic"), "read_minutes": m.get("read_minutes")},
                alias=m["slug"],
            )
        )

    for c in kb.calculators:
        docs.append(
            Passage(
                doc_id=f"calculator:{c.get('key')}",
                kind="calculator",
                title_en=c.get("name_en", str(c.get("key"))),
                title_fa=c.get("name_fa", str(c.get("key"))),
                route="/calculators",
                text_en=_join(c.get("name_en"), c.get("description_en"), c.get("variables")),
                text_fa=_join(c.get("name_fa"), c.get("description_fa")),
                meta={"key": c.get("key")},
                alias=str(c.get("key") or ""),
            )
        )

    return docs


# -------------------------------------------------------------------------- BM25


class Retriever:
    """BM25 over the curated corpus. Rebuilt whenever the KB reloads."""

    def __init__(self, kb: KnowledgeBase, k1: float = 1.5, b: float = 0.75) -> None:
        self.kb = kb
        self.k1, self.b = k1, b
        self.docs = build_corpus(kb)
        self._tf: list[Counter[str]] = []
        self._len: list[int] = []
        df: Counter[str] = Counter()
        for d in self.docs:
            toks = d.tokens("both")
            tf = Counter(toks)
            self._tf.append(tf)
            self._len.append(len(toks))
            df.update(tf.keys())
        self._df = df
        self._n = max(len(self.docs), 1)
        self._avgdl = (sum(self._len) / self._n) or 1.0
        self._idf = {
            t: math.log(1 + (self._n - c + 0.5) / (c + 0.5)) for t, c in df.items()
        }

    def _score(self, q_tokens: list[tuple[str, float]], idx: int) -> float:
        tf, dl = self._tf[idx], self._len[idx]
        score = 0.0
        for t, weight in q_tokens:
            f = tf.get(t, 0)
            if not f:
                continue
            idf = self._idf.get(t, 0.0)
            score += weight * idf * (f * (self.k1 + 1)) / (
                f + self.k1 * (1 - self.b + self.b * dl / self._avgdl)
            )
        return score

    def search(
        self, query: str, *, lang: str = "en", top_k: int | None = None,
        kinds: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        q = weighted_query(query)
        if not q:
            return []
        k = top_k or settings.rag_top_k
        # --- Ranking features beyond plain BM25 -------------------------------
        # 1. Title match. A term appearing in a document title is more
        #    informative than the same term buried in a long body.
        title_tf = [Counter(tokenize(d.title_en + " " + d.title_fa)) for d in self.docs]
        title_bonus = [sum(w * 1.8 for t, w in q if tt.get(t)) for tt in title_tf]

        # 2. Exact title match. "amiodarone" means the amiodarone page, not one
        #    of the nine interaction pairs whose titles also contain the word.
        #    Every search engine does this; it is the honest way to express it.
        q_norm = _normalise_fa(query).strip().lower()
        query_tokens = set(tokenize(query))
        #    Entity authority: if the question *names* an entity, that entity's
        #    own page outranks the many shorter documents that merely mention
        #    it ("mechanism of amiodarone" -> the drug page, not 8 interaction
        #    pairs). Only entity pages qualify; interaction titles never do.
        entity_kinds = {"drug", "disease", "procedure", "monograph"}
        exact_bonus = []
        for d in self.docs:
            title_norm = _normalise_fa(d.title_en).strip().lower()
            alias_norm = _normalise_fa(d.alias).strip().lower()
            # The Persian title belongs in the exact-match set for the same reason
            # the English one does. Without it, "آمیودارون" could never score the
            # exact bonus, so the amiodarone page competed on BM25 alone against
            # nine interaction pairs and lost.
            title_fa_norm = _normalise_fa(d.title_fa).strip().lower()
            if q_norm in {title_norm, alias_norm, title_fa_norm}:
                exact_bonus.append(12.0)
            elif d.kind in entity_kinds and alias_norm in query_tokens:
                exact_bonus.append(9.0)
            else:
                exact_bonus.append(0.0)

        scored = [
            (self._score(q, i) + title_bonus[i] + exact_bonus[i], i)
            for i in range(len(self.docs))
        ]
        scored.sort(reverse=True)
        best = scored[0][0] if scored else 0.0
        if best <= 0:
            return []

        original_terms = set(tokenize(query))
        out: list[dict[str, Any]] = []
        anchor_counts: Counter[str] = Counter()
        for raw, i in scored[: max(k * 4, 12)]:
            if raw <= 0:
                continue
            doc = self.docs[i]
            if kinds and doc.kind not in kinds:
                continue
            # Diversity: a drug mentioned in 40 interaction pairs must not fill
            # every slot. Two hits per anchor entity is enough for the panel.
            anchor = (doc.alias or doc.title_en).split("-")[0].lower()
            if anchor_counts[anchor] >= 2:
                continue
            # Grounding guard: an expansion-only match is not evidence that the
            # corpus covers the question. Without this, an out-of-domain query
            # ("hyperkalemia") returns confident-looking cardiac pages.
            doc_terms = set(tokenize(doc.title_en + " " + doc.text_en + " " + doc.text_fa))
            if original_terms and not (original_terms & doc_terms):
                continue
            norm = raw / best
            if norm < settings.rag_min_score:
                continue
            # Relevance cliff: once we already have strong hits, a passage that
            # scores far below the leader is diluting the answer rather than
            # supporting it. Keeping it would cite a drug page that merely shares
            # a token with the question.
            if out and norm < _TAIL_CUTOFF:
                continue
            # Two foreign-script monographs can share an angle-bracket title and
            # an empty title hit both look identical; keep the stronger only.
            if any(
                o["title_en"] == doc.title_en and o["kind"] == doc.kind
                for o in out
            ):
                continue
            anchor_counts[anchor] += 1
            out.append(
                {
                    "doc_id": doc.doc_id,
                    "kind": doc.kind,
                    "title": doc.title_fa if lang == "fa" and doc.title_fa else doc.title_en,
                    "title_en": doc.title_en,
                    "title_fa": doc.title_fa,
                    "route": doc.route,
                    "snippet": doc.snippet(lang),
                    "score": round(raw, 3),
                    "relevance": round(norm, 3),
                    "meta": doc.meta,
                }
            )
            if len(out) >= k:
                break
        return out

    # ---------------------------------------------------------------- context
    def context_block(self, hits: list[dict[str, Any]], lang: str = "en") -> str:
        """Render retrieved passages as a prompt block with numbered sources."""
        lines: list[str] = []
        for n, h in enumerate(hits, 1):
            lines.append(f"[S{n}] {h['title']} ({h['kind']}; {h['doc_id']})")
            lines.append(h["snippet"])
            lines.append("")
        return "\n".join(lines).strip()


_retriever: Retriever | None = None
_retriever_stamp: int | None = None


def get_retriever(kb: KnowledgeBase) -> Retriever:
    """Cached retriever, rebuilt automatically when the KB is reloaded."""
    global _retriever, _retriever_stamp
    stamp = getattr(kb, "generation", None)
    if _retriever is None or (stamp is not None and stamp != _retriever_stamp):
        _retriever = Retriever(kb)
        _retriever_stamp = stamp
    return _retriever
