"""Medical safety, data governance and regulatory position.

The brief asks for GDPR/MDR framing with no regulatory-approval claims. The two
halves of that sentence pull in opposite directions and the tension is the
substance of this module.

A GDPR document that says "we comply" is worthless; compliance is a property of
an organisation's practices, not a paragraph in a repository. An MDR document
that says "not a medical device" is only credible if it also explains *why*,
because every unregulated clinical tool says the same thing and most of them are
wrong about their own status.

So each statement here is one of three kinds, and the kind is a field:

    structural   — true of the code as written, verifiable in the repository
                   (e.g. "no patient identifier is sent to any third party")
    procedural   — a practice the operator must follow, which the code can
                   support but cannot guarantee (e.g. "obtain a lawful basis")
    not_established — a status this platform does not hold and cannot claim
                   (e.g. "CE marked", "MDR certified", "DPIA completed")

Nothing in the third category is ever phrased as a plan or a near-term
certainty. "Will be certified" is a claim about the future that functions as a
claim about the present, and a clinician reading it will believe the tool is on a
path to regulatory acceptance. It is not, and this module says so.
"""

from __future__ import annotations

from typing import Any

#: Every statement declares its own kind. The kind is what stops a structural
#: fact being read as a compliance guarantee.
DATA_STATEMENTS: list[dict[str, Any]] = [
    {
        "id": "no_external_llm_by_default",
        "kind": "structural",
        "en": "The platform ships with no AI provider configured. The knowledge assistant answers "
        "from retrieved source passages by extraction, and only calls an LLM if an operator "
        "explicitly configures a provider key. With none configured, no question ever leaves "
        "the deployment.",
        "fa": "پلتفرم بدون هیچ ارائه‌دهنده هوش مصنوعی پیکربندی‌شده عرضه می‌شود. دستیار دانش با "
        "استخراج از قطعات منبع بازیابی‌شده پاسخ می‌دهد و تنها در صورتی مدل زبانی را فرا می‌خواند که "
        "گرداننده صریحاً کلید ارائه‌دهنده را تنظیم کند. بدون آن، هیچ پرسشی هرگز از استقرار خارج نمی‌شود.",
    },
    {
        "id": "patient_store_local",
        "kind": "structural",
        "en": "Patient records and observations are stored in a JSON file inside the deployment's "
        "own runtime directory. There is no external database, no sync, and no third-party "
        "storage. This is a demonstration store, not a production records system, and it holds "
        "no encryption at rest.",
        "fa": "پرونده‌های بیمار و مشاهدات در یک فایل JSON در پوشه اجرای خود استقرار ذخیره می‌شوند. "
        "هیچ پایگاه داده خارجی، همگام‌سازی یا ذخیره‌سازی شخص ثالث وجود ندارد. این یک انبار نمایشی است، "
        "نه یک سامانه پرونده تولیدی، و رمزنگاری در حالت سکون ندارد.",
    },
    {
        "id": "no_identifier_to_ai",
        "kind": "structural",
        "en": "The reasoning pipeline and the knowledge assistant never send a patient identifier, "
        "name or record to an AI provider. The assistant receives a free-text question and "
        "retrieved passages; the reasoning pipeline is a pure function of its inputs and calls "
        "no network service.",
        "fa": "خط لوله استدلال و دستیار دانش هرگز شناسه، نام یا پرونده بیمار را به ارائه‌دهنده هوش "
        "مصنوعی نمی‌فرستند. دستیار یک پرسش متنی و قطعات بازیابی‌شده می‌گیرد؛ خط لوله استدلال تابعی "
        "خالص از ورودی‌هایش است و هیچ سرویس شبکه‌ای را فرا نمی‌خواند.",
    },
    {
        "id": "audit_log",
        "kind": "structural",
        "en": "Mutating and clinical endpoints write to an in-process audit log recording the action "
        "and a non-identifying detail payload. The log is not tamper-evident and is not "
        "exported anywhere; a production deployment would need both.",
        "fa": "نقاط پایانی تغییردهنده و بالینی در یک گزارش حسابرسی درون‌فرایندی، اقدام و داده‌های "
        "غیرشناسایی‌کننده را ثبت می‌کنند. گزارش ضدِدستکاری نیست و به جایی صادر نمی‌شود؛ استقرار "
        "تولیدی به هر دو نیاز دارد.",
    },
    {
        "id": "lawful_basis_is_operators",
        "kind": "procedural",
        "en": "Establishing a lawful basis for processing, a retention period, and a lawful transfer "
        "mechanism for any personal data is the deploying organisation's responsibility. The "
        "software provides no consent capture and no data subject request workflow.",
        "fa": "تعیین مبنای قانونی پردازش، دوره نگهداری و سازوکار انتقال قانونی هر داده شخصی بر عهده "
        "سازمان مستقرکننده است. نرم‌افزار هیچ ثبت رضایت و هیچ جریان درخواست موضوع داده ندارد.",
    },
    {
        "id": "dpia_not_performed",
        "kind": "not_established",
        "en": "No Data Protection Impact Assessment has been performed. A DPIA is required before "
        "deploying this in any setting that processes identifiable patient data, and its absence "
        "means such a deployment is not ready.",
        "fa": "هیچ ارزیابی اثر حفاظت از داده انجام نشده است. پیش از استقرار در هر محیطی که داده "
        "شناسایی‌پذیر بیمار پردازش می‌کند، DPIA لازم است و نبود آن یعنی چنین استقراری آماده نیست.",
    },
]

