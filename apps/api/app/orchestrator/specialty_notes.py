"""Specialty notes — prose that says what each specialty is for and, where relevant,
what it deliberately does not do.

Kept as a separate data file rather than inline so the registry stays readable and
so this table can grow without touching the Specialty definitions. Applied at import
time by `specialties.py`.

Why these notes exist at all: a registry of fifty specialties that differ only by a
list of keywords is a lie about coverage. Most of these are framework-level — the
corpus is cardiology-deep and general-medicine-shallow — and the note is where that
is stated in the product rather than only in the report.
"""

NOTES: dict[str, tuple[str, str]] = {
    "internal-medicine": (
        "General internal medicine answers are assembled from the corpus rather than "
        "given a disease-specific frame; the specialty exists to catch questions that "
        "name no organ system.",
        "پاسخ‌های پزشکی داخلی عمومی از پیکره مونتاژ می‌شوند نه با چارچوب بیماری‌محور؛ "
        "این تخصص برای گرفتن پرسش‌هایی است که دستگاه خاصی را نام نمی‌برند.",
    ),
    "family-medicine": (
        "Primary-care framing: the same evidence read with attention to comorbidity, "
        "polypharmacy and what can be done in an office rather than a hospital.",
        "چارچوب مراقبت اولیه: همان شواهد با توجه به بیماری‌های همراه، چنددارویی و آنچه "
        "در مطب شدنی است نه بیمارستان.",
    ),
    "electrophysiology": (
        "Owns the rhythm instruments and the QT calculation. Arrhythmia questions route "
        "here before general cardiology.",
        "صاحب ابزارهای ریتم و محاسبهٔ QT است. پرسش‌های آریتمی پیش از قلب عمومی به اینجا "
        "می‌رسند.",
    ),
    "heart-failure": (
        "Separate from cardiology because the guideline landscape is distinct: HFrEF, "
        "HFmrEF and HFpEF have different trials and different thresholds.",
        "از قلب جدا است چون چشم‌انداز راهنما متفاوت است: HFrEF، HFmrEF و HFpEF "
        "کارآزمایی‌ها و آستانه‌های متفاوتی دارند.",
    ),
    "interventional-cardiology": (
        "Covers catheterisation, stents and the peri-procedural questions. It does not "
        "plan a procedure; it answers about evidence for one.",
        "کاتتریزاسیون، استنت و پرسش‌های حین پروسیجرره را پوشش می‌دهد. برای پروسیجر "
        "برنامه نمی‌نویسد؛ دربارهٔ شواهد آن پاسخ می‌دهد.",
    ),
    "hematology": (
        "Owns anticoagulation questions where the haematology context dominates, and the "
        "bleeding-risk instruments. Warfarin-versus-DOAC questions in AF route to "
        "cardiology instead, because the decision is an AF decision.",
        "پرسش‌های ضدانعقاد را وقتی زمینهٔ خون‌شناسی غالب است و ابزارهای خطر خونریزی را "
        "دارد. مقایسهٔ وارفارین و DOAC در AF به قلب می‌رود، چون تصمیم، تصمیم AF است.",
    ),
    "pulmonology": (
        "Owns PERC, CURB-65 and the pulmonary embolism instruments that are not "
        "cardiology-specific. PE splits between here and cardiology depending on the "
        "question asked.",
        "صاحب PERC، CURB-65 و ابزارهای آمبولی ریه که مخصوص قلب نیستند. آمبولی ریه بسته "
        "به پرسش بین اینجا و قلب تقسیم می‌شود.",
    ),
    "critical-care": (
        "SOFA and APACHE II live here. The framing is severity and organ dysfunction, "
        "not diagnosis.",
        "SOFA و APACHE II اینجا هستند. چارچوب، شدت و اختلال ارگان است، نه تشخیص.",
    ),
    "emergency-medicine": (
        "The red-flag lexicon draws on this specialty most heavily. Emergency framing "
        "never waits for analysis, which is why the safety layer runs before routing.",
        "واژگان علائم خطر بیشترین وام را از این تخصص می‌گیرد. چارچوب اورژانس هرگز منتظر "
        "تحلیل نمی‌ماند؛ به همین دلیل لایهٔ ایمنی پیش از مسیریابی اجرا می‌شود.",
    ),
    "clinical-pharmacology": (
        "Owns dosing, interactions and renal dose adjustment. A question naming a drug "
        "without a disease context lands here rather than on a disease specialty.",
        "صاحب دوز، تداخل و تنظیم دوز کلیوی است. پرسشی که دارو را بدون زمینهٔ بیماری نام "
        "می‌برد اینجا می‌نشیند، نه در تخصص بیماری.",
    ),
    "nephrology": (
        "Owns eGFR and Cockcroft-Gault, and the electrolyte instruments. Dose questions "
        "in renal impairment route to clinical pharmacology, with eGFR as evidence.",
        "صاحب eGFR و Cockcroft-Gault و ابزارهای الکترولیت است. پرسش دوز در نارسایی کلیوی "
        "به داروشناسی بالینی می‌رود و eGFR شاهد است.",
    ),
    "endocrinology": (
        "Owns corrected calcium and osmolality. Diabetes questions route to diabetology "
        "where that specialty is deeper.",
        "صاحب کلسیم تصحیح‌شده و اسمولالیتی است. پرسش‌های دیابت در جایی که آن تخصص "
        "عمیق‌تر است به دیابت می‌روند.",
    ),
    "infectious-disease": (
        "Owns the sepsis screening instruments alongside critical care. CURB-65 and "
        "qSOFA are the common entry points.",
        "ابزارهای غربالگری سپسیس را در کنار مراقبت ویژه دارد. CURB-65 و qSOFA نقاط ورود "
        "رایج‌اند.",
    ),
    "gastroenterology": (
        "Owns Child-Pugh and MELD together with hepatology. The split is that hepatology "
        "handles the transplant-facing questions.",
        "Child-Pugh و MELD را همراه با کبد دارد. تفکیک این است که هپاتولوژی پرسش‌های رو "
        "به پیوند را می‌گیرد.",
    ),
    "psychiatry": (
        "QTc matters here because so many psychotropics prolong it. The safety layer "
        "escalates self-harm regardless of which specialty the question routes to.",
        "QTc اینجا مهم است چون بسیاری از داروهای اعصاب آن را طولانی می‌کنند. لایهٔ ایمنی "
        "خودآسیبی را مستقل از تخصص مسیر هشدار می‌دهد.",
    ),
    "obstetrics": (
        "APGAR, pre-eclampsia thresholds and the pregnancy flags the safety layer sets. "
        "Every drug question mentioning pregnancy carries a pregnancy flag.",
        "APGAR، آستانه‌های پره‌اکلامپسی و پرچم‌های بارداری که لایهٔ ایمنی می‌گذارد. هر "
        "پرسش دارویی که بارداری را ذکر کند پرچم بارداری دارد.",
    ),
    "neurology": (
        "Owns the stroke pathway. A focal deficit escalates before any specialty question "
        "is answered — the red flag outranks the routing.",
        "صاحب مسیر سکته است. نقص کانونی پیش از پاسخ به هر پرسش تخصصی هشدار می‌دهد — "
        "علامت خطر از مسیریابی جلوتر است.",
    ),
    "pediatrics": (
        "Weight-based dosing and the newborn instruments. APGAR lives here with "
        "obstetrics.",
        "دوز بر پایهٔ وزن و ابزارهای نوزاد. APGAR اینجا همراه با مامایی است.",
    ),
    "neonatology": (
        "The 1- and 5-minute APGAR framing, and nothing beyond it: neonatal "
        "resuscitation has its own algorithm and this system does not implement it.",
        "چارچوب APGAR دقیقهٔ ۱ و ۵، و نه بیشتر: احیای نوزاد الگوریتم خودش را دارد و این "
        "سامانه آن را پیاده‌سازی نمی‌کند.",
    ),
    "urology": (
        "Renal colic, stones and the obstructive picture. A 6 mm stone question routes "
        "here rather than to nephrology, which is about parenchymal function.",
        "کولیک کلیوی، سنگ و تصویر انسدادی. پرسش سنگ ۶ میلی‌متری اینجا می‌نشیند نه "
        "نفرولوژی، که دربارهٔ عملکرد پارانشیم است.",
    ),
    "diabetology": (
        "SGLT2 and GLP-1 questions route here when the question is glycaemic; when the "
        "question is heart failure, cardiology wins because the indication is "
        "cardiovascular.",
        "پرسش‌های SGLT2 و GLP-1 وقتی قندی باشند اینجا می‌نشینند؛ وقتی پرسش نارسایی قلب "
        "باشد، قلب برنده است چون اندیکاسیون قلبی‌عروقی است.",
    ),
    "dermatology": (
        "Framework-level: the corpus has less dermatology than the specialty deserves, "
        "and the maturity tier says so rather than implying parity.",
        "در سطح چارچوب: پیکره پوست کمتر از آنچه این تخصص سزاوار است دارد، و ردهٔ بلوغ "
        "همین را می‌گوید نه برابری را.",
    ),
    "ophthalmology": (
        "Sudden vision loss is a red flag routed through the safety layer, not an "
        "ophthalmology question.",
        "از دست دادن ناگهانی بینایی یک علامت خطر است که از لایهٔ ایمنی می‌گذرد، نه یک "
        "پرسش چشم‌پزشکی.",
    ),
    "orthopedics": (
        "Fracture and joint questions at framework level. The MSK keywords were narrowed "
        "after 'joint' matched too broadly.",
        "پرسش‌های شکستگی و مفصل در سطح چارچوب. کلیدواژه‌های MSK پس از آنکه «joint» بیش "
        "از حد مطابقت کرد محدود شد.",
    ),
    "pathology": (
        "Lab interpretation and the reference-range caveat. Every laboratory answer says "
        "the range is method-dependent.",
        "تفسیر آزمایش و هشدار بازهٔ مرجع. هر پاسخ آزمایشگاهی می‌گوید بازه وابسته به روش "
        "است.",
    ),
    "radiation-oncology": (
        "Framework-level. Toxicity questions route to the organ specialty that manages "
        "the toxicity, which is usually not oncology.",
        "در سطح چارچوب. پرسش‌های سمیت به تخصص عضوی که سمیت را مدیریت می‌کند می‌روند، که "
        "معمولاً انکولوژی نیست.",
    ),
    "surgical-oncology": (
        "Framework-level. The system does not plan surgery; it answers about evidence "
        "for an approach.",
        "در سطح چارچوب. سامانه جراحی برنامه‌ریزی نمی‌کند؛ دربارهٔ شواهد یک رویکرد پاسخ "
        "می‌دهد.",
    ),
    "cardiovascular-surgery": (
        "Framework-level, and deliberately separate from interventional cardiology so a "
        "valve question does not get a stent answer.",
        "در سطح چارچوب، و به‌عمد جدا از قلب مداخله‌ای تا پرسش دریچه پاسخ استنت نگیرد.",
    ),
    "neurosurgery": (
        "Framework-level. Thunderclap headache escalates through safety before any "
        "neurosurgical framing.",
        "در سطح چارچوب. سردرد رعدآسا پیش از هر چارچوب جراحی اعصاب از ایمنی هشدار "
        "می‌گیرد.",
    ),
    "anesthesiology": (
        "Framework-level: airway and peri-operative risk. Anaphylaxis escalates through "
        "safety first.",
        "در سطح چارچوب: راه هوایی و خطر حین عمل. آنافیلاکسی ابتدا از ایمنی هشدار "
        "می‌گیرد.",
    ),
    "hepatology": (
        "Child-Pugh and MELD, with the transplant-facing framing. The two scores measure "
        "different horizons and the result says which.",
        "Child-Pugh و MELD با چارچوب رو به پیوند. دو ابزار افق‌های متفاوتی می‌سنجند و "
        "نتیجه می‌گوید کدام.",
    ),
    "rheumatology": (
        "Framework-level, with methotrexate and the interaction tools in reach.",
        "در سطح چارچوب، با متوترکسات و ابزارهای تداخل در دسترس.",
    ),
    "rehabilitation": (
        "Framework-level. Functional questions are answered from the corpus with the "
        "usual citation requirement.",
        "در سطح چارچوب. پرسش‌های عملکردی از پیکره با همان الزام استناد پاسخ داده "
        "می‌شوند.",
    ),
    "immunology": (
        "Framework-level, adjacent to allergy and infectious disease. The three split by "
        "whether the question is about deficiency, hypersensitivity or infection.",
        "در سطح چارچوب، در کنار آلرژی و عفونی. تفکیک بر اساس این است که پرسش دربارهٔ "
        "نقص، حساسیت مفرط یا عفونت باشد.",
    ),
    "allergy": (
        "Framework-level, and the specialty that anaphylaxis escalates past rather than "
        "through: the emergency action fires first.",
        "در سطح چارچوب، و تخصصی که آنافیلاکسی از کنارش می‌گذرد نه از درونش: اقدام "
        "اورژانسی اول اجرا می‌شود.",
    ),
    "ent": (
        "Keywords were narrowed from 'ear' to 'ear pain', 'earache' and 'hearing loss' "
        "after 'ear' matched inside 'warr' and sent a warfarin question here.",
        "کلیدواژه‌ها از «ear» به «ear pain»، «earache» و «hearing loss» محدود شد پس از "
        "آنکه «ear» داخل «warr» مطابقت کرد و پرسش وارفارین را اینجا فرستاد.",
    ),
    "gynecology": (
        "Framework-level, adjacent to obstetrics. Pregnancy flags are set by the safety "
        "layer, not by this specialty.",
        "در سطح چارچوب، در کنار مامایی. پرچم‌های بارداری را لایهٔ ایمنی می‌گذارد، نه این "
        "تخصص.",
    ),
    "reproductive-medicine": (
        "Framework-level. Fertility-drug questions route here; the interaction tools are "
        "shared with pharmacology.",
        "در سطح چارچوب. پرسش‌های داروی باروری اینجا می‌نشینند؛ ابزارهای تداخل با "
        "داروشناسی مشترک‌اند.",
    ),
    "nuclear-medicine": (
        "Framework-level. Imaging-diagnosis is explicitly unavailable, so a nuclear "
        "imaging question gets an answer about evidence, not an image read.",
        "در سطح چارچوب. تشخیص تصویری صریحاً در دسترس نیست، پس پرسش تصویربرداری هسته‌ای "
        "پاسخی دربارهٔ شواهد می‌گیرد نه خوانش تصویر.",
    ),
    "toxicology": (
        "Owns the osmolal gap and the toxin differential. Poisoning questions get the "
        "calculation and the evidence, never a dose recommendation.",
        "صاحب گپ اسمولال و تشخیص افتراقی سموم است. پرسش‌های مسمومیت محاسبه و شواهد "
        "می‌گیرند، هرگز توصیهٔ دوز نه.",
    ),
    "clinical-genetics": (
        "Framework-level. The system does not interpret a variant; it reports what the "
        "literature says about one.",
        "در سطح چارچوب. سامانه واریانت را تفسیر نمی‌کند؛ آنچه متون دربارهٔ آن می‌گویند "
        "را گزارش می‌دهد.",
    ),
    "pain-medicine": (
        "Framework-level, with QTc in reach because many analgesics prolong it.",
        "در سطح چارچوب، با QTc در دسترس چون بسیاری از مسکن‌ها آن را طولانی می‌کنند.",
    ),
    "oral-medicine": (
        "Framework-level. Oral lesions with systemic features route to the specialty that "
        "owns the systemic disease.",
        "در سطح چارچوب. ضایعات دهانی با تظاهرات سیستمیک به تخصصی می‌روند که بیماری "
        "سیستمیک را دارد.",
    ),
    "psychology": (
        "Framework-level, and explicitly not a suicide-risk assessor: the safety layer "
        "escalates self-harm to a clinician and says the system does not assess risk.",
        "در سطح چارچوب، و صریحاً ارزیاب خطر خودکشی نیست: لایهٔ ایمنی خودآسیبی را به پزشک "
        "هشدار می‌دهد و می‌گوید سامانه خطر را ارزیابی نمی‌کند.",
    ),
}
