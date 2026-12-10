"""ECG analysis engine (v0 — rules on interval measurements).

IMPORTANT (Master Spec §7.1): clinical ECG interpretation requires a trained,
externally validated model. This engine accepts *measured* interval values and
applies transparent, auditable rules. It must never be presented as an
interpreting algorithm. If raw waveform samples are supplied, the API returns a
`raw_waveform_unsupported` status rather than a fabricated interpretation.
"""

from __future__ import annotations

from typing import Any

QT_MAX = {"male": 450, "female": 470}
QT_WARN = {"male": 440, "female": 460}


def _bazett(qt_ms: float, hr: float) -> float:
    return qt_ms / (60.0 / hr) ** 0.5 if hr > 0 else 0.0


def _fridericia(qt_ms: float, hr: float) -> float:
    return qt_ms / (60.0 / hr) ** (1.0 / 3.0) if hr > 0 else 0.0


def analyse_ecg(payload: dict[str, Any]) -> dict[str, Any]:
    if payload.get("waveform") or payload.get("dicom") or payload.get("file"):
        return {
            "status": "raw_waveform_unsupported",
            "message_en": (
                "Raw waveform analysis requires an externally validated ECG deep-learning model "
                "(e.g. a 12-lead CNN with multi-centre validation). This demo endpoint only "
                "applies rules to clinically measured intervals."
            ),
            "message_fa": (
                "تحلیل سیگنال خام نیازمند یک مدل یادگیری عمیق اعتبارسنجی‌شده ECG است. "
                "این نسخه نمایشی فقط قواعد را روی فواصل اندازه‌گیری‌شده اعمال می‌کند."
            ),
            "engine": "rules",
            "confidence": 0.0,
        }

    hr = payload.get("heart_rate")
    rhythms = []
    findings: list[dict[str, Any]] = []
    flags: list[str] = []
    confidence = 0.55

    if hr is not None:
        if hr < 50:
            rhythms.append({"code": "bradycardia", "en": "Bradycardia < 50 bpm", "fa": "برادی‌کاردی زیر ۵۰"})
        elif hr < 60:
            rhythms.append(
                {"code": "sinus-bradycardia", "en": "Sinus bradycardia", "fa": "برادی‌کاردی سینوسی"}
            )
        elif hr <= 100:
            rhythms.append({"code": "normal-rate", "en": "Normal heart rate", "fa": "ضربان طبیعی"})
        elif hr <= 150:
            rhythms.append(
                {"code": "tachycardia", "en": "Tachycardia > 100 bpm", "fa": "تاکی‌کاردی بیش از ۱۰۰"}
            )
        else:
            rhythms.append(
                {
                    "code": "extreme-tachycardia",
                    "en": "Extreme tachycardia > 150 bpm",
                    "fa": "تاکی‌کاردی شدید بیش از ۱۵۰",
                }
            )

    rhythm_type = (payload.get("rhythm") or "").lower()
    if "irregular" in rhythm_type or payload.get("irregular_rr"):
        rhythms.append(
            {
                "code": "irregular",
                "en": "Irregular RR intervals — consider AF",
                "fa": "فواصل RR نامنظم — احتمال AF",
            }
        )
        flags.append(
            "The differential of an irregular rhythm should include atrial fibrillation and multifocal atrial tachycardia."
        )

    pr = payload.get("pr_ms")
    if pr is not None:
        if pr > 200:
            findings.append(
                {
                    "code": "first-degree-av-block",
                    "en": "PR > 200 ms: first-degree AV block",
                    "fa": "PR بیش از ۲۰۰: بلوک AV درجه یک",
                    "severity": "moderate",
                }
            )
        elif pr < 120:
            findings.append(
                {
                    "code": "short-pr",
                    "en": "PR < 120 ms: consider pre-excitation / Wolf-Parkinson-White",
                    "fa": "PR کمتر از ۱۲۰: پیش‌تحریک / WPW",
                    "severity": "major",
                }
            )

    qrs = payload.get("qrs_ms")
    if qrs is not None:
        if qrs >= 120:
            findings.append(
                {
                    "code": "wide-qrs",
                    "en": "QRS ≥ 120 ms: bundle branch block or ventricular rhythm",
                    "fa": "QRS ≥ ۱۲۰: بلوک شاخه‌ای یا ریتم بطنی",
                    "severity": "moderate",
                }
            )
        elif qrs < 80:
            findings.append({"code": "narrow-qrs", "en": "Narrow QRS", "fa": "QRS باریک", "severity": "info"})

    qt = payload.get("qt_ms")
    sex = (payload.get("sex") or "male").lower()
    sex_key = "female" if sex.startswith("f") else "male"
    qtc_b = qtc_f = None
    if qt and hr:
        qtc_b = round(_bazett(qt, hr), 1)
        qtc_f = round(_fridericia(qt, hr), 1)
        if qtc_b >= QT_MAX[sex_key]:
            findings.append(
                {
                    "code": "long-qt",
                    "en": f"QTc (Bazett) {qtc_b} ms is prolonged (≥ {QT_MAX[sex_key]} ms) — risk of torsades",
                    "fa": f"QTc (Bazett) {qtc_b} میلی‌ثانیه طولانی است — خطر تورساد",
                    "severity": "major",
                }
            )
            confidence = 0.75
        elif qtc_b >= QT_WARN[sex_key]:
            findings.append(
                {
                    "code": "borderline-qt",
                    "en": f"Borderline QTc {qtc_b} ms",
                    "fa": f"QTc مرزی {qtc_b} میلی‌ثانیه",
                    "severity": "moderate",
                }
            )
        if abs(qtc_b - qtc_f) > 20:
            flags.append(
                "QTc differs > 20 ms between Bazett and Fridericia — repeat measurement and consider manual confirmation."
            )

    axis = (payload.get("axis") or "").lower()
    if axis in {"left", "lad"}:
        findings.append(
            {
                "code": "left-axis-deviation",
                "en": "Left axis deviation",
                "fa": "انحراف محور به چپ",
                "severity": "info",
            }
        )
    elif axis in {"right", "rad"}:
        findings.append(
            {
                "code": "right-axis-deviation",
                "en": "Right axis deviation",
                "fa": "انحراف محور به راست",
                "severity": "info",
            }
        )

    st = payload.get("st_deviation_mm")
    if st is not None:
        if st >= 1.0:
            findings.append(
                {
                    "code": "st-elevation",
                    "en": f"ST elevation {st} mm — consider STEMI and activate emergency pathway",
                    "fa": f"بالا رفتن ST به میزان {st} میلی‌متر — احتمال STEMI و فعال‌سازی مسیر اورژانس",
                    "severity": "critical",
                }
            )
        elif st <= -1.0:
            findings.append(
                {
                    "code": "st-depression",
                    "en": f"ST depression {abs(st)} mm — ischaemia",
                    "fa": f"افت ST به میزان {abs(st)} میلی‌متر — ایسکمی",
                    "severity": "major",
                }
            )

    t_inv = payload.get("t_inversion")
    if t_inv:
        findings.append(
            {"code": "t-inversion", "en": "T-wave inversion", "fa": "معکوس شدن موج T", "severity": "moderate"}
        )

    quality = payload.get("quality")
    if quality is None:
        quality = 0.9
    if quality < 0.5:
        flags.append("Signal quality is low — do not rely on these measurements; repeat the ECG.")
        confidence = min(confidence, 0.35)

    critical = any(f.get("severity") == "critical" for f in findings)
    status = "analysis-complete"
    if critical:
        status = "emergency-flag"

    return {
        "status": status,
        "engine": "rules",
        "confidence": round(confidence, 2),
        "heart_rate": hr,
        "rhythms": rhythms,
        "findings": findings,
        "intervals": {
            "pr_ms": pr,
            "qrs_ms": qrs,
            "qt_ms": qt,
            "qtc_bazett_ms": qtc_b,
            "qtc_fridericia_ms": qtc_f,
        },
        "quality": {
            "score": quality,
            "grade": "good" if quality >= 0.8 else "acceptable" if quality >= 0.5 else "poor",
        },
        "flags": flags,
        "next_steps_en": (
            "Confirmed ST elevation on a 12-lead ECG is a time-critical emergency — activate the system response now."
            if critical
            else "Correlate with symptoms, prior ECGs and troponin; a normal ECG does not exclude ACS."
        ),
        "next_steps_fa": (
            "بالا رفتن ST در نوار قلب ۱۲ لید یک اورژانس وابسته به زمان است — همین حالا مسیر اورژانس را فعال کنید."
            if critical
            else "با علائم، نوارهای قبلی و تروپونین تطبیق دهید؛ نوار قلب طبیعی ACS را رد نمی‌کند."
        ),
        "disclaimer_en": "Rule-based educational analysis — not a validated ECG interpretation.",
        "disclaimer_fa": "تحلیل قاعده‌محور آموزشی — جایگزین تفسیر اعتبارسنجی‌شده ECG نیست.",
    }
