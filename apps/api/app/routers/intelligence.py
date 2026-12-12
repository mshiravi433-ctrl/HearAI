"""Medical intelligence endpoints: brain, retrieval, labs, ECG image upload.

All endpoints are bilingual (`lang`), return evidence + limitations, and carry
the global disclaimer. Uploads are read into memory, hashed for the audit log,
and never written to disk.
"""

from __future__ import annotations

import hashlib
from typing import Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.ai import brain, provider
from app.ai.rag import get_retriever
from app.core.config import settings
from app.core.i18n import DISCLAIMER
from app.core.knowledge import get_kb
from app.engines import labs as lab_engine
from app.engines.ecg_image import analyse_image

router = APIRouter(tags=["intelligence"])


def _audit(request: Request, action: str, payload: dict[str, Any]) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, payload)


# ------------------------------------------------------------------- schemas


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    lang: str = Field(default="en", pattern="^(en|fa)$")
    top_k: int | None = Field(default=None, ge=1, le=20)


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=400)
    lang: str = Field(default="en", pattern="^(en|fa)$")
    top_k: int = Field(default=8, ge=1, le=30)
    kinds: list[str] | None = None


class LabRequest(BaseModel):
    results: dict[str, float] = Field(min_length=1)
    units: dict[str, str] | None = None
    age: int | None = Field(default=None, ge=0, le=120)
    sex: str | None = Field(default=None, pattern="^(male|female)$")
    drugs: list[str] | None = None
    lang: str = Field(default="en", pattern="^(en|fa)$")


# --------------------------------------------------------------------- brain


@router.post("/ai/ask")
def ask(payload: AskRequest, request: Request) -> dict[str, Any]:
    """Answer a clinical question with citations from the curated corpus."""
    result = brain.answer(payload.question, lang=payload.lang, top_k=payload.top_k)
    _audit(
        request,
        "ai.ask",
        {
            "lang": payload.lang,
            "engine": result["engine"],
            "sources": result["sources_used"],
            "question_chars": len(payload.question),
        },
    )
    return result


@router.post("/ai/answer")
def structured_answer(payload: AskRequest) -> dict[str, Any]:
    """The eight-part answer format, built on top of the existing brain answer.

    Same retrieval, same citations, same safety assessment — reshaped so that
    uncertainty and safety are named sections rather than trailing sentences.
    """
    from app.core.answer_format import build_sections

    base = brain.answer(payload.question, lang=payload.lang)
    return {**base, "structured": build_sections(base, payload.question, payload.lang)}


@router.get("/ai/format")
def answer_format() -> dict[str, Any]:
    """The eight parts and what each is for, published before it is used."""
    from app.core.answer_format import PARTS

    return {
        "parts": PARTS,
        "note_en": "A part that cannot be filled is returned with status not_available and a "
        "reason, never omitted and never filled with a generic sentence.",
        "note_fa": "بخشی که پر نمی‌شود با وضعیت not_available و دلیل بازگردانده می‌شود؛ نه حذف "
        "می‌شود و نه با جمله‌ای کلی پر می‌شود.",
    }


@router.get("/ai/status")
def ai_status() -> dict[str, Any]:
    """Which AI provider is active. Never returns credentials."""
    kb = get_kb()
    status = provider.provider_status()
    retriever = get_retriever(kb)
    return {
        **status,
        "corpus": {
            "passages": len(retriever.docs),
            "kinds": sorted({d.kind for d in retriever.docs}),
        },
        "capabilities": {
            "clinical_question_answering": True,
            "source_citations": True,
            "emergency_triage": True,
            "lab_interpretation": True,
            "ecg_image_quality": True,
            "ecg_image_diagnosis": False,
            "echo_image_analysis": False,
            "llm_synthesis": status["enabled"],
        },
        "disclaimer": DISCLAIMER,
    }


@router.post("/ai/search")
def search(payload: SearchRequest) -> dict[str, Any]:
    """Retrieval-only search. Useful for debugging relevance and for the UI."""
    retriever = get_retriever(get_kb())
    hits = retriever.search(
        payload.query, lang=payload.lang, top_k=payload.top_k, kinds=payload.kinds
    )
    return {
        "query": payload.query,
        "lang": payload.lang,
        "count": len(hits),
        "hits": hits,
        "abstained": len(hits) == 0,
        "note": (
            "No passage matched. The corpus does not cover this query."
            if not hits
            else ""
        ),
    }


# ---------------------------------------------------------------------- labs


@router.get("/labs/catalogue")
def lab_catalogue() -> dict[str, Any]:
    return {**lab_engine.catalogue(), "disclaimer": DISCLAIMER}


