"""ECG image analysis — what is genuinely possible, and what is not.

A photographed or scanned 12-lead ECG contains no digital signal. Claims like
"this image shows STEMI in V2" require either a validated image classifier or a
trained reader. Neither is available here, so this module does something
narrower and honest:

1. **Quality gate** — resolution, contrast, aspect ratio, and a pink-vs-white
   grid check. A blurry phone photo is rejected *before* anything is said about
   it, because a confident reading of an unreadable image is the most dangerous
   output a tool like this can produce.
2. **Grid calibration** — if the tracing uses the standard pink ECG grid, the
   small-square pitch is detected so millimetres map to seconds and millivolts.
   Without calibration every interval claim would be a guess, so when
   calibration fails we say so instead of guessing.
3. **Lead framing** — detects whether the image looks like a standard 4x3 or
   continuous-strip layout, and reports which leads appear to be present.
   This is image *geometry*, not signal analysis.
4. **Explicit refusal** of rhythm/ischaemia/interval interpretation from pixels,
   with the pointer to the manual editor, which does produce real analysis.

Everything returned states its method. `interprets_signals: false` is the
contract the API and UI rely on.
"""

from __future__ import annotations

import hashlib
import io
from typing import Any

try:  # Pillow is a hard dependency, but never let an import kill the API.
    from PIL import Image, ImageFilter, ImageStat
    _HAS_PIL = True
except Exception:  # pragma: no cover
    _HAS_PIL = False

MAX_BYTES = 8 * 1024 * 1024
_MIN_EDGE = 500          # below this the trace is unreadable
_RECOMMENDED_EDGE = 1200
_MIN_CONTRAST = 18.0     # std-dev of the greyscale image
_MIN_SHARPNESS = 4.0     # variance of the Laplacian-like edge filter


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sharpness(img: "Image.Image") -> float:
    """Variance of the edge-filtered greyscale image (a focus proxy)."""
    edges = img.convert("L").filter(ImageFilter.FIND_EDGES)
    return float(ImageStat.Stat(edges).stddev[0])


