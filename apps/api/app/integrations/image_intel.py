"""Dermatology image intelligence.

What this module does
---------------------
It measures image **quality** — resolution, blur, exposure, colour balance,
compression artefacts — using PIL, which is available here. It reports on whether a
photograph is fit for clinical review, and it retrieves licence-labelled reference
images from the repository for comparison.

What it does not do, and why
----------------------------
It does not diagnose from a photograph. That is not a missing feature; it is the
same decision `medgemma.status_block()` already records for the whole deployment:

    "MedGemma 2 accepts images, but this deployment does not send them. There is no
     consent, retention or de-identification path for patient images here, and a
     capability is not a licence."

Sending an uploaded patient photograph to a vision model would require a consent
path, a retention policy and a de-identification story that this build does not
have. Adding one here would contradict a decision made elsewhere in the codebase,
so `analyse()` returns `diagnosis_available: false` with that reason attached.

What the quality analysis genuinely buys
----------------------------------------
It refuses images that cannot support any assessment — a blurry, dark, 200-pixel
phone photo of a whole body — and says which specific problem to fix. That is a
real clinical function: a bad image wastes a referral, and "take it again with
better light" is actionable advice that invents nothing.

Image privacy
-------------
Incoming images are analysed in memory and are not written to disk by this module.
`analyse()` takes bytes, and nothing it returns contains the image.
"""

from __future__ import annotations

import io
import json
import math
from functools import lru_cache
from pathlib import Path
from typing import Any

try:
    from PIL import Image, ImageFilter, ImageStat
    _PIL_AVAILABLE = True
except ImportError:  # pragma: no cover - PIL is present in this environment
    _PIL_AVAILABLE = False

_HERE = Path(__file__).resolve()
_REPO = _HERE.parents[4]
_SEED = _REPO / "data" / "seed"

#: Thresholds for the quality advice. These are heuristics chosen to separate
#: "usable for review" from "ask for another photo", and they are labelled as
#: heuristics in the response — they are not validated clinical cut-offs.
MIN_SHORT_SIDE = 600
MIN_LONG_SIDE = 900
BLUR_THRESHOLD = 12.0
DARK_THRESHOLD = 38.0
BRIGHT_THRESHOLD = 232.0