@router.post("/labs/interpret")
def labs_interpret(payload: LabRequest, request: Request) -> dict[str, Any]:
    result = lab_engine.interpret(
        payload.results,
        units=payload.units,
        age=payload.age,
        sex=payload.sex,
        drugs=payload.drugs,
        lang=payload.lang,
    )
    _audit(
        request,
        "labs.interpret",
        {
            "analytes": len(payload.results),
            "critical": len(result["critical"]),
            "lang": payload.lang,
        },
    )
    return {**result, "disclaimer": DISCLAIMER}


@router.post("/labs/extract")
async def labs_extract(
    request: Request,
    file: UploadFile = File(...),
    lang: str = Form("en"),
) -> dict[str, Any]:
    """Extract analyte values from an uploaded lab report (PDF or image).

    Honest capability statement: PDFs with an embedded text layer are parsed
    deterministically. Scanned PDFs and photographs need OCR, which is not
    deployed here, so they are reported as `needs_ocr` rather than guessed at.
    """
    data = await file.read()
    if len(data) > settings.upload_max_bytes:
        raise HTTPException(413, "file_too_large")

    digest = hashlib.sha256(data).hexdigest()
    name = (file.filename or "").lower()
    extracted: dict[str, float] = {}
    method = "none"
    text = ""
    needs_ocr = False
    notes: list[str] = []

    if name.endswith(".pdf"):
        try:
            import io

            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            text = "\n".join(page.extract_text() or "" for page in reader.pages[:8])
        except Exception:
            return {
                "filename": file.filename,
                "sha256": digest,
                "extracted": {},
                "method": "unreadable_pdf",
                "needs_ocr": True,
                "reason_en": "The PDF could not be parsed.",
                "reason_fa": "فایل PDF قابل تجزیه نبود.",
                "disclaimer": DISCLAIMER,
            }
        if len(text.strip()) < 30:
            needs_ocr = True
            notes.append("PDF has no text layer (scanned). OCR is not deployed.")
        else:
            extracted = _parse_lab_text(text)
            method = "pdf_text_layer"

    elif name.endswith((".png", ".jpg", ".jpeg", ".webp", ".heic", ".tif", ".tiff")):
        needs_ocr = True
        notes.append(
            "Image uploads require an OCR engine, which is not deployed. "
            "Enter the values manually — the interpreter does the rest."
        )
        method = "image_needs_ocr"
    else:
        return {
            "filename": file.filename,
            "sha256": digest,
            "extracted": {},
            "method": "unsupported_type",
            "needs_ocr": False,
            "reason_en": "Upload a PDF with a text layer, or a PNG/JPEG image.",
            "reason_fa": "یک PDF با لایه متنی یا تصویر PNG/JPEG بارگذاری کنید.",
            "disclaimer": DISCLAIMER,
        }

    _audit(
        request,
        "labs.extract",
        {"sha256": digest[:16], "bytes": len(data), "method": method,
         "analytes": len(extracted)},
    )

    return {
        "filename": file.filename,
        "sha256": digest,
        "bytes": len(data),
        "method": method,
        "needs_ocr": needs_ocr,
        "extracted": extracted,
        "count": len(extracted),
        "text_preview": text[:800] if text else "",
        "notes": notes,
        "note_en": (
            f"Extracted {len(extracted)} recognised analyte value(s) from the PDF text "
            "layer. Verify every number against the original report before use."
            if extracted
            else "No recognised analyte values were found in the text layer."
        ),
        "note_fa": (
            f"{len(extracted)} مقدار آنالیت شناسایی و استخراج شد. پیش از استفاده هر عدد را "
            "با گزارش اصلی تطبیق دهید."
            if extracted
            else "هیچ مقدار آنالیتی در لایه متنی یافت نشد."
        ),
        "privacy": "Processed in memory. Not stored. Only a SHA-256 digest is logged.",
        "disclaimer": DISCLAIMER,
    }


