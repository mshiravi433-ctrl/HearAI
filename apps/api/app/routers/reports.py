"""PDF report generation (bilingual).

Uses ReportLab with a bundled DejaVu font so Persian and English text both
render. The font files are downloaded at build time by `scripts/fetch_fonts.py`
(or supplied through CARDIOAI_FONT_DIR); if no Persian-capable font is
available the generator falls back to Helvetica and flags the report.
"""

from __future__ import annotations

import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.i18n import DISCLAIMER
from app.models.schemas import ReportRequest
from app.store import patient_store

router = APIRouter(tags=["reports"])

_FONT_CANDIDATES = [
    ("Vazirmatn", "Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf"),
    ("DejaVuSans", "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
]


def _register_fonts() -> tuple[str, str, bool]:
    """Return (regular_font, bold_font, persian_supported)."""
    directories = [os.environ.get("CARDIOAI_FONT_DIR", ""), "fonts", str(Path.home() / ".fonts")]
    for name, regular, bold in _FONT_CANDIDATES:
        for directory in directories:
            if not directory:
                continue
            base = Path(directory)
            if (base / regular).exists():
                try:
                    pdfmetrics.registerFont(TTFont(name, str(base / regular)))
                    if (base / bold).exists():
                        pdfmetrics.registerFont(TTFont(f"{name}-Bold", str(base / bold)))
                        bold_name = f"{name}-Bold"
                    else:
                        bold_name = name
                    return name, bold_name, True
                except Exception:
                    continue
    return "Helvetica", "Helvetica-Bold", False


@router.post("/reports/pdf")
def generate_pdf(req: ReportRequest, request: Request) -> Response:
    regular, bold, persian_ok = _register_fonts()
    lang = req.lang
    rtl = lang == "fa"

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CardioTitle", parent=styles["Title"], fontName=bold, fontSize=18, leading=24
    )
    h2 = ParagraphStyle(
        "CardioH2", parent=styles["Heading2"], fontName=bold, fontSize=13, leading=18, spaceBefore=10
    )
    body = ParagraphStyle("CardioBody", parent=styles["BodyText"], fontName=regular, fontSize=10, leading=15)
    small = ParagraphStyle(
        "CardioSmall",
        parent=styles["BodyText"],
        fontName=regular,
        fontSize=8,
        leading=11,
        textColor=colors.grey,
    )

    buffer_path = Path("/tmp") / f"cardioai-report-{datetime.now(UTC).strftime('%Y%m%d%H%M%S%f')}.pdf"
    doc = SimpleDocTemplate(
        str(buffer_path),
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=req.title,
    )

    story: list[Any] = []
    story.append(Paragraph(req.title, title_style))
    story.append(
        Paragraph(
            f"CardioAI · {datetime.now(UTC).strftime('%Y-%m-%d %H:%M UTC')}",
            small,
        )
    )
    if not persian_ok and rtl:
        story.append(
            Paragraph(
                "Persian font not bundled in this environment — text may not render correctly. "
                "Run scripts/fetch_fonts.py.",
                small,
            )
        )
    story.append(Spacer(1, 6 * mm))

    patient = patient_store.get(req.patient_id) if req.patient_id else None
    if req.patient_id and patient is None:
        raise HTTPException(status_code=404, detail={"error": "patient_not_found", "id": req.patient_id})
    if patient:
        story.append(Paragraph("Patient summary" if not rtl else "خلاصه بیمار", h2))
        rows = [
            ["ID", patient["id"][:8]],
            ["Name" if not rtl else "نام", patient["name"]],
            ["Age / Sex" if not rtl else "سن / جنسیت", f"{patient['age']} / {patient['sex']}"],
            ["Conditions" if not rtl else "بیماری‌ها", ", ".join(patient.get("conditions", [])) or "—"],
            ["Medications" if not rtl else "داروها", ", ".join(patient.get("medications", [])) or "—"],
            ["Allergies" if not rtl else "حساسیت‌ها", ", ".join(patient.get("allergies", [])) or "—"],
        ]
        table = Table(rows, colWidths=[35 * mm, 130 * mm])
        table.setStyle(
            TableStyle(
                [
                    ("FONT", (0, 0), (-1, -1), regular, 9),
                    ("GRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                    ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ]
            )
        )
        story.append(table)
        story.append(Spacer(1, 4 * mm))

    for section in req.sections:
        heading = section.get("title") or section.get("title_fa") or "Section"
        story.append(Paragraph(str(heading), h2))
        content = section.get("content") or ""
        if isinstance(content, list):
            content = "<br/>".join(str(c) for c in content)
        story.append(Paragraph(str(content).replace("\n", "<br/>"), body))
        story.append(Spacer(1, 2 * mm))

    if req.orchestrator_result:
        result = req.orchestrator_result
        story.append(Paragraph("AI consult summary" if not rtl else "خلاصه مشاوره هوش مصنوعی", h2))
        story.append(Paragraph(f"Task: {result.get('task')} · Confidence: {result.get('confidence')}", body))
        for agent in result.get("agents", []):
            text = agent.get("content_fa") if rtl else agent.get("content_en")
            story.append(Paragraph(f"<b>{agent.get('agent')}</b>: {text}", body))
        if result.get("contradictions"):
            story.append(Paragraph("<b>Disagreements / contradictions</b>", body))
            for c in result["contradictions"]:
                story.append(Paragraph(c.get("message_fa") if rtl else c.get("message_en"), body))
        story.append(PageBreak())

    story.append(Paragraph("Professional disclaimer" if not rtl else "سلب مسئولیت حرفه‌ای", h2))
    story.append(Paragraph(DISCLAIMER[lang], body))
    story.append(Spacer(1, 4 * mm))
    story.append(
        Paragraph(
            "Generated by CardioAI. This document is a clinical decision-support artefact and requires "
            "review and signature by a licensed clinician.",
            small,
        )
    )

    doc.build(story)
    pdf_bytes = buffer_path.read_bytes()
    buffer_path.unlink(missing_ok=True)

    _audit(request, "reports.pdf", {"patient_id": req.patient_id, "lang": lang})
    filename = "cardioai-report.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _audit(request: Request, action: str, detail: dict[str, Any]) -> None:
    log = getattr(request.app.state, "audit", None)
    if log is not None:
        log.record(action, detail)