def _grid_pitch(pink_mask: "Image.Image") -> float | None:
    """Estimate the ECG paper small-square pitch in pixels.

    Standard ECG paper is a 1 mm grid. Crucially we measure the *gap between
    grid lines*, not the thickness of the ink: on real prints a line is 1 px and
    the square is what matters. Sampling a single row is unreliable because a
    row that happens to lie on a horizontal grid line is pink everywhere, so we
    take many rows, skip rows whose pink coverage is near-total, and keep the
    modal gap. Returns None if no regular grid is found — the caller then
    refuses to calibrate rather than guessing.
    """
    w, h = pink_mask.size
    px = pink_mask.load()
    row_step = max(1, h // 120)
    counts: dict[int, int] = {}
    for y in range(row_step, h - row_step, row_step):
        row_pink = sum(1 for x in range(0, w, 3) if px[x, y])
        coverage = row_pink / max(1, len(range(0, w, 3)))
        if coverage > 0.5:  # this row sits on a horizontal grid line
            continue
        last = None
        for x in range(w):
            if px[x, y]:
                if last is not None:
                    gap = x - last
                    if 1 <= gap <= 40:
                        counts[gap] = counts.get(gap, 0) + 1
                last = x
    if not counts:
        return None
    gap, hits = max(counts.items(), key=lambda kv: kv[1])
    total = sum(counts.values())
    # A genuine grid dominates the gap histogram.
    if hits < 10 or hits / total < 0.20:
        return None
    return float(gap)


def analyse_image(data: bytes, filename: str = "") -> dict[str, Any]:
    """Assess an uploaded ECG image. Never claims a clinical interpretation."""
    digest = _sha256(data)
    base: dict[str, Any] = {
        "filename": filename,
        "sha256": digest,
        "bytes": len(data),
        "interprets_signals": False,
        "method": "image quality + grid geometry only",
        "reproducible": False,
    }

    if len(data) > MAX_BYTES:
        return {
            **base,
            "accepted": False,
            "quality": "rejected",
            "reason_en": f"File is larger than {MAX_BYTES // (1024 * 1024)} MB.",
            "reason_fa": f"حجم فایل بیشتر از {MAX_BYTES // (1024 * 1024)} مگابایت است.",
        }

    if not _HAS_PIL:
        return {
            **base,
            "accepted": False,
            "quality": "unavailable",
            "reason_en": "Image library unavailable on this deployment.",
            "reason_fa": "کتابخانه تصویر در این استقرار در دسترس نیست.",
        }

    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:
        return {
            **base,
            "accepted": False,
            "quality": "rejected",
            "reason_en": "File is not a readable image (JPEG/PNG expected).",
            "reason_fa": "فایل تصویر قابل خواندن نیست (JPEG/PNG انتظار می‌رود).",
        }

    w, h = img.size
    grey = img.convert("L")
    stat = ImageStat.Stat(grey)
    contrast = float(stat.stddev[0])
    sharpness = _sharpness(img)
    min_edge = min(w, h)
    max_edge = max(w, h)
    aspect = round(w / h, 2) if h else 0.0

    # Pink grid detection: ECG paper is (roughly) R high, G/B low.
    rgb = img.convert("RGB")
    r, g, b = rgb.split()
    pink_px = 0
    sampled = 0
    pr, pg, pb = r.load(), g.load(), b.load()
    step = max(1, min(w, h) // 200)  # dense enough to hit 1 px grid lines
    for y in range(0, h, step):
        for x in range(0, w, step):
            sampled += 1
            rv, gv, bv = pr[x, y], pg[x, y], pb[x, y]
            # Pink/red grid ink: red clearly dominant, and not pure white.
            if rv - bv >= 15 and rv - gv >= 15 and rv > 150:
                pink_px += 1
    pink_ratio = round(pink_px / sampled, 3) if sampled else 0.0

    pitch = None
    if pink_ratio > 0.005:
        mask = Image.new("1", (w, h))
        mp = mask.load()
        for y in range(h):
            for x in range(w):
                rv, gv, bv = pr[x, y], pg[x, y], pb[x, y]
                if rv - bv >= 15 and rv - gv >= 15 and rv > 150:
                    mp[x, y] = 1
        pitch = _grid_pitch(mask)

    problems_en: list[str] = []
    problems_fa: list[str] = []
    if min_edge < _MIN_EDGE:
        problems_en.append(f"Resolution too low ({w}×{h}); at least {_MIN_EDGE} px on the short edge is needed.")
        problems_fa.append(f"رزولوشن بسیار پایین ({w}×{h})؛ حداقل {_MIN_EDGE} پیکسل لازم است.")
    if contrast < _MIN_CONTRAST:
        problems_en.append(f"Contrast is low ({contrast:.0f}); the trace may be washed out.")
        problems_fa.append(f"کنتراست پایین است ({contrast:.0f}).")
    if sharpness < _MIN_SHARPNESS:
        problems_en.append(f"Image looks out of focus (sharpness {sharpness:.1f}).")
        problems_fa.append(f"تصویر تار به نظر می‌رسد (وضوح {sharpness:.1f}).")
    if aspect < 0.6 or aspect > 4.0:
        problems_en.append(f"Unusual aspect ratio ({aspect}); a 12-lead print is typically 2:1 to 3:1.")
        problems_fa.append(f"نسبت ابعاد غیرمعمول ({aspect}).")

    accepted = len(problems_en) == 0
    quality = "good" if accepted and contrast >= 30 and sharpness >= 8 else "acceptable" if accepted else "rejected"

    # --- lead layout guess (geometry, not diagnosis) ----------------------
    layout = "unknown"
    leads_visible: list[str] = []
    if accepted:
        if 0.4 <= aspect <= 1.2 and pink_ratio > 0.01:
            layout = "single-lead strip (portrait)"
            leads_visible = ["rhythm strip"]
        elif aspect > 1.4:
            layout = "12-lead 4×3 + rhythm strip (landscape) — likely"
            leads_visible = ["I", "II", "III", "aVR", "aVL", "aVF",
                             "V1", "V2", "V3", "V4", "V5", "V6"]

    calibration = None
    if pitch:
        mm_per_s = 25.0
        calibration = {
            "small_square_px": round(pitch, 2),
            "paper_speed_mm_s": mm_per_s,
            "ms_per_small_square": 40.0,
            "mv_per_10mm": 1.0,
            "note": (
                "Derived from the detected 1 mm grid. Verify against a calibration "
                "pulse before using any interval measured on this image."
            ),
        }

    return {
        **base,
        "accepted": accepted,
        "quality": quality,
        "dimensions": {"width": w, "height": h},
        "aspect_ratio": aspect,
        "contrast": round(contrast, 1),
        "sharpness": round(sharpness, 1),
        "pink_grid_ratio": pink_ratio,
        "grid_calibration": calibration,
        "layout_guess": layout,
        "leads_visible": leads_visible,
        "problems_en": problems_en,
        "problems_fa": problems_fa,
        "reason_en": problems_en[0] if problems_en else "",
        "reason_fa": problems_fa[0] if problems_fa else "",
        "next_steps_en": (
            [
                "Enter the measured intervals in the manual ECG editor — that path performs real analysis.",
                "If the rhythm cannot be determined from this image, obtain a diagnostic-quality 12-lead.",
                "Never treat from an image reading alone; confirm on the original tracing.",
            ]
            if accepted
            else [
                "Re-photograph the tracing flat, in even light, filling the frame.",
                "Prefer a flatbed scan at ≥ 300 dpi over a phone photo (moiré and glare destroy resolution).",
                "Alternatively, enter the intervals manually.",
            ]
        ),
        "next_steps_fa": (
            [
                "فواصل اندازه‌گیری‌شده را در ویرایشگر دستی وارد کنید — آن مسیر تحلیل واقعی انجام می‌دهد.",
                "اگر ریتم از این تصویر قابل تعیین نیست، یک نوار ۱۲ لیدی با کیفیت تشخیصی تهیه کنید.",
                "هرگز تنها بر پایه خواندن تصویر درمان نکنید؛ با نوار اصلی تأیید کنید.",
            ]
            if accepted
            else [
                "نوار را صاف، با نور یکنواخت و پرکننده کادر دوباره عکس بگیرید.",
                "اسکن تخت با حداقل ۳۰۰ dpi را به عکس موبایل ترجیح دهید.",
                "در غیر این صورت فواصل را دستی وارد کنید.",
            ]
        ),
        "not_assessed": [
            "rhythm", "ST segment", "T waves", "intervals (PR/QRS/QT)",
            "axis", "hypertrophy", "ischaemia", "block",
        ],
        "why_not_assessed": (
            "Pixel-level ECG interpretation needs a validated image classifier trained "
            "on labelled ECGs. None is deployed. Reporting a rhythm from an unvalidated "
            "pipeline would be a fabrication, so this endpoint reports quality and "
            "geometry only and hands the clinical analysis to the manual editor."
        ),
    }