#: Lab-report label patterns. Deliberately conservative: a wrong number is
#: worse than a missing one, so every pattern requires a recognisable label.
_LAB_PATTERNS: list[tuple[str, str]] = [
    ("troponin_t", r"troponin[\s\-]*t\b"),
    ("troponin_i", r"troponin[\s\-]*i\b|hs[\s\-]*troponin[\s\-]*i\b"),
    ("ntprobnp", r"nt[\s\-]*pro[\s\-]*bnp"),
    ("bnp", r"\bbnp\b"),
    ("ck_mb", r"ck[\s\-]*mb"),
    ("creatinine", r"creatinine"),
    ("egfr", r"egfr|gfr"),
    ("bun", r"\bbun\b|urea"),
    ("sodium", r"\bsodium\b|\bna\+?\b"),
    ("potassium", r"\bpotassium\b|\bk\+?\b"),
    ("magnesium", r"\bmagnesium\b|\bmg2\+?\b"),
    ("calcium", r"\bcalcium\b"),
    ("hemoglobin", r"h[ae]moglobin|\bhb\b"),
    ("platelets", r"platelet"),
    ("wbc", r"white (blood )?cell|\bwbc\b"),
    ("crp", r"\bcrp\b|c-reactive"),
    ("esr", r"\besr\b"),
    ("d_dimer", r"d[\s\-]*dimer"),
    ("inr", r"\binr\b"),
    ("aptt", r"aptt|ptt"),
    ("glucose", r"\bglucose\b"),
    ("hba1c", r"hba1c|glycated"),
    ("ldl", r"\bldl\b"),
    ("hdl", r"\bhdl\b"),
    ("triglycerides", r"triglycerid"),
    ("tsh", r"\btsh\b"),
    ("alt", r"\balt\b"),
    ("ast", r"\bast\b"),
    ("bilirubin", r"bilirubin"),
]


def _parse_lab_text(text: str) -> dict[str, float]:
    """Find `label ... value` pairs in a text-layer lab report."""
    import re

    lowered = text.replace(",", " ")
    found: dict[str, float] = {}
    for key, pattern in _LAB_PATTERNS:
        if key in found:
            continue
        for m in re.finditer(pattern, lowered, re.IGNORECASE):
            tail = lowered[m.end(): m.end() + 60]
            num = re.search(r"[-+]?\d+(?:[.,]\d+)?", tail)
            if not num:
                continue
            try:
                value = float(num.group().replace(",", "."))
            except ValueError:
                continue
            # Guard against grabbing a date or a reference-range bound.
            if value > 100000:
                continue
            found[key] = value
            break
    return found


# ----------------------------------------------------------------- ECG image


@router.post("/ecg/upload")
async def ecg_upload(
    request: Request,
    file: UploadFile = File(...),
    lang: str = Form("en"),
) -> dict[str, Any]:
    """Assess an uploaded ECG image and report its usable quality.

    This endpoint does **not** diagnose. See `app/engines/ecg_image.py` for the
    reasoning. Use `POST /ecg/analyse` with measured intervals for real analysis.
    """
    data = await file.read()
    if len(data) > settings.upload_max_bytes:
        raise HTTPException(413, "file_too_large")

    result = analyse_image(data, file.filename or "")
    _audit(
        request,
        "ecg.upload",
        {
            "sha256": result["sha256"][:16],
            "bytes": result["bytes"],
            "accepted": result["accepted"],
            "quality": result["quality"],
        },
    )
    return {**result, "lang": lang, "disclaimer": DISCLAIMER}


@router.get("/ai/providers")
def ai_providers() -> dict[str, Any]:
    """The provider registry, described without credentials.

    Reports what is *configured* separately from what is *working*. A base URL and
    a model id in a config file prove nothing on their own; `POST /ai/verify` is
    the smallest honest check, and this endpoint does not pretend otherwise.
    """
    from app.ai import medgemma

    return {
        # provider_status() already nests the medgemma block; repeating it here
        # would give a client two sources of truth that can drift apart.
        "providers": provider.provider_status(),
        "verify_endpoint": "/api/v1/ai/verify",
        "note_en": "Configuration is not evidence. Use POST /ai/verify to send one "
        "small request and see what actually answers.",
        "note_fa": "پیکربندی، مدرک نیست. با POST /ai/verify یک درخواست کوچک بفرستید تا "
        "ببینید واقعاً چه چیزی پاسخ می‌دهد.",
    }


@router.post("/ai/verify")
def ai_verify() -> dict[str, Any]:
    """Send one cheap request to the configured provider and report the result.

    Deliberately returns success even when the check fails: an unreachable
    provider is a *finding*, not an API error. The caller needs the reason, and a
    500 would hide it.
    """
    from app.ai import medgemma

    result = medgemma.verify()
    return {
        "attempted": result.attempted,
        "ok": result.ok,
        "served_model": result.served_model,
        "latency_ms": result.latency_ms,
        "detail_en": result.detail_en,
        "detail_fa": result.detail_fa,
        # Restated on every verify so the check can never be read as a clearance.
        "does_not_prove_en": "A successful check means a server answered. It does not "
        "establish the weights, the version, or the correctness of any answer.",
        "does_not_prove_fa": "بررسی موفق فقط یعنی سروری پاسخ داد. وزن‌ها، نسخه یا درستی "
        "هیچ پاسخی را اثبات نمی‌کند.",
        "disclaimer": DISCLAIMER,
    }