REGULATORY_STATEMENTS: list[dict[str, Any]] = [
    {
        "id": "mdr_classification",
        "kind": "not_established",
        "en": "This software holds no medical device classification under EU MDR 2017/745 in any "
        "member state. It has not been assessed against the classification rules. An operator "
        "who deploys it for a medical purpose may thereby bring it within the regulation, and "
        "that assessment is theirs to make — but the software as published carries no "
        "classification.",
        "fa": "این نرم‌افزار هیچ طبقه‌بندی تجهیز پزشکی تحت MDR 2017/745 اتحادیه اروپا در هیچ کشور "
        "عضو ندارد. در برابر قواعد طبقه‌بندی ارزیابی نشده است. گرداننده‌ای که آن را برای هدف پزشکی "
        "مستقر کند ممکن است آن را در دامنه مقررات قرار دهد و این ارزیابی بر عهده اوست — اما نرم‌افزار "
        "به‌همان‌صورت منتشرشده هیچ طبقه‌بندی ندارد.",
    },
    {
        "id": "ce_mark",
        "kind": "not_established",
        "en": "No CE mark is held. No notified body has been involved. No conformity assessment has "
        "been performed.",
        "fa": "هیچ نشان CE وجود ندارد. هیچ نهاد اعلانی دخیل نبوده است. هیچ ارزیابی انطباق انجام نشده است.",
    },
    {
        "id": "fda_status",
        "kind": "not_established",
        "en": "This software is not cleared, approved or registered with the US FDA. It is not a "
        "510(k)-cleared device and has not been the subject of a De Novo or PMA submission.",
        "fa": "این نرم‌افزار از سوی FDA آمریکا مجاز، تأیید یا ثبت نشده است. دستگاه تأییدشده 510(k) نیست "
        "و موضوع ارسال De Novo یا PMA نبوده است.",
    },
    {
        "id": "intended_use",
        # A declaration of purpose is not a verifiable property of the code, so
        # it is not structural. It binds the operator, who is the one who
        # decides what the software is used for.
        "kind": "procedural",
        "en": "The declared intended use is education and clinical reference for healthcare "
        "professionals. The software must not be used as a diagnostic device, a prescribing "
        "system, a monitoring device or a triage tool. Any use outside that declaration is a "
        "re-purposing that the operator makes on their own authority.",
        "fa": "کاربرد اعلام‌شده، آموزش و مرجع بالینی برای متخصصان سلامت است. نرم‌افزار نباید به‌عنوان "
        "دستگاه تشخیصی، سامانه نسخه‌نویسی، دستگاه پایش یا ابزار تریاژ استفاده شود. هر استفاده‌ای خارج از "
        "این اعلام، تغییر کاربری است که گرداننده به اختیار خود انجام می‌دهد.",
    },
    {
        "id": "clinical_governance",
        "kind": "procedural",
        "en": "Any clinical deployment requires a named clinical owner, a local sign-off process for "
        "the knowledge base, and a route for reporting a wrong answer. The platform marks its "
        "content 'seeded — awaiting clinical sign-off', and that marking is accurate.",
        "fa": "هر استقرار بالینی نیازمند یک مالک بالینی نام‌دار، فرایند تأیید محلی پایگاه دانش و مسیری "
        "برای گزارش پاسخ نادرست است. پلتفرم محتوای خود را «بذرگذاری‌شده — در انتظار تأیید بالینی» علامت "
        "می‌زند و این علامت دقیق است.",
    },
]