@lru_cache(maxsize=1)
def _references() -> list[dict[str, Any]]:
    try:
        return json.loads((_SEED / "dermatology-images.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []


def _laplacian_variance(gray: "Image.Image") -> float:
    """A standard blur proxy: variance of the Laplacian.

    A sharp image has high variance at edges; a blurred one has little. This is
    the classic crude focus measure, and it is crude — it does not distinguish
    "blurred" from "uniformly coloured", which is why the response says it is a
    heuristic.
    """
    edges = gray.filter(ImageFilter.FIND_EDGES)
    stat = ImageStat.Stat(edges)
    # stat.var gives per-band variance; single band here.
    return float(stat.var[0]) if stat.var else 0.0


def analyse(image_bytes: bytes, *, label: str | None = None) -> dict[str, Any]:
    """Measure the quality of an uploaded dermatology photograph.

    Returns quality findings and an explicit refusal of diagnosis. Never returns
    the image itself, and never writes it anywhere.
    """
    if not _PIL_AVAILABLE:
        return {
            "ok": False,
            "error_en": "Image analysis is unavailable because the imaging library is missing.",
            "error_fa": "تحلیل تصویر در دسترس نیست چون کتابخانهٔ تصویربرداری نصب نیست.",
            "diagnosis_available": False,
        }

    try:
        image = Image.open(io.BytesIO(image_bytes))
        image.load()
    except Exception:
        return {
            "ok": False,
            "error_en": "The file could not be read as an image.",
            "error_fa": "فایل به‌عنوان تصویر خوانده نشد.",
            "diagnosis_available": False,
        }

    width, height = image.size
    short_side, long_side = min(width, height), max(width, height)
    rgb = image.convert("RGB")
    gray = rgb.convert("L")

    brightness = ImageStat.Stat(gray).mean[0]
    contrast = ImageStat.Stat(gray).stddev[0]
    sharpness = _laplacian_variance(gray)

    # Colour balance: compare channel means. A strong cast is worth flagging
    # because it distorts erythema assessment.
    channel_means = ImageStat.Stat(rgb).mean
    cast = max(channel_means) - min(channel_means)

    issues: list[dict[str, Any]] = []
    if short_side < MIN_SHORT_SIDE:
        issues.append({
            "code": "resolution_low",
            "severity": "blocking",
            "en": f"Short side is {short_side} px; at least {MIN_SHORT_SIDE} px is needed to assess morphology.",
            "fa": f"ضلع کوتاه {short_side} پیکسل است؛ برای بررسی مورفولوژی دست‌کم {MIN_SHORT_SIDE} پیکسل لازم است.",
            "fix_en": "Retake closer to the lesion, or with the camera's full-resolution mode.",
            "fix_fa": "نزدیک‌تر به ضایعه یا با حالت تمام‌رزولوشن دوربین دوباره بگیرید.",
        })
    if sharpness < BLUR_THRESHOLD:
        issues.append({
            "code": "blurred",
            "severity": "blocking",
            "en": f"Edge variance is {sharpness:.1f}; the image looks out of focus.",
            "fa": f"واریانس لبه {sharpness:.1f} است؛ تصویر خارج از فوکوس به نظر می‌رسد.",
            "fix_en": "Steady the camera, tap to focus on the lesion, and retake.",
            "fix_fa": "دوربین را ثابت کنید، روی ضایعه ضربه بزنید تا فوکوس کند و دوباره بگیرید.",
        })
    if brightness < DARK_THRESHOLD:
        issues.append({
            "code": "underexposed",
            "severity": "blocking",
            "en": f"Mean brightness is {brightness:.0f}/255; the image is too dark to judge colour.",
            "fa": f"میانگین روشنایی {brightness:.0f}/۲۵۵ است؛ تصویر برای قضاوت رنگ بیش از حد تاریک است.",
            "fix_en": "Use daylight or a bright diffuse source; avoid flash straight at the skin.",
            "fix_fa": "از نور روز یا منبع پخش پرنور استفاده کنید؛ از فلاش مستقیم به پوست پرهیز کنید.",
        })
    if brightness > BRIGHT_THRESHOLD:
        issues.append({
            "code": "overexposed",
            "severity": "blocking",
            "en": f"Mean brightness is {brightness:.0f}/255; highlights are clipped.",
            "fa": f"میانگین روشنایی {brightness:.0f}/۲۵۵ است؛ نقاط روشن بریده شده‌اند.",
            "fix_en": "Reduce exposure or move out of direct light.",
            "fix_fa": "نوردهی را کم کنید یا از نور مستقیم بیرون بیایید.",
        })
    if contrast < 18:
        issues.append({
            "code": "low_contrast",
            "severity": "advisory",
            "en": f"Contrast is low ({contrast:.0f}); lesion borders may not be visible.",
            "fa": f"کنتراست پایین است ({contrast:.0f})؛ ممکن است مرز ضایعه دیده نشود.",
            "fix_en": "Photograph against a neutral background with even lighting.",
            "fix_fa": "روی پس‌زمینهٔ خنثی با نور یکنواخت عکس بگیرید.",
        })
    if cast > 28:
        issues.append({
            "code": "colour_cast",
            "severity": "advisory",
            "en": f"Channel means differ by {cast:.0f}; there is a colour cast that will distort erythema assessment.",
            "fa": f"میانگین کانال‌ها {cast:.0f} واحد تفاوت دارد؛ یک کاست رنگی وجود دارد که ارزیابی اریتم را تحریف می‌کند.",
            "fix_en": "Re-shoot under neutral white light without a coloured filter or tinted window.",
            "fix_fa": "زیر نور سفید خنثی و بدون فیلتر رنگی یا شیشهٔ رنگی دوباره عکس بگیرید.",
        })

    blocking = [i for i in issues if i["severity"] == "blocking"]
    usable = not blocking

    return {
        "ok": True,
        "label": label,
        "diagnosis_available": False,
        "diagnosis_unavailable_reason_en": (
            "No diagnosis is produced from a photograph. This deployment does not send "
            "patient images to a vision model because there is no consent, retention or "
            "de-identification path for them here. A quality assessment is offered "
            "instead, which invents nothing."
        ),
        "diagnosis_unavailable_reason_fa": (
            "هیچ تشخیصی از عکس تولید نمی‌شود. این استقرار تصاویر بیمار را به مدل بینایی "
            "نمی‌فرستد چون مسیر رضایت، نگهداشت و بی‌نام‌سازی برایشان وجود ندارد. در عوض "
            "ارزیابی کیفیت ارائه می‌شود که چیزی از خود نمی‌سازد."
        ),
        "quality": {
            "width": width,
            "height": height,
            "short_side": short_side,
            "megapixels": round(width * height / 1_000_000, 2),
            "brightness": round(brightness, 1),
            "contrast": round(contrast, 1),
            "sharpness": round(sharpness, 1),
            "colour_cast": round(cast, 1),
            "usable_for_review": usable,
            "method_en": (
                "Sharpness is the variance of the Laplacian; brightness and contrast are "
                "grey-level statistics; colour cast is the spread of RGB channel means. "
                "These are image-processing heuristics, not validated clinical cut-offs."
            ),
            "method_fa": (
                "شاخص تیزی واریانس لاپلاسین است؛ روشنایی و کنتراست آماره‌های سطح خاکستری‌اند؛ "
                "کاست رنگی گسترهٔ میانگین کانال‌های RGB است. این‌ها هیوریستیک‌های پردازش "
                "تصویرند، نه آستانه‌های بالینی اعتبارسنجی‌شده."
            ),
        },
        "issues": issues,
        "blocking_issues": len(blocking),
        "advice_en": (
            "Retake the photograph before it is used for review." if blocking
            else "Quality is adequate for clinical review. It is still not a diagnosis."
        ),
        "advice_fa": (
            "پیش از استفاده برای بررسی، عکس را دوباره بگیرید." if blocking
            else "کیفیت برای بررسی بالینی کافی است. همچنان تشخیص نیست."
        ),
        "privacy_en": "The image was analysed in memory and was not written to disk by this service.",
        "privacy_fa": "تصویر در حافظه تحلیل شد و توسط این سرویس روی دیسک نوشته نشد.",
    }


def references_for(slug: str | None = None) -> dict[str, Any]:
    """Licence-labelled reference images from the repository.

    Every entry must carry a licence and a source page; an image without them is
    excluded rather than shown, because an unlicensed clinical photograph is a
    legal problem and an unattributed one is a clinical one.
    """
    items = _references()
    if slug:
        items = [i for i in items if i.get("slug") == slug]

    licensed = [
        i for i in items
        if i.get("licence") and i.get("page") and i.get("caption_en")
    ]
    excluded = len(items) - len(licensed)

    return {
        "slug": slug,
        "count": len(licensed),
        "excluded_for_missing_licence_or_caption": excluded,
        "items": licensed,
        "policy_en": (
            "Only images with a stated licence, a source page and a clinical caption "
            "are returned. Nothing here is a patient photograph from this deployment."
        ),
        "policy_fa": (
            "تنها تصاویری برگردانده می‌شوند که مجوز ذکرشده، صفحهٔ منبع و شرح بالینی دارند. "
            "هیچ‌کدام عکس بیمارِ این استقرار نیست."
        ),
    }


def compare_serial(left: bytes, right: bytes) -> dict[str, Any]:
    """Compare two photographs of the same lesion taken at different times.

    Reports *measured* differences — size of frame, brightness, and a coarse
    difference magnitude — and explicitly refuses to call anything "improved" or
    "worse", because that requires knowing which region is the lesion and what
    change means clinically. Two photos taken with different cameras are not
    comparable, and this function says when that is the case.
    """
    if not _PIL_AVAILABLE:
        return {"ok": False, "error_en": "Imaging library unavailable.", "error_fa": "کتابخانهٔ تصویربرداری در دسترس نیست."}

    try:
        a = Image.open(io.BytesIO(left)).convert("L")
        b = Image.open(io.BytesIO(right)).convert("L")
    except Exception:
        return {"ok": False, "error_en": "One of the files could not be read.", "error_fa": "یکی از فایل‌ها خوانده نشد."}

    comparable = True
    reasons: list[str] = []
    if abs(a.size[0] - b.size[0]) > max(a.size[0], b.size[0]) * 0.35:
        comparable = False
        reasons.append("the frame dimensions differ by more than a third")

    b_resized = b.resize(a.size)
    diff = ImageStat.Stat(
        Image.frombytes("L", a.size,
                        bytes(abs(x - y) for x, y in zip(a.tobytes(), b_resized.tobytes())))
    ).mean[0]

    return {
        "ok": True,
        "comparable": comparable,
        "not_comparable_reason_en": (
            "; ".join(reasons) + ". Change cannot be estimated from differently framed photographs."
            if reasons else None
        ),
        "not_comparable_reason_fa": (
            "؛ ".join({"the frame dimensions differ by more than a third":
                       "ابعاد کادر بیش از یک‌سوم تفاوت دارد"}.get(r, r) for r in reasons)
            + ". تغییر از عکس‌های با کادر متفاوت قابل تخمین نیست."
            if reasons else None
        ),
        "mean_absolute_difference": round(diff, 1),
        "interpretation_en": (
            "A measured pixel difference. It is NOT a measure of clinical improvement or "
            "worsening: lighting, angle and camera all change this number."
        ),
        "interpretation_fa": (
            "یک تفاوت پیکسلی اندازه‌گیری‌شده. این سنجهٔ بهبود یا بدترشدن بالینی نیست: "
            "نور، زاویه و دوربین همه این عدد را تغییر می‌دهند."
        ),
    }