SAFETY_RULES: list[dict[str, Any]] = [
    {
        "id": "no_prescribing",
        "en": "The platform never generates a prescription, never transmits an order, and never "
        "selects a dose for a patient. Treatment content is reference material and every "
        "treatment output carries that statement.",
        "fa": "پلتفرم هرگز نسخه تولید نمی‌کند، سفارش ارسال نمی‌کند و دوزی برای بیمار انتخاب نمی‌کند. "
        "محتوای درمانی مرجع است و هر خروجی درمانی این جمله را حمل می‌کند.",
    },
    {
        "id": "emergency_routing",
        "en": "Questions matching emergency signals are routed to an emergency notice before any "
        "educational content, because a patient asking the assistant is not the same reader as a "
        "clinician asking the reference.",
        "fa": "پرسش‌هایی که با نشانه‌های اورژانسی تطبیق می‌یابند، پیش از هر محتوای آموزشی به هشدار "
        "اورژانس هدایت می‌شوند، چون بیماری که از دستیار می‌پرسد همان خواننده‌ای نیست که پزشک از مرجع می‌پرسد.",
    },
    {
        "id": "uncertainty_required",
        "en": "Every differential, reasoning trace and answer states what it does not know. A "
        "response that omits its uncertainty section is a bug, and the answer format treats an "
        "unfillable section as unavailable rather than blank.",
        "fa": "هر تشخیص افتراقی، ردیابی استدلال و پاسخ اعلام می‌کند چه چیزی را نمی‌داند. پاسخ بدون بخش "
        "عدم قطعیت یک ایراد است و قالب پاسخ بخشی را که پر نمی‌شود «در دسترس نیست» می‌شمارد، نه خالی.",
    },
    {
        "id": "no_model_as_patient",
        "en": "No prognostic model output is presented as a patient-specific prediction. The model "
        "registry exposes population, cohort and validation level with every statistic.",
        "fa": "هیچ خروجی مدل پیش‌آگهی به‌عنوان پیش‌بینی مختص بیمار ارائه نمی‌شود. ثبت مدل‌ها جمعیت، "
        "کوهورت و سطح اعتبارسنجی را همراه هر آماره نشان می‌دهد.",
    },
]


def build_governance_report() -> dict[str, Any]:
    statements = DATA_STATEMENTS + REGULATORY_STATEMENTS
    counts: dict[str, int] = {}
    for statement in statements:
        counts[statement["kind"]] = counts.get(statement["kind"], 0) + 1

    return {
        "summary": {
            "structural": counts.get("structural", 0),
            "procedural": counts.get("procedural", 0),
            "not_established": counts.get("not_established", 0),
            "headline_en": (
                f"{counts.get('structural', 0)} statements are structural facts about the code, "
                f"{counts.get('procedural', 0)} are obligations on the operator, and "
                f"{counts.get('not_established', 0)} are statuses this platform does not hold. "
                "The third group is the one to read first."
            ),
            "headline_fa": (
                f"{counts.get('structural', 0)} گزاره، واقعیت ساختاری کد است، "
                f"{counts.get('procedural', 0)} تعهد گرداننده و "
                f"{counts.get('not_established', 0)} وضعیتی است که این پلتفرم ندارد. "
                "گروه سوم را اول بخوانید."
            ),
        },
        "data_governance": DATA_STATEMENTS,
        "regulatory": REGULATORY_STATEMENTS,
        "safety_rules": SAFETY_RULES,
        "kind_definitions": {
            "structural": {
                "en": "True of the code as written and verifiable in the repository.",
                "fa": "درباره کد به‌همان‌صورت نوشته‌شده صادق و در مخزن قابل راستی‌آزمایی است.",
            },
            "procedural": {
                "en": "A practice the operator must follow. The code can support it but cannot "
                "guarantee it.",
                "fa": "رویه‌ای که گرداننده باید دنبال کند. کد می‌تواند پشتیبان باشد اما نمی‌تواند آن را تضمین کند.",
            },
            "not_established": {
                "en": "A status this platform does not hold. Stated so that its absence is not "
                "mistaken for an oversight.",
                "fa": "وضعیتی که این پلتفرم ندارد. ذکر شده تا نبودش با یک غفلت اشتباه نشود.",
            },
        },
        "no_approval_claim": {
            "en": "This platform makes no claim of regulatory approval, certification, clearance, "
            "endorsement or clinical validation in any jurisdiction. It has not been reviewed by "
            "any regulator.",
            "fa": "این پلتفرم هیچ ادعایی درباره تأیید نظارتی، گواهی، مجوز، تأییدیه یا اعتبارسنجی "
            "بالینی در هیچ حوزه قضایی مطرح نمی‌کند. توسط هیچ ناظری بررسی نشده است.",
        },
    }
