/**
 * Per-structure atlas data: what each part of the heart IS, in the depth a
 * printed atlas gives it — but only the parts a model can honestly show.
 *
 * WHY THIS FILE EXISTS
 * --------------------
 * The scene could already be clicked, but a click told you a structure's name
 * and one sentence. An atlas entry needs rather more than that: the parts it is
 * made of, what it is continuous with, its dimensions, and — the part most
 * digital atlases skip — what will be wrong with the 3D model you are looking
 * at, because a drawing of the heart is always a simplification of one.
 *
 * The `sections` array is the spine. Each entry is a paragraph a reader would
 * find under its own heading in Gray's or Netter's, written for this model and
 * therefore able to point at the geometry on screen rather than at a cadaver.
 *
 * NUMBERS
 * -------
 * Dimensions are adult values with the range that matters clinically, not
 * averages of convenience. Where a number decides a decision — an aortic
 * annulus of 2.0 cm deciding between a 23 mm and a 26 mm valve — that is the
 * number given.
 *
 * The `limitation` field is mandatory. Every entry has one, because a model
 * that claims completeness it does not have teaches wrong anatomy with extra
 * confidence.
 */

export type AtlasSection = { heading_en: string; heading_fa: string; body_en: string; body_fa: string };

export type AtlasEntry = {
  /** Structure id, matching HeartModel's STRUCTURES. */
  id: string;
  name_en: string;
  name_fa: string;
  /** One line: what it is, for the list. */
  summary_en: string;
  summary_fa: string;
  /** What to look for on the model, in order. */
  parts: { en: string; fa: string }[];
  /** What it is continuous with — an atlas is a map of connections. */
  continuous_with: string[];
  /** Adult dimensions. */
  dimensions: { label_en: string; label_fa: string; value: string }[];
  sections: AtlasSection[];
  /** What the model gets wrong or omits. Never empty. */
  limitation: { en: string; fa: string };
  /** Clinical facts that follow from the anatomy above. */
  clinical: { en: string; fa: string }[];
};

const S = (
  he: string, hf: string, be: string, bf: string,
): AtlasSection => ({ heading_en: he, heading_fa: hf, body_en: be, body_fa: bf });

const P = (en: string, fa: string) => ({ en, fa });

/** The dimension row helper. */
const D = (le: string, lf: string, v: string) => ({ label_en: le, label_fa: lf, value: v });

export const ATLAS: Record<string, AtlasEntry> = {
  /* ==================================================================== */
  lv: {
    id: "lv",
    name_en: "Left ventricle",
    name_fa: "بطن چپ",
    summary_en: "The thick-walled, cone-shaped chamber that forms the apex and drives the systemic circulation.",
    summary_fa: "حفرهٔ ضخیم‌دیوار و مخروطی‌شکل که نوک قلب را می‌سازد و گردش سیستمیک را می‌راند.",
    parts: [
      P("Free wall: anterior, lateral, and inferoposterior segments.", "دیوارهٔ آزاد: بخش‌های قدامی، لترال و تحتانی-خلفی."),
      P("Interventricular septum, its anterior two-thirds.", "سپتوم بین‌بطنی، دو سوم قدامی آن."),
      P("Two papillary muscles — anterolateral and posteromedial — each giving chordae to both mitral leaflets.", "دو عضلهٔ پاپیلری — انترولترال و پوسترومدیال — که هر کدام کوردا به هر دو برگچهٔ میترال می‌دهد."),
      P("Trabeculae carneae, coarser than the right ventricle's, except at the smooth outflow septum.", "ترابکولای کارنه‌آ، درشت‌تر از بطن راست، به‌جز سپتوم صاف خروجی."),
    ],
    continuous_with: ["la", "aorta", "rv", "mitral", "papillary"],
    dimensions: [
      D("Wall thickness, diastole", "ضخامت دیواره در دیاستول", "6–10 mm"),
      D("Cavity, end-diastole", "حفره در پایان دیاستول", "~4.5 cm (long axis)"),
      D("Cavity volume, end-diastole", "حجم پایان دیاستول", "110–130 mL"),
      D("Ejection fraction", "کسر جهشی", "≥ 55 %"),
    ],
    sections: [
      S(
        "Shape and why it is a cone",
        "شکل و دلیل مخروطی بودن",
        "The LV is a truncated cone with a rounded apex and an elliptical cross-section. The cone is not decorative: the helical fibres of the wall rotate about the long axis during systole, so the chamber shortens, narrows AND twists. That wringing motion is why ejection fraction survives when the ventricle dilates — up to a point — and why a ventricle that becomes spherical loses it. Sphericity is measured, not described loosely: the sphericity index is the short:long axis ratio, normally below 0.5, and it rises as remodelling proceeds.",
        "بطن چپ یک مخروط ناقص با نوک گرد و مقطع بیضوی است. مخروط تزئینی نیست: رشته‌های مارپیچ دیواره در سیستول حول محور طولی می‌چرخند، پس حفره کوتاه می‌شود، باریک می‌شود و می‌پیچد. همین حرکت فشردنی است که باعث می‌شود کسر جهشی تا حدی در گشادی حفظ شود — و دلیل اینکه بطن کروی‌شده آن را از دست می‌دهد. کروی‌شدن اندازه‌گیری می‌شود: شاخص کروی‌بودن نسبت محور کوتاه به بلند است، به‌طور طبیعی کمتر از ۰٫۵، و با رمدلینگ بالا می‌رود.",
      ),
      S(
        "The wall, in three layers",
        "دیواره، در سه لایه",
        "Endocardium, myocardium, epicardium. The myocardium is not a uniform sheet: fibres run obliquely in the subendocardium, circumferentially in the mid-wall, and obliquely the other way subepicardially. This is why a subendocardial infarct loses contraction before a transmural one loses wall motion entirely, and why the subendocardium — the last territory any coronary supplies — infarcts first when a coronary narrows.",
        "اندوکارد، میوکارد، اپی‌کارد. میوکارد یک ورقهٔ یکنواخت نیست: رشته‌ها در زیراندوکارد مایل، در میانی‌دیوار محیطی و در زیراپی‌کارد مایل در جهت مخالف می‌روند. به همین دلیل انفارکت زیراندوکاردی پیش از انفارکت ترانس‌مورال قدرت انقباض را از دست می‌دهد، و چرا زیراندوکارد — آخرین قلمرویی که هر کرونر خون‌رسانی می‌کند — اولین جای انفارکت است.",
      ),
      S(
        "Where it meets the other chambers",
        "جایی که با حفره‌های دیگر روبه‌رو می‌شود",
        "The LV has no direct connection to the RV except through the septum; no direct connection to the atria except through the mitral valve; no direct connection to the great vessels except through the aortic valve. Every tract between it and another chamber passes through a valve, and that is the fact a model must not blur — a colour boundary drawn between ventricles does not exist in life.",
        "بطن چپ به‌جز از طریق سپتوم هیچ اتصال مستقیمی با بطن راست ندارد؛ به‌جز از طریق دریچهٔ میترال به دهلیزها ندارد؛ و به‌جز از طریق دریچهٔ آئورت به عروق بزرگ ندارد. هر مسیری بین آن و حفرهٔ دیگر از یک دریچه می‌گذرد، و این چیزی است که مدل نباید تار کند — مرز رنگی که بین دو بطن کشیده شود در بدن وجود ندارد.",
      ),
    ],
    limitation: {
      en: "The cavity is a swept radius, so the trabeculae are absent and the wall has no helical fibre detail. The papillary muscles are placed anatomically but are not attached to the wall as smoothly as they are in life.",
      fa: "حفره با شعاع جاروب‌شده ساخته می‌شود، پس ترابکولاها غایب‌اند و دیواره جزئیات رشته‌های مارپیچی ندارد. عضلات پاپیلری آناتومیک قرار داده شده‌اند اما به‌نرمی بدن به دیواره نمی‌چسبند.",
    },
    clinical: [
      P("Anterior MI, and why it is the most lethal: the proximal LAD supplies roughly 40 % of the left ventricular mass.", "سکتهٔ قلبی قدامی و دلیل کشنده‌تر بودنش: LAD پروگزیمال حدود ۴۰٪ تودهٔ بطن چپ را خون‌رسانی می‌کند."),
      P("The LV is the chamber that defines heart failure with reduced ejection fraction; the RV can fail without causing pulmonary oedema.", "بطن چپ حفره‌ای است که نارسایی قلبی با کسر جهشی کاهش‌یافته را تعریف می‌کند؛ بطن راست می‌تواند نارسا شود بی‌آنکه ادم ریه بدهد."),
    ],
  },

  /* ==================================================================== */
  rv: {
    id: "rv",
    name_en: "Right ventricle",
    name_fa: "بطن راست",
    summary_en: "A thin-walled crescent wrapped around the anterior left ventricle; a volume pump, not a pressure pump.",
    summary_fa: "هلالی نازک‌دیوار که دور سطح قدامی بطن چپ پیچیده؛ یک تلمبهٔ حجمی، نه فشاری.",
    parts: [
      P("Three bands: the inlet (tricuspid to the apex), the trabeculated apical body, and the smooth infundibulum (conus arteriosus) leading to the pulmonary valve.", "سه نوار: ورودی (از تریکوسپید به نوک)، تنهٔ ترابکوله‌شدهٔ نوکی، و اینفاندیبولوم صاف (کونوس آرتریوزوس) که به دریچهٔ ریوی می‌رسد."),
      P("The crista supraventricularis, the muscular ridge separating inlet from outlet — the reason the RV's inflow and outflow are not in line.", "کریستا سوپراونتریکولاریس، برجستگی عضلانی جداکنندهٔ ورودی از خروجی — دلیل اینکه ورودی و خروجی بطن راست هم‌راستا نیستند."),
      P("Moderator band, carrying the right bundle branch, spanning the cavity near the apex.", "نوار مدراتور که شاخهٔ راست دسته را حمل می‌کند و نزدیک نوک در عرض حفره کشیده شده."),
      P("Coarse trabeculae — coarser than the LV's — so the wall looks spongy in section.", "ترابکولای درشت — درشت‌تر از بطن چپ — پس دیواره در برش اسفنجی به نظر می‌رسد."),
    ],
    continuous_with: ["ra", "pa", "tricuspid", "pulmonary", "lv"],
    dimensions: [
      D("Free wall thickness", "ضخامت دیوارهٔ آزاد", "3–5 mm"),
      D("Ratio to LV wall", "نسبت به دیوارهٔ بطن چپ", "≈ 1:3"),
      D("Cavity, end-diastole", "حفره در پایان دیاستول", "larger than the LV in short axis"),
      D("Ejection fraction", "کسر جهشی", "≥ 45 %"),
    ],
    sections: [
      S(
        "Why the shapes differ",
        "دلیل تفاوت شکل‌ها",
        "The RV is a crescent in cross-section because the LV bulges into it: the interventricular septum is convex toward the RV cavity. That is why the RV is described as wrapping the LV rather than sitting beside it, and why a pressure-loaded RV — pulmonary hypertension, pulmonary stenosis — becomes D-shaped in short axis as the septum flattens. A model that draws two circles side by side has already lost the diagnosis.",
        "بطن راست در مقطع هلالی است چون بطن چپ به داخل آن برجسته می‌شود: سپتوم بین‌بطنی به سمت حفرهٔ راست محدب است. به همین دلیل گفته می‌شود بطن راست دور بطن چپ می‌پیچد نه کنار آن، و چرا بطن راستِ تحت فشار — پرفشاری ریوی، تنگی ریوی — در مقطع کوتاه D-شکل می‌شود وقتی سپتوم صاف می‌شود. مدلی که دو دایره کنار هم می‌کشد، تشخیص را از پیش از دست داده است.",
      ),
      S(
        "Inflow and outflow are not in line",
        "ورودی و خروجی هم‌راستا نیستند",
        "Blood enters the RV from the right atrium near the crux and leaves at the infundibulum, which is superior and to the left of the inlet and is separated from it by the crista supraventricularis. This U-turn is why the RV outflow tract is the last place to be activated electrically and why it is a common site of arrhythmia in repaired congenital heart disease.",
        "خون از دهلیز راست نزدیک کروکس وارد بطن راست می‌شود و از اینفاندیبولوم خارج می‌شود که بالاتر و چپ‌تر از ورودی است و کریستا آن را جدا می‌کند. همین چرخش U است که باعث می‌شود راه خروجی بطن راست آخرین جای فعال‌سازی الکتریکی باشد و در بیماری مادرزادی ترمیم‌شده محل شایعی برای آریتمی باشد.",
      ),
      S(
        "Its blood supply",
        "خون‌رسانی آن",
        "The RV free wall is supplied by acute marginal branches of the right coronary artery. It has better collateral flow from the septal perforators than the LV, which is why RV infarction is usually tolerated better — but an RV infarct presents with hypotension, raised JVP and clear lungs, a combination that is easily mistaken for tamponade.",
        "دیوارهٔ آزاد بطن راست از شاخه‌های مارژینال حاد شریان کرونر راست خون‌رسانی می‌شود. جریان کولترال آن از سوراخ‌های سپتومی بهتر از بطن چپ است، به همین دلیل انفارکت بطن راست معمولاً بهتر تحمل می‌شود — اما با افت فشار، JVP بالا و ریه‌های صاف ظاهر می‌شود، ترکیبی که با تامپوناد اشتباه می‌شود.",
      ),
    ],
    limitation: {
      en: "The RV cavity here is a crescent swept from a single radius, so the crista supraventricularis, the infundibulum and the moderator band are not represented. The coarseness of its trabeculae is described but not modelled.",
      fa: "حفرهٔ بطن راست اینجا هلالی است که از یک شعاع جاروب شده، پس کریستا سوپراونتریکولاریس، اینفاندیبولوم و نوار مدراتور بازنمایی نشده‌اند. درشتی ترابکولاها توصیف می‌شود اما مدل نمی‌شود.",
    },
    clinical: [
      P("RV infarction: ST elevation in V1–V4 with right-sided leads, treated with volume — nitrates can precipitate collapse.", "انفارکت بطن راست: بالا رفتن ST در V1–V4 با لیدهای راست، درمان با حجم — نیترات می‌تواند باعث فروپاشی شود."),
      P("The RV tolerates volume overload (ASD, tricuspid regurgitation) far better than pressure overload (pulmonary hypertension).", "بطن راست اضافه‌بار حجمی (ASD، نارسایی تریکوسپید) را بسیار بهتر از اضافه‌بار فشاری (پرفشاری ریوی) تحمل می‌کند."),
    ],
  },

  /* ==================================================================== */
  la: {
    id: "la",
    name_en: "Left atrium",
    name_fa: "دهلیز چپ",
    summary_en: "A thin-walled posterior reservoir receiving four pulmonary veins; the chamber where atrial fibrillation lives.",
    summary_fa: "مخزن نازک‌دیوار خلفی که چهار ورید ریوی را دریافت می‌کند؛ حفره‌ای که فیبریلاسیون دهلیزی در آن زندگی می‌کند.",
    parts: [
      P("Body, with a smooth posterior wall where the pulmonary veins enter.", "تنه با دیوارهٔ صاف خلفی که وریدهای ریوی در آن وارد می‌شوند."),
      P("Auricle — the ear-shaped appendage, trabeculated and the site of most thrombus in AF.", "دهلیزک — زائدهٔ گوش‌شکل، ترابکوله، و محل بیشتر ترومبوس در AF."),
      P("Four pulmonary vein ostia: two right, two left, with a common left trunk in ~25 % of people.", "چهار دهانهٔ ورید ریوی: دو راست، دو چپ، با تنهٔ مشترک چپ در ~۲۵٪ افراد."),
      P("Oval fossa and the septum primum, on the septal wall it shares with the RA.", "فوسا اووالیس و سپتوم پریموم، روی دیوارهٔ سپتومی که با دهلیز راست مشترک است."),
    ],
    continuous_with: ["lv", "mitral", "rv"],
    dimensions: [
      D("Wall thickness", "ضخامت دیواره", "2–3 mm"),
      D("Volume index", "شاخص حجم", "< 34 mL/m² (normal)"),
      D("Size at the mitral annulus", "اندازه در حلقهٔ میترال", "3.0–4.0 cm"),
    ],
    sections: [
      S(
        "A reservoir, a conduit, and a pump",
        "مخزن، مجرا و تلمبه",
        "The LA has three phases that are measured separately on echo: reservoir (filling during ventricular systole), conduit (passing blood to the LV in early diastole) and booster (contracting in late diastole). The booster contributes perhaps 20 % of LV filling normally and much more when the LV is stiff — which is why losing atrial systole in AF is tolerated badly in HFpEF and hardly at all in aortic stenosis.",
        "دهلیز چپ سه فاز دارد که روی اکو جداگانه اندازه‌گیری می‌شوند: مخزن (پرشدن در سیستول بطن)، مجرا (عبور خون به بطن چپ در دیاستول زودرس) و تقویت‌کننده (انقباض در دیاستول دیررس). تقویت‌کننده به‌طور طبیعی شاید ۲۰٪ پرشدن بطن را تأمین می‌کند و وقتی بطن سفت است بسیار بیشتر — به همین دلیل از دست دادن سیستول دهلیزی در AF در HFpEF بد تحمل می‌شود و در تنگی آئورت تقریباً اصلاً.",
      ),
      S(
        "Why the pulmonary veins matter",
        "چرا وریدهای ریوی مهم‌اند",
        "The muscle sleeves that extend from the LA onto the pulmonary veins are the commonest source of the triggers that start atrial fibrillation. That single anatomical fact is the whole rationale for pulmonary vein isolation: the ablation does not treat the atrium, it electrically disconnects the sleeves. A model that draws the veins as four plain tubes misses the only part that is being ablated.",
        "غلاف‌های عضلانی که از دهلیز چپ روی وریدهای ریوی امتداد می‌یابند شایع‌ترین منبع محرک‌های آغاز AF هستند. همین یک واقعیت آناتومیک کل منطق ایزولاسیون ورید ریوی است: ابلیشن دهلیز را درمان نمی‌کند، غلاف‌ها را الکتریکی قطع می‌کند. مدلی که وریدها را چهار لولهٔ ساده بکشد، تنها بخشی را که ابلیت می‌شود از دست می‌دهد.",
      ),
      S(
        "The auricle, and stroke",
        "دهلیزک و سکته",
        "The left atrial appendage is a blind-ended, trabeculated pouch. Blood stagnates in it during AF, and over 90 % of cardioembolic thrombi in non-valvular AF originate there. This is why appendage occlusion devices exist and why the appendage is not a vestigial structure to be drawn as a blob.",
        "زائدهٔ دهلیز چپ یک کیسهٔ کور و ترابکوله است. در AF خون در آن راکد می‌شود و بیش از ۹۰٪ ترومب‌های کاردیوامبولیک در AF غیردریچه‌ای از آنجا منشأ می‌گیرند. به همین دلیل دستگاه‌های انسداد زائده وجود دارند و زائده ساختاری وستیجیال نیست که به‌صورت یک توده کشیده شود.",
      ),
    ],
    limitation: {
      en: "The atrium is a lathe-turned dome with a separate appendage; its posterior wall is smooth. The pulmonary vein sleeves — the muscular tissue that makes ablation work — are not modelled at all.",
      fa: "دهلیز گنبدی چرخشی با زائدهٔ جداست؛ دیوارهٔ خلفی آن صاف است. غلاف‌های عضلانی ورید ریوی — همان بافتی که ابلیشن را ممکن می‌کند — اصلاً مدل نشده‌اند.",
    },
    clinical: [
      P("Left atrial size predicts AF recurrence after cardioversion and after ablation.", "اندازهٔ دهلیز چپ عود AF را پس از کاردیوورژن و پس از ابلیشن پیش‌بینی می‌کند."),
      P("In mitral stenosis the LA dilates first; thrombus and AF follow.", "در تنگی میترال، دهلیز چپ اولین جای گشاد شدن است؛ ترومبوس و AF به دنبال می‌آیند."),
    ],
  },

  /* ==================================================================== */
  ra: {
    id: "ra",
    name_en: "Right atrium",
    name_fa: "دهلیز راست",
    summary_en: "Receives the two venae cavae and the coronary sinus; contains the SA node and most of the conduction system's upper half.",
    summary_fa: "دو ورید اجوف و سینوس کرونر را دریافت می‌کند؛ گره SA و بیشتر نیمهٔ بالایی سیستم هدایت را در خود دارد.",
    parts: [
      P("Smooth sinus venarum, receiving the SVC, IVC and coronary sinus.", "سینوس وناروم صاف که SVC، IVC و سینوس کرونر را دریافت می‌کند."),
      P("Rough pectinate anterior wall and the right auricle.", "دیوارهٔ قدامی شانه‌ایِ درشت و دهلیزک راست."),
      P("Crista terminalis — the ridge between the two, and the landmark the SA node sits at the top of.", "کریستا ترمینالیس — برجستگی بین آن دو، و نشانه‌ای که گره SA در بالای آن قرار دارد."),
      P("Oval fossa on the septal wall, and the triangle of Koch between the coronary sinus and the tricuspid annulus.", "فوسا اووالیس روی دیوارهٔ سپتومی، و مثلث کخ بین سینوس کرونر و حلقهٔ تریکوسپید."),
      P("Eustachian and Thebesian valves guarding the IVC and coronary sinus ostia.", "دریچه‌های اوستاکی و تبسیوس که دهانهٔ IVC و سینوس کرونر را می‌پوشانند."),
    ],
    continuous_with: ["rv", "tricuspid", "sanode", "coronary-sinus"],
    dimensions: [
      D("Wall thickness", "ضخامت دیواره", "2–3 mm"),
      D("Cross-section", "سطح مقطع", "2 × 2 cm (roughly square)"),
      D("SVC diameter", "قطر SVC", "~2 cm"),
    ],
    sections: [
      S(
        "The two textures",
        "دو بافت درون یک دهلیز",
        "The RA is two walls in one chamber: the smooth sinus venarum where systemic venous blood arrives, and the muscular pectinate portion derived from the true atrium, separated by the crista terminalis. Embryologically the smooth part comes from the sinus venosus and the rough part from the primitive atrium; the line between them is the crista, and the SA node sits at its upper end.",
        "دهلیز راست دو دیواره در یک حفره است: سینوس وناروم صاف که خون وریدی سیستمیک وارد آن می‌شود، و بخش پکتیناتهٔ عضلانی که از دهلیز حقیقی منشأ می‌گیرد، جدا شده با کریستا ترمینالیس. جنین‌شناختی، بخش صاف از سینوس ونوزوس و بخش درشت از دهلیز اولیه می‌آید؛ خط بین آن‌ها کریستاست و گره SA در انتهای بالایی آن قرار دارد.",
      ),
      S(
        "The triangle of Koch",
        "مثلث کخ و مسیر گره دهلیزی-بطنی",
        "Bounded by the coronary sinus ostium posteriorly, the tendon of Todaro, and the septal leaflet of the tricuspid valve anteriorly. The AV node sits at its apex. Every anatomical landmark here is used in electrophysiology: this triangle is where slow-pathway ablation for AVNRT is performed, and where the fast pathway is avoided.",
        "محدود به دهانهٔ سینوس کرونر در خلف، تاندون تودارو، و برگچهٔ سپتومی تریکوسپید در قدام. گره AV در رأس آن قرار دارد. هر نشانهٔ آناتومیک اینجا در الکتروفیزیولوژی استفاده می‌شود: این مثلث محل ابلیشن مسیر کند در AVNRT است و جایی که از مسیر سریع پرهیز می‌شود.",
      ),
      S(
        "The caval junctions",
        "محل اتصال اجوف‌ها",
        "The SVC enters at the superior end without a valve of consequence; the IVC enters at the floor through the Eustachian valve, which is prominent in the fetus where it directs blood toward the oval fossa. In the adult it is usually a thin remnant — but a Chiari network, a filigree variant of it, is a common incidental finding and can catch a catheter.",
        "SVC در انتهای بالا و بدون دریچهٔ مؤثری وارد می‌شود؛ IVC در کف و از طریق دریچهٔ اوستاکی وارد می‌شود که در جنین برجسته است و خون را به سمت فوسا اووالیس می‌راند. در بالغ معمولاً بقایای نازکی است — اما شبکهٔ کیاری، واریانتی توری‌شکل از آن، یافته‌ٔ شایع اتفاقی است و می‌تواند کاتتر را بگیرد.",
      ),
    ],
    limitation: {
      en: "The RA here is a lathe-turned dome: the crista terminalis, pectinate muscles, oval fossa and the triangle of Koch are not represented as geometry. The vena cavae are plain cylinders.",
      fa: "دهلیز راست اینجا گنبدی چرخشی است: کریستا ترمینالیس، عضلات شانه‌ای، فوسا اووالیس و مثلث کخ به‌صورت هندسه بازنمایی نشده‌اند. وریدهای اجوف استوانه‌های ساده‌اند.",
    },
    clinical: [
      P("The RA is the entry point for central lines; its landmarks decide catheter position.", "دهلیز راست نقطهٔ ورود خطوط مرکزی است؛ نشانه‌های آن موقعیت کاتتر را تعیین می‌کنند."),
      P("Dilated RA with a small ventricle suggests tricuspid regurgitation or atrial septal defect rather than ventricular failure.", "دهلیز راست گشاد با بطن کوچک به نارسایی تریکوسپید یا نقص دیوارهٔ بین‌دهلیزی اشاره می‌کند، نه نارسایی بطن."),
    ],
  },

  /* ==================================================================== */
  aorta: {
    id: "aorta",
    name_en: "Aorta",
    name_fa: "آئورت",
    summary_en: "Root, ascending, arch and descending: one vessel with three named segments, each with its own branches and pathology.",
    summary_fa: "ریشه، صعودی، قوس و نزولی: یک رگ با سه بخش نام‌دار که هر کدام شاخه‌ها و آسیب‌شناسی خودش را دارد.",
    parts: [
      P("Aortic root, with three sinuses of Valsalva; the left and right sinuses give rise to the coronary arteries, the posterior one does not.", "ریشهٔ آئورت با سه سینوس والساوا؛ سینوس‌های چپ و راست شریان‌های کرونر را می‌دهند، سینوس خلفی نمی‌دهد."),
      P("Ascending aorta, intrapericardial, ~5 cm long.", "آئورت صعودی، داخل پریکارد، حدود ۵ سانتی‌متر."),
      P("Arch, giving the brachiocephalic trunk, left common carotid and left subclavian.", "قوس، با سه شاخه: تنهٔ براکیوسفالیک، کاروتید مشترک چپ و سابکلاوین چپ."),
      P("Descending thoracic aorta, in the posterior mediastinum, giving the intercostal arteries and ultimately the abdominal aorta.", "آئورت نزولی سینه‌ای، در مدیاستن خلفی، شاخه‌دهندهٔ شریان‌های بین‌دنده‌ای و در نهایت آئورت شکمی."),
    ],
    continuous_with: ["lv", "aortic"],
    dimensions: [
      D("Ascending aorta", "آئورت صعودی", "≤ 3.4 cm (M), ≤ 3.1 cm (F)"),
      D("Aortic root", "ریشهٔ آئورت", "2.7–3.7 cm"),
      D("Descending aorta", "آئورت نزولی", "≤ 2.5 cm"),
      D("Aortic annulus", "حلقهٔ آئورت", "1.9–2.5 cm"),
    ],
    sections: [
      S(
        "Three segments, three diseases",
        "سه بخش، سه بیماری",
        "Ascending: annuloaortic ectasia, bicuspid valve aortopathy, and the aortic root that dilates in Marfan syndrome — replacement is indicated at 5.0 cm, or 4.5 cm with a bicuspid valve. Arch: atherosclerotic aneurysm and dissection. Descending: dissection beyond the left subclavian and the overwhelmingly commonest site of aortic atheroma. A single tube labelled 'aorta' cannot carry any of that.",
        "صعودی: اکتازی آنولومتریک، آئورتوپاتی دریچهٔ دو لتی، و ریشه‌ای که در سندرم مارفان گشاد می‌شود — تعویض در ۵٫۰ سانتی‌متر یا ۴٫۵ با دریچهٔ دو لتی اندیکاسیون دارد. قوس: آنوریسم و دایسکشن آترواسکلروتیک. نزولی: دایسکشن پس از سابکلاوین چپ و شایع‌ترین محل آتروم آئورت. یک لولهٔ برچسب‌خوردهٔ «آئورت» هیچ‌یک از این‌ها را حمل نمی‌کند.",
      ),
      S(
        "The wall you cannot see, and why dissection happens",
        "دیواره‌ای که نمی‌بینید، و چرا دایسکشن رخ می‌دهد",
        "The intima, media and adventitia are three layers; the media is where the elastic lamellae live, and where cystic medial degeneration weakens the wall. A dissection is a tear in the intima that lets blood into the media, creating a false lumen. The model draws a surface — the actual fact of dissection is a split INSIDE the wall, which is one reason a surface-only rendering can teach the wrong picture.",
        "اینتیما، مدیا و ادوانتیشیا سه لایه‌اند؛ مدیا محل لامل‌های الاستیک و جایی که دژنراسیون کیستیک مدیا دیواره را ضعیف می‌کند. دایسکشن پارگی اینتیما است که خون را به مدیا می‌برد و لومن کاذب می‌سازد. مدل فقط سطح را می‌کشد — واقعیت دایسکشن شکافی درون دیواره است، و همین یکی از دلایلی است که رندر سطحی می‌تواند تصویر اشتباه بیاموزد.",
      ),
      S(
        "The sinuses and the coronaries",
        "سینوس‌ها و کرونرها",
        "The coronary ostia open from the left and right sinuses of Valsalva, just above the valve cusps. The sinuses are pockets: during systole they fill, and the right coronary is the more anterior. A dissection that reaches a coronary ostium causes an MI that is a complication of the dissection, not the cause of it — a distinction that changes the treatment entirely.",
        "دهانه‌های کرونر از سینوس‌های چپ و راست والساوا، درست بالای کاسپ‌های دریچه باز می‌شوند. سینوس‌ها جیب‌اند: در سیستول پر می‌شوند، و کرونر راست قدامی‌تر است. دایسکشنی که به دهانهٔ کرونر برسد، MI ایجاد می‌کند که عارضهٔ دایسکشن است نه علت آن — تمایزی که درمان را کاملاً عوض می‌کند.",
      ),
    ],
    limitation: {
      en: "The aorta is a tapered tube with no lumen, no intimal flap, no sinuses of Valsalva as pockets, and no visible three-layer wall. The three brachiocephalic branches are stubs.",
      fa: "آئورت لوله‌ای باریک‌شونده بدون لومن، بدون فلپ اینتیما، بدون سینوس والساوا به‌صورت جیب، و بدون دیوارهٔ سه‌لایهٔ دیدنی است. سه شاخهٔ براکیوسفالیک فقط پایه‌اند.",
    },
    clinical: [
      P("Aortic dissection: tearing chest pain radiating to the back, pulse deficit, and a widened mediastinum.", "دایسکشن آئورت: درد پاره‌کنندهٔ قفسهٔ سینه منتشر به پشت، نقص نبض و مدیاستن گشاد."),
      P("Bicuspid aortic valve carries aortopathy independently of the valve's haemodynamics.", "دریچهٔ آئورت دولتی مستقل از همویودینامیک دریچه، آئورتوپاتی دارد."),
    ],
  },

  /* ==================================================================== */
  pa: {
    id: "pa",
    name_en: "Pulmonary artery",
    name_fa: "شریان ریوی",
    summary_en: "The main pulmonary trunk and its two branches; the only artery carrying deoxygenated blood, and the site of embolic obstruction.",
    summary_fa: "تنهٔ اصلی شریان ریوی و دو شاخهٔ آن؛ تنها شریانی که خون بدون اکسیژن دارد، و محل انسداد آمبولیک.",
    parts: [
      P("Main pulmonary trunk, ~5 cm, arising from the pulmonary valve and passing anterolateral to the ascending aorta.", "تنهٔ اصلی، حدود ۵ سانتی‌متر، از دریچهٔ ریوی برخاسته و از جلو-کنار آئورت صعودی می‌گذرد."),
      P("Bifurcation at the level of the left main bronchus.", "دوشاخه‌شدن در سطح برونش اصلی چپ."),
      P("Right pulmonary artery, passing behind the ascending aorta and SVC.", "شریان ریوی راست که از پشت آئورت صعودی و SVC می‌گذرد."),
      P("Left pulmonary artery, passing anterior to the descending aorta.", "شریان ریوی چپ که از جلوی آئورت نزولی می‌گذرد."),
    ],
    continuous_with: ["rv", "pulmonary"],
    dimensions: [
      D("Trunk diameter", "قطر تنه", "≤ 2.9 cm"),
      D("Systolic pressure", "فشار سیستولیک", "15–30 mmHg"),
      D("Mean pressure", "فشار میانگین", "10–20 mmHg"),
    ],
    sections: [
      S(
        "The one artery that carries venous blood",
        "تنها شریانی که خون وریدی دارد",
        "Anatomy is defined by direction and histology, not by oxygen content: an artery carries blood away from the heart and has a thick muscular wall. The pulmonary artery does both and happens to carry deoxygenated blood. The model should not paint it blue because it is a vein — it paints it blue because the blood is.",
        "آناتومی با جهت و بافت تعریف می‌شود، نه با محتوای اکسیژن: شریان خون را از قلب دور می‌برد و دیوارهٔ عضلانی ضخیم دارد. شریان ریوی هر دو را دارد و اتفاقاً خون بدون اکسیژن حمل می‌کند. مدل نباید آن را آبی بکشد چون ورید است — آبی می‌کشد چون خونش آبی است.",
      ),
      S(
        "Why an embolus lodges here",
        "چرا آمبولی اینجا گیر می‌کند",
        "At the bifurcation the vessel divides and the cross-sectional area suddenly increases — a deceleration point. A thrombus that has travelled from a deep vein can go no further. Over 90 % of pulmonary emboli lodge in the main, right or left pulmonary artery or at the bifurcation, and a saddle embolus sits across the bifurcation itself.",
        "در دوشاخه، رگ تقسیم می‌شود و سطح مقطع ناگهان زیاد می‌شود — یک نقطهٔ کاهش سرعت. ترومبی که از ورید عمقی آمده نمی‌تواند جلوتر برود. بیش از ۹۰٪ آمبولی‌های ریوی در شریان ریوی اصلی، راست یا چپ یا در دوشاخه گیر می‌کنند، و آمبولی زینی روی خود دوشاخه می‌نشیند.",
      ),
      S(
        "Pulmonary hypertension remodels it",
        "پرفشاری ریوی آن را رمدل می‌کند",
        "Chronic pressure overload thickens the media, then the intima, and the vessel becomes less distensible — which is why pulmonary hypertension progresses once established and why an enlarged pulmonary trunk on CT (above 2.9 cm) in a patient with breathlessness suggests it.",
        "اضافه‌بار فشاری مزمن ابتدا مدیا و سپس اینتیما را ضخیم می‌کند و رگ کشش‌پذیری خود را از دست می‌دهد — به همین دلیل پرفشاری ریوی پس از استقرار پیشرفت می‌کند و چرا تنهٔ ریوی گشاد در CT (بالای ۲٫۹ سانتی‌متر) در بیمار با تنگی نفس آن را مطرح می‌کند.",
      ),
    ],
    limitation: {
      en: "The trunk and two branches are swept tubes. The bifurcation is drawn as a junction, not as the true branching of a vessel wall, and the pulmonary valve is a separate disc rather than a continuous part of the trunk.",
      fa: "تنه و دو شاخه لوله‌های جاروب‌شده‌اند. دوشاخه به‌صورت اتصال کشیده شده، نه شاخه‌شدن واقعی دیوارهٔ رگ، و دریچهٔ ریوی صفحه‌ای جداست نه بخشی پیوسته از تنه.",
    },
    clinical: [
      P("Massive PE causes obstructive shock — the RV fails against a suddenly blocked outflow.", "آمبولی وسیع شوک انسدادی می‌دهد — بطن راست در برابر خروجی ناگهان مسدود نارسا می‌شود."),
      P("A widened pulmonary trunk with clear lungs and a raised JVP suggests pulmonary hypertension, not heart failure.", "تنهٔ ریوی گشاد با ریهٔ صاف و JVP بالا به پرفشاری ریوی اشاره می‌کند، نه نارسایی قلب."),
    ],
  },

  /* ==================================================================== */
  mitral: {
    id: "mitral",
    name_en: "Mitral valve",
    name_fa: "دریچهٔ میترال",
    summary_en: "The bicuspid left atrioventricular valve. Two leaflets, an annulus, chordae and two papillary muscles — a whole apparatus, not a disc.",
    summary_fa: "دریچهٔ دهلیزی-بطنی چپ دو لتی. دو برگچه، حلقه، کوردا و دو عضلهٔ پاپیلری — یک دستگاه کامل، نه یک صفحه.",
    parts: [
      P("Anterior (aortic) leaflet — taller and narrower; the posterior leaflet is shorter and wider.", "برگچهٔ قدامی (آئورتی) — بلندتر و باریک‌تر؛ برگچهٔ خلفی کوتاه‌تر و پهن‌تر."),
      P("Annulus — saddle-shaped, not a flat circle, which is why a flat prosthetic ring changes its shape.", "حلقه — زین‌شکل است نه دایرهٔ صاف، و همین دلیل است که حلقهٔ مصنوعی صاف شکل آن را تغییر می‌دهد."),
      P("Chordae tendineae, in primary, secondary and tertiary orders, attached to both leaflets.", "کوردا تندینه‌آ، در درجات اول و دوم و سوم، متصل به هر دو برگچه."),
      P("Two papillary muscles, which prevent leaflet prolapse during systole.", "دو عضلهٔ پاپیلری که در سیستول از افتادگی برگچه‌ها جلوگیری می‌کنند."),
    ],
    continuous_with: ["la", "lv", "papillary"],
    dimensions: [
      D("Annular diameter", "قطر حلقه", "3.0–3.8 cm"),
      D("Orifice area", "سطح دهانه", "4–6 cm²"),
      D("Clinically severe stenosis", "تنگی شدید بالینی", "< 1.0 cm²"),
    ],
    sections: [
      S(
        "Two leaflets, and why the names are misleading",
        "دو برگچه، و چرا نام‌ها گمراه‌کننده‌اند",
        "The 'anterior' leaflet is not anterior in the body — it is anterior within the left ventricle, sitting against the aorta. This is why the valve is bicuspid but the commissures are anterolateral and posteromedial, and why a surgeon's view from the atrium looks nothing like a diagram.",
        "برگچهٔ «قدامی» در بدن قدامی نیست — در بطن چپ قدامی است و به آئورت چسبیده. به همین دلیل دریچه دو لتی است اما کمیشورها انترولترال و پوسترومدیال‌اند، و دید جراح از دهلیز هیچ شباهتی به یک نمودار ندارد.",
      ),
      S(
        "The apparatus, not just the leaflets",
        "دستگاه، نه فقط برگچه‌ها",
        "Annulus, leaflets, chordae, papillary muscles and the underlying ventricular wall form a single functional unit. Disease in any part causes regurgitation: chordal rupture (myxomatous degeneration, endocarditis), papillary muscle dysfunction (ischaemia), annular dilatation (dilated cardiomyopathy), or leaflet tethering (spherical ventricle). The four causes need four different operations.",
        "حلقه، برگچه‌ها، کوردا، عضلات پاپیلری و دیوارهٔ زیرین بطن یک واحد عملکردی می‌سازند. بیماری در هر بخش نارسایی ایجاد می‌کند: پارگی کوردا (دژنراسیون میکسوماتوز، اندوکاردیت)، اختلال عملکرد پاپیلری (ایسکمی)، گشاد شدن حلقه (کاردیومیوپاتی دیلاته) یا کشیدگی برگچه (بطن کروی). هر چهار علت چهار عمل متفاوت می‌خواهند.",
      ),
      S(
        "What the saddle shape does",
        "شکل زین چه می‌کند",
        "The annulus is highest anteriorly and lowest posteriorly. This three-dimensional shape reduces leaflet stress in systole; a flat annuloplasty ring restores competence but abolishes the saddle, and the long-term effect of that on leaflet durability is still being studied.",
        "حلقه در قدام بالاترین و در خلف پایین‌ترین است. این شکل سه‌بعدی تنش برگچه در سیستول را کاهش می‌دهد؛ حلقهٔ مصنوعی صاف کفایت را برمی‌گرداند اما زین را از بین می‌برد، و اثر درازمدت آن بر دوام برگچه هنوز در حال مطالعه است.",
      ),
    ],
    limitation: {
      en: "The leaflets here are flat translucent discs in two wedges — a schematic, not a scalloped, curved, saddle-mounted structure. There is no chordal apparatus of the correct orders and no annular saddle.",
      fa: "برگچه‌ها اینجا صفحه‌های صاف نیمه‌شفاف در دو بخش‌اند — شماتیک، نه ساختاری اسکالوپ‌دار، خمیده و سوار بر زین. دستگاه کوردای درست و زین حلقه وجود ندارد.",
    },
    clinical: [
      P("Severe mitral stenosis is almost always rheumatic, and the anatomy is a fused commissure — which is why balloon valvotomy works.", "تنگی شدید میترال تقریباً همیشه روماتیسمی است و آناتومی آن کمیشور جوش‌خورده است — به همین دلیل بالون والوتومی کار می‌کند."),
      P("Acute severe regurgitation from chordal rupture needs urgent surgery; chronic regurgitation can be watched for years.", "نارسایی شدید حاد از پارگی کوردا جراحی فوری می‌خواهد؛ نارسایی مزمن می‌تواند سال‌ها تحت نظر بماند."),
    ],
  },

  /* ==================================================================== */
  aortic: {
    id: "aortic",
    name_en: "Aortic valve",
    name_fa: "دریچهٔ آئورت",
    summary_en: "Tricuspid semilunar valve with three cusps and three sinuses; the commonest valve to be congenitally bicuspid.",
    summary_fa: "دریچهٔ سه‌لتی سهمی‌شکل با سه کاسپ و سه سینوس؛ شایع‌ترین دریچه‌ای که مادرزادی دولتی است.",
    parts: [
      P("Three cusps: right coronary, left coronary, and non-coronary.", "سه کاسپ: کرونر راست، کرونر چپ و غیرکرونر."),
      P("Three sinuses of Valsalva above the cusps; the coronaries arise from two of them.", "سه سینوس والساوا بالای کاسپ‌ها؛ کرونرها از دو تای آن‌ها منشأ می‌گیرند."),
      P("Nodules of Arantius at the free edge of each cusp, where they meet in the centre.", "گره‌های آرانتیوس روی لبهٔ آزاد هر کاسپ، جایی که در مرکز به هم می‌رسند."),
      P("Fibrous annulus, continuous with the mitral annulus at the fibrous trigone.", "حلقهٔ فیبری که در تریگون فیبری با حلقهٔ میترال پیوسته است."),
    ],
    continuous_with: ["lv", "aorta", "mitral"],
    dimensions: [
      D("Annulus diameter", "قطر حلقه", "2.0–2.6 cm"),
      D("Orifice area", "سطح دهانه", "3–4 cm²"),
      D("Severe stenosis", "تنگی شدید", "< 1.0 cm² or Vmax > 4 m/s"),
    ],
    sections: [
      S(
        "The three-cusp geometry, and what it buys",
        "هندسهٔ سه کاسپ، و چه چیزی می‌خرد",
        "Three cusps meet in a central coaptation with a Y-shaped line — the Mercedes sign on short axis. Three leaflets distribute stress better than two, which is the mechanical reason a bicuspid valve degenerates early: the raphe where two cusps fused becomes a site of abnormal stress, the leaflets thicken, calcify, and the valve stenoses decades ahead of a normal one.",
        "سه کاسپ در یک هم‌آپتایی مرکزی با خط Y شکل به هم می‌رسند — نشان مرسدس در محور کوتاه. سه برگچه تنش را بهتر از دو پخش می‌کنند، و همین دلیل مکانیکی است که دریچهٔ دولتی زودتر دژنره می‌شود: رافه‌ای که دو کاسپ جوش خورده‌اند محل تنش غیرطبیعی می‌شود، برگچه‌ها ضخیم و کلسیفه می‌شوند و دهه‌ها پیش از یک دریچهٔ طبیعی تنگ می‌شوند.",
      ),
      S(
        "Systolic and diastolic positions",
        "وضعیت سیستولی و دیاستولی",
        "In systole the cusps flatten against the sinus wall — which is also when the coronaries fill, because the sinus pockets trap blood. In diastole the three cusps meet centrally and seal. A model that shows the valve flat and open in every frame shows neither position and cannot explain why aortic regurgitation fills the LV while coronary flow falls.",
        "در سیستول کاسپ‌ها به دیوارهٔ سینوس می‌چسبند — همان زمان که کرونرها پر می‌شوند، چون جیب‌های سینوس خون را نگه می‌دارند. در دیاستول سه کاسپ در مرکز به هم می‌رسند و مهر می‌کنند. مدلی که دریچه را در هر فریم صاف و باز نشان دهد هیچ‌یک از دو وضعیت را نشان نداده و نمی‌تواند توضیح دهد چرا نارسایی آئورت بطن چپ را پر می‌کند در حالی که جریان کرونر کم می‌شود.",
      ),
      S(
        "Why the annulus decides the operation",
        "چرا حلقه عمل را تعیین می‌کند",
        "TAVI sizes are chosen from the annular perimeter and area, not from the two-dimensional diameter; a 2.0 cm annulus may take a 23 mm prosthesis while a 2.3 cm annulus takes 26 mm. The annulus is also not a plane — it is a crown-shaped attachment, which is why annular calcification changes both sizing and risk of paravalvular leak.",
        "اندازهٔ TAVI از محیط و مساحت حلقه انتخاب می‌شود، نه از قطر دوبعدی؛ حلقهٔ ۲٫۰ سانتی‌متری پروتز ۲۳ میلی‌متری و حلقهٔ ۲٫۳ سانتی‌متری پروتز ۲۶ میلی‌متری می‌پذیرد. حلقه همچنین یک صفحه نیست — اتصالی تاج‌شکل است، و همین دلیل است که کلسیفیکاسیون حلقه هم اندازه‌گیری و هم خطر نشتی پاراولولار را عوض می‌کند.",
      ),
    ],
    limitation: {
      en: "The three cusps are flat wedges in one plane. They do not coapt, do not fold into the sinuses, and the sinuses are not modelled as pockets.",
      fa: "سه کاسپ بخش‌های صاف در یک صفحه‌اند. به هم نمی‌رسند، به سینوس‌ها تا نمی‌شوند، و سینوس‌ها به‌صورت جیب مدل نشده‌اند.",
    },
    clinical: [
      P("Bicuspid aortic valve, 1–2 % of the population, is the leading cause of aortic stenosis before 60.", "دریچهٔ آئورت دولتی، ۱ تا ۲٪ جمعیت، علت اصلی تنگی آئورت پیش از ۶۰ سالگی است."),
      P("Aortic stenosis presents with the triad of angina, syncope and dyspnoea once the orifice is below about 1 cm².", "تنگی آئورت با سه‌گانهٔ آنژین، سنکوپ و تنگی نفس ظاهر می‌شود وقتی دهانه زیر حدود ۱ سانتی‌متر مربع بیاید."),
    ],
  },

  /* ==================================================================== */
  pulmonary: {
    id: "pulmonary",
    name_en: "Pulmonary valve",
    name_fa: "دریچهٔ ریوی",
    summary_en: "Tricuspid semilunar valve, the most anterior of the four, guarding the right ventricular outflow tract.",
    summary_fa: "دریچهٔ سه‌لتی سهمی‌شکل، قدامی‌ترین از چهار دریچه، نگهبان راه خروجی بطن راست.",
    parts: [
      P("Three cusps: anterior, left, and right.", "سه کاسپ: قدامی، چپ و راست."),
      P("A thin annulus at the junction of the infundibulum and the pulmonary trunk.", "حلقهٔ نازک در محل اتصال اینفاندیبولوم و تنهٔ ریوی."),
      P("No sinus pockets large enough to name — unlike the aortic valve.", "بدون جیب‌های سینوسی به‌قدری بزرگ که نام بگیرند — برخلاف دریچهٔ آئورت."),
    ],
    continuous_with: ["rv", "pa"],
    dimensions: [
      D("Annulus diameter", "قطر حلقه", "2.0–2.5 cm"),
      D("Peak velocity", "حداکثر سرعت", "< 2.0 m/s (normal)"),
    ],
    sections: [
      S(
        "Why it is the anterior one",
        "چرا قدامی است",
        "The pulmonary valve sits superior, anterior and to the left of the aortic valve, at the top of the infundibulum. That position is why it is the easiest valve to image from the parasternal short-axis view and the hardest to injure surgically when an adjacent structure is being operated on.",
        "دریچهٔ ریوی بالاتر، قدامی‌تر و چپ‌تر از دریچهٔ آئورت، در بالای اینفاندیبولوم قرار دارد. همین موقعیت آن را آسان‌ترین دریچه برای تصویربرداری از نمای محور کوتاه پاراسترنال و سخت‌ترین برای آسیب جراحی هنگام عمل روی ساختار مجاور می‌کند.",
      ),
      S(
        "Stenosis and its arrhythmic consequence",
        "تنگی و پیامد آریتمیک آن",
        "Congenital pulmonary stenosis raises right ventricular pressure. Because the pulmonary valve and the RV outflow tract are a single muscular tube, chronic obstruction causes infundibular hypertrophy that itself obstructs — a second obstruction downstream of the first.",
        "تنگی مادرزادی ریوی فشار بطن راست را بالا می‌برد. چون دریچهٔ ریوی و راه خروجی بطن راست یک لولهٔ عضلانی واحدند، انسداد مزمن هیپرتروفی اینفاندیبولار می‌دهد که خودش مسدود می‌کند — انسدادی دوم در پائین‌دست اولی.",
      ),
      S(
        "In endocarditis",
        "در اندوکاردیت",
        "The pulmonary valve is the right-sided valve most often infected in injection drug use after the tricuspid valve, and the vegetations embolise to the lungs, producing septic pulmonary emboli rather than the systemic emboli a left-sided vegetation gives.",
        "دریچهٔ ریوی پس از تریکوسپید شایع‌ترین دریچهٔ راست در اندوکاردیت مصرف‌کنندگان تزریقی است، و وجتاسیون‌ها به ریه‌ها آمبولی می‌شوند و آمبولی سپتیک ریوی می‌دهند، نه آمبولی سیستمیکی که وجتاسیون چپ می‌دهد.",
      ),
    ],
    limitation: {
      en: "The three cusps are flat wedges; the thin annulus is drawn as a ring and the infundibulum is not part of the valve's geometry.",
      fa: "سه کاسپ بخش‌های صاف‌اند؛ حلقهٔ نازک به‌صورت حلقه کشیده شده و اینفاندیبولوم بخشی از هندسهٔ دریچه نیست.",
    },
    clinical: [
      P("The murmur of pulmonary stenosis radiates to the left shoulder, not the carotids.", "سوفل تنگی ریوی به شانهٔ چپ منتشر می‌شود، نه به کاروتیدها."),
      P("Right-sided endocarditis is commonest in IV drug use and causes septic pulmonary emboli.", "اندوکاردیت راست در مصرف تزریقی شایع‌ترین است و آمبولی سپتیک ریوی می‌دهد."),
    ],
  },

  /* ==================================================================== */
  tricuspid: {
    id: "tricuspid",
    name_en: "Tricuspid valve",
    name_fa: "دریچهٔ تریکوسپید",
    summary_en: "The right atrioventricular valve: three leaflets, and the valve most often involved in right-sided endocarditis.",
    summary_fa: "دریچهٔ دهلیزی-بطنی راست: سه برگچه، و دریچه‌ای که در اندوکاردیت راست شایع‌ترین است.",
    parts: [
      P("Three leaflets: anterior, posterior, and septal.", "سه برگچه: قدامی، خلفی و سپتومی."),
      P("Chordae attaching to the anterior and posterior papillary muscles and, unusually, directly to the septum.", "کورداهایی که به عضلات پاپیلری قدامی و خلفی و به‌طور غیرمعمول مستقیماً به سپتوم می‌چسبند."),
      P("A lower annular plane than the mitral valve — the tricuspid annulus is apically displaced.", "صفحهٔ حلقه‌ای پایین‌تر از میترال — حلقهٔ تریکوسپید به سمت نوک جابه‌جا شده."),
    ],
    continuous_with: ["ra", "rv", "coronary-sinus"],
    dimensions: [
      D("Annular diameter", "قطر حلقه", "3.5–4.0 cm"),
      D("Orifice area", "سطح دهانه", "7–9 cm²"),
      D("Annular plane offset from mitral", "اختلاف سطح با میترال", "0.6–0.9 cm"),
    ],
    sections: [
      S(
        "Why the annulus sits lower",
        "چرا حلقه پایین‌تر است",
        "The tricuspid annulus is displaced apically relative to the mitral annulus by about 0.6–0.9 cm. On echo this is measured as tricuspid annular plane systolic excursion (TAPSE), and it is one of the few places where an anatomical fact about the offset directly produces the measurement everyone quotes.",
        "حلقهٔ تریکوسپید نسبت به میترال حدود ۰٫۶ تا ۰٫۹ سانتی‌متر به سمت نوک جابه‌جا شده. روی اکو این به‌صورت جابه‌جایی سیستولی صفحهٔ حلقه (TAPSE) اندازه‌گیری می‌شود، و یکی از معدود جاهایی است که یک واقعیت آناتومیک دربارهٔ این اختلاف مستقیماً همان اندازه‌گیری را می‌سازد که همه نقل می‌کنند.",
      ),
      S(
        "The valve of IV drug use",
        "دریچهٔ مصرف تزریقی",
        "Right-sided endocarditis follows the venous return: particulate matter injected peripherally lodges in the tricuspid valve. Vegetations here are typically large and embolise to the lungs, and this is why a febrile injection drug user with pulmonary infiltrates should have an echo before anything else.",
        "اندوکاردیت راست از بازگشت وریدی پیروی می‌کند: مواد ذره‌ای تزریق‌شده در محیط در دریچهٔ تریکوسپید گیر می‌کنند. وجتاسیون‌های اینجا معمولاً بزرگ‌اند و به ریه‌ها آمبولی می‌شوند، و به همین دلیل مصرف‌کنندهٔ تزریقی تب‌دار با انفیلتراسیون ریوی پیش از هر چیز باید اکو بگیرد.",
      ),
      S(
        "Functional regurgitation",
        "نارسایی عملکردی",
        "Most tricuspid regurgitation is functional — the annulus dilates with a dilated RV rather than the leaflets being diseased. That is why annuloplasty (restoring the annulus) is the operation of choice and why replacing a functionally regurgitant valve is an error: the valve was normal, the ventricle was not.",
        "بیشتر نارسایی‌های تریکوسپید عملکردی‌اند — حلقه با بطن گشاد گشاد می‌شود نه اینکه برگچه‌ها بیمار باشند. به همین دلیل آنولوپلاستی (بازگرداندن حلقه) عمل انتخابی است و چرا تعویض یک دریچهٔ عملکردی‌نارسا خطاست: دریچه طبیعی بود، بطن نبود.",
      ),
    ],
    limitation: {
      en: "The three leaflets are flat wedges and their septal attachment is not modelled; the annular offset from the mitral valve is present in the spec but the leaflets are drawn in one plane.",
      fa: "سه برگچه بخش‌های صاف‌اند و چسبندگی سپتومی آن‌ها مدل نشده؛ اختلاف سطح با میترال در اسپک هست اما برگچه‌ها در یک صفحه کشیده شده‌اند.",
    },
    clinical: [
      P("TAPSE below 17 mm indicates right ventricular dysfunction.", "TAPSE زیر ۱۷ میلی‌متر اختلال عملکرد بطن راست را نشان می‌دهد."),
      P("An echo should be the first test in a febrile injection drug user with pulmonary symptoms.", "در مصرف‌کنندهٔ تزریقی تب‌دار با علائم ریوی، اکو باید اولین آزمایش باشد."),
    ],
  },

  /* ==================================================================== */
  lad: {
    id: "lad",
    name_en: "Left anterior descending artery",
    name_fa: "شریان LAD",
    summary_en: "Runs in the anterior interventricular groove to the apex; the artery whose occlusion kills most cardiac muscle fastest.",
    summary_fa: "در شیار بین‌بطنی قدامی تا نوک می‌رود؛ شریانی که انسدادش سریع‌ترین کشتار عضلهٔ قلب را می‌کند.",
    parts: [
      P("Origin from the left main, then a course in the anterior interventricular sulcus.", "منشأ از تنهٔ چپ، سپس مسیر در سولکوس بین‌بطنی قدامی."),
      P("Septal perforators — usually six to nine, diving perpendicularly into the septum.", "سوراخ‌های سپتومی — معمولاً شش تا نه، که عمود به سپتوم می‌روند."),
      P("Diagonal branches, supplying the anterolateral wall.", "شاخه‌های دیاگونال که دیوارهٔ انترولترال را خون‌رسانی می‌کنند."),
      P("Termination at the apex or wrapping round it in some hearts.", "پایان در نوک یا در برخی قلب‌ها پیچیدن دور آن."),
    ],
    continuous_with: ["lv", "rv"],
    dimensions: [
      D("Lumen, proximal", "لومن پروگزیمال", "3–4 mm"),
      D("Length to the apex", "طول تا نوک", "10–13 cm"),
      D("Territory", "قلمرو", "40–50 % of LV mass"),
    ],
    sections: [
      S(
        "Why proximal LAD is the highest-risk lesion in the heart",
        "چرا LAD پروگزیمال پرخطرترین ضایعهٔ قلب است",
        "The LAD supplies the anterior wall, the anterior two-thirds of the septum, and the apex — roughly 40 % of the left ventricular mass. An occlusion before the first septal perforator takes out that entire territory at once. That is the anatomical reason the widow-maker lesion exists as a concept: it is not a bigger artery, it is the same artery before its first branch.",
        "LAD دیوارهٔ قدامی، دو سوم قدامی سپتوم و نوک را خون‌رسانی می‌کند — حدود ۴۰٪ تودهٔ بطن چپ. انسداد پیش از اولین سوراخ سپتومی تمام آن قلمرو را یک‌جا از بین می‌برد. همین دلیل آناتومیک وجود مفهوم ضایعهٔ «بیوه‌ساز» است: شریان بزرگ‌تری نیست، همان شریان است پیش از اولین شاخه.",
      ),
      S(
        "The groove is not a line",
        "شیار یک خط نیست",
        "The artery runs in a sulcus, not on a surface. Between the two ventricles, buried under epicardial fat, with the great cardiac vein alongside it in the upper part. On a surface model the groove is a crease; in life it is a trench, and the vessel sits in it — which is why an artery that looks superficial on a diagram is intramural in the mid-portion.",
        "شریان در یک سولکوس می‌رود، نه روی سطح. بین دو بطن، زیر چربی اپی‌کارد، با ورید قلبی بزرگ در بخش بالایی کنارش. در مدل سطحی شیار یک خط تاست؛ در بدن یک خندق است و رگ در آن می‌نشیند — به همین دلیل شریانی که در نمودار سطحی به نظر می‌رسد در بخش میانی داخل‌دیواره است.",
      ),
      S(
        "Anastomoses",
        "آناستوموزها",
        "The LAD anastomoses with the posterior descending artery at the apex and with the right coronary via septal perforators — the collateral routes that decide whether an occlusion causes an infarct or not. The model does not draw them, because it draws named arteries, not the network.",
        "LAD در نوک با شریان نزولی خلفی و از طریق سوراخ‌های سپتومی با کرونر راست آناستوموز می‌شود — مسیرهای کولترالی که تعیین می‌کنند انسداد انفارکت می‌دهد یا نه. مدل آن‌ها را نمی‌کشد، چون شریان‌های نام‌دار را می‌کشد نه شبکه را.",
      ),
    ],
    limitation: {
      en: "The artery is a swept tube of constant taper with no lumen, no branches smaller than the diagonals, and no epicardial fat. It sits on the carved groove rather than within it.",
      fa: "شریان لوله‌ای جاروب‌شده با باریک‌شدن ثابت، بدون لومن، بدون شاخه‌های کوچک‌تر از دیاگونال و بدون چربی اپی‌کارد است. روی شیار کنده‌شده می‌نشیند نه درون آن.",
    },
    clinical: [
      P("Anterior STEMI: V1–V4 elevation, and the territory is the one that most often causes cardiogenic shock.", "STEMI قدامی: بالا رفتن ST در V1–V4، و قلمرویی که بیش از همه شوک کاردیوژنیک می‌دهد."),
      P("A proximal LAD occlusion before the first septal is the classic widow-maker.", "انسداد LAD پروگزیمال پیش از اولین سپتومی، بیوه‌ساز کلاسیک است."),
    ],
  },

  /* ==================================================================== */
  lcx: {
    id: "lcx",
    name_en: "Left circumflex artery",
    name_fa: "شریان سیرکومفلکس چپ",
    summary_en: "Runs in the left atrioventricular groove; supplies the lateral wall and, in left dominance, the inferior wall and AV node.",
    summary_fa: "در شیار دهلیزی-بطنی چپ می‌رود؛ دیوارهٔ لترال و در دمینانس چپ دیوارهٔ تحتانی و گرهٔ AV را خون‌رسانی می‌کند.",
    parts: [
      P("Origin from the left main, then a course in the left AV groove.", "منشأ از تنهٔ چپ، سپس مسیر در شیار AV چپ."),
      P("Marginal branches to the lateral wall.", "شاخه‌های مارژینال به دیوارهٔ لترال."),
      P("In left-dominant anatomy, the posterior descending artery and the AV node branch.", "در آناتومی چپ-غالب، شریان نزولی خلفی و شاخهٔ گرهٔ AV."),
    ],
    continuous_with: ["la", "lv"],
    dimensions: [
      D("Lumen", "لومن", "2.5–3.5 mm"),
      D("Left dominance", "چپ‌غلبی", "~10 % of people"),
    ],
    sections: [
      S(
        "Dominance is not sidedness",
        "دمینانس به معنای طرف نیست",
        "A heart is left-dominant when the LCx — not the RCA — gives the posterior descending artery. About 10 % of people are left-dominant, and in them an LCx occlusion causes an inferior infarct as well as a lateral one, and can take the AV node with it.",
        "قلب چپ-غالب است وقتی LCx — نه RCA — شریان نزولی خلفی را بدهد. حدود ۱۰٪ افراد چپ-غالب‌اند، و در آن‌ها انسداد LCx هم انفارکت تحتانی و هم لترال می‌دهد و می‌تواند گرهٔ AV را هم بگیرد.",
      ),
      S(
        "The groove it runs in",
        "شیاری که در آن می‌رود",
        "The left AV groove separates the left atrium from the left ventricle and contains the coronary sinus beneath the artery. The artery is superficial to the sinus, which is why a coronary sinus catheter can sit very close to the circumflex and why ablation inside the sinus can injure it.",
        "شیار AV چپ دهلیز چپ را از بطن چپ جدا می‌کند و سینوس کرونر را زیر شریان دارد. شریان سطحی‌تر از سینوس است، به همین دلیل کاتتر سینوس کرونر می‌تواند بسیار نزدیک سیرکومفلکس بنشیند و ابلیشن درون سینوس می‌تواند به آن آسیب بزند.",
      ),
      S(
        "Its silence on the ECG",
        "سکوتش روی نوار قلب",
        "An LCx occlusion may produce no ST elevation on a standard 12-lead — the lateral leads see only part of the territory. That is why a normal ECG does not exclude acute coronary occlusion, and why posterior leads (V7–V9) exist.",
        "انسداد LCx ممکن است در نوار ۱۲ لیدی هیچ بالا رفتن ST ندهد — لیدهای لترال فقط بخشی از قلمرو را می‌بینند. به همین دلیل نوار طبیعی انسداد حاد کرونر را رد نمی‌کند و لیدهای خلفی (V7–V9) وجود دارند.",
      ),
    ],
    limitation: {
      en: "Drawn as a single tube in the left AV groove; branches are stubs and no dominance variant is modelled.",
      fa: "به‌صورت یک لوله در شیار AV چپ کشیده شده؛ شاخه‌ها پایه‌اند و هیچ واریانت دمینانسی مدل نشده.",
    },
    clinical: [
      P("Lateral MI: I, aVL, V5–V6 elevation, or none at all.", "MI لترال: بالا رفتن ST در I، aVL، V5–V6، یا هیچ‌کدام."),
      P("In left dominance, LCx occlusion can cause complete heart block.", "در دمینانس چپ، انسداد LCx می‌تواند بلوک کامل قلب بدهد."),
    ],
  },

  /* ==================================================================== */
  rca: {
    id: "rca",
    name_en: "Right coronary artery",
    name_fa: "شریان کرونر راست",
    summary_en: "Runs in the right AV groove; supplies the right ventricle and, in 85 % of people, the inferior wall and both nodes.",
    summary_fa: "در شیار AV راست می‌رود؛ بطن راست و در ۸۵٪ افراد دیوارهٔ تحتانی و هر دو گره را خون‌رسانی می‌کند.",
    parts: [
      P("Origin from the right sinus of Valsalva; the conus branch is often the first.", "منشأ از سینوس راست والساوا؛ شاخهٔ کونوس معمولاً اولی است."),
      P("SA node branch in ~60 % of people (LCx in the rest).", "شاخهٔ گرهٔ SA در ~۶۰٪ افراد (در بقیه LCx)."),
      P("Acute marginal branches to the RV free wall.", "شاخه‌های مارژینال حاد به دیوارهٔ آزاد بطن راست."),
      P("Posterior descending artery and the AV node branch at the crux, in right dominance.", "شریان نزولی خلفی و شاخهٔ گرهٔ AV در کروکس، در دمینانس راست."),
    ],
    continuous_with: ["rv", "ra", "avnode"],
    dimensions: [
      D("Lumen", "لومن", "3–4 mm"),
      D("Right dominance", "راست‌غالبی", "80–85 % of people"),
    ],
    sections: [
      S(
        "The crux, and the node",
        "کروکس و گره",
        "The RCA reaches the crux of the heart — where the AV groove meets the posterior interventricular groove — and gives both the posterior descending artery and the AV node branch. Because the blood supply to the AV node runs through this one small branch, an inferior MI in a right-dominant heart routinely produces first-degree AV block, and can produce complete block.",
        "RCA به کروکس قلب می‌رسد — جایی که شیار AV به شیار بین‌بطنی خلفی می‌رسد — و هم شریان نزولی خلفی و هم شاخهٔ گرهٔ AV را می‌دهد. چون خون‌رسانی گرهٔ AV از همین یک شاخهٔ کوچک می‌گذرد، انفارکت تحتانی در قلب راست-غالب معمولاً بلوک درجهٔ یک AV می‌دهد و می‌تواند بلوک کامل بدهد.",
      ),
      S(
        "Why inferior MI responds to different treatment",
        "چرا MI تحتانی درمان متفاوتی می‌خواهد",
        "An RCA occlusion takes the RV with the inferior wall. The RV is preload-dependent, so nitrates can drop the blood pressure catastrophically. That is an anatomical statement: the vessel that failed supplies a chamber whose output depends on filling.",
        "انسداد RCA بطن راست را همراه دیوارهٔ تحتانی می‌گیرد. بطن راست وابسته به پیش‌بار است، پس نیترات می‌تواند فشار خون را فاجعه‌بار پایین بیاورد. این یک گزارهٔ آناتومیک است: رگی که از کار افتاده، حفره‌ای را خون می‌دهد که برون‌دهش به پرشدن بستگی دارد.",
      ),
      S(
        "Conus and the other 40 %",
        "کونوس و آن ۴۰٪",
        "The SA node is supplied by the RCA in about 60 % of hearts and by the LCx in the rest. This is why an inferior MI can cause sinus bradycardia and a lateral one can too, and why the node's supply is a variant rather than a rule — one of the places where anatomy genuinely differs between people.",
        "گرهٔ SA در حدود ۶۰٪ قلب‌ها از RCA و در بقیه از LCx خون می‌گیرد. به همین دلیل انفارکت تحتانی می‌تواند برادی‌کاردی سینوسی بدهد و لترال هم می‌تواند، و چرا خون‌رسانی گره یک واریانت است نه یک قاعده — یکی از جاهایی که آناتومی واقعاً بین افراد تفاوت دارد.",
      ),
    ],
    limitation: {
      en: "One tube with stubs; the branch to the SA node and the AV node branch are not modelled, so the model cannot show the variant it describes.",
      fa: "یک لوله با پایه‌ها؛ شاخهٔ گرهٔ SA و شاخهٔ گرهٔ AV مدل نشده‌اند، پس مدل نمی‌تواند واریانتی را که توصیف می‌کند نشان دهد.",
    },
    clinical: [
      P("Inferior MI with bradycardia is an RCA lesion until proven otherwise.", "MI تحتانی با برادی‌کاردی تا خلافش ثابت نشود ضایعهٔ RCA است."),
      P("Inferior MI plus right ventricular infarction: treat with volume, avoid nitrates and diuretics.", "MI تحتانی همراه انفارکت بطن راست: درمان با حجم، پرهیز از نیترات و دیورتیک."),
    ],
  },

  /* ==================================================================== */
  sanode: {
    id: "sanode",
    name_en: "Sinoatrial node",
    name_fa: "گرهٔ سینوسی",
    summary_en: "The natural pacemaker, at the junction of the SVC and the right atrium; 60–100 impulses a minute.",
    summary_fa: "پیسمیکر طبیعی، در محل اتصال SVC و دهلیز راست؛ ۶۰ تا ۱۰۰ ضربان در دقیقه.",
    parts: [
      P("A spindle-shaped body, 1–2 cm long, at the top of the crista terminalis.", "بدن دوکی‌شکل، ۱ تا ۲ سانتی‌متر، در بالای کریستا ترمینالیس."),
      P("No sarcomeric organisation that generates force — it is a conduction structure, not a pump.", "بدون سازماندهی سارکومری برای تولید نیرو — ساختاری هدایتی است، نه تلمبه."),
      P("Blood supply from the RCA in ~60 % and the LCx in ~40 %.", "خون‌رسانی از RCA در ~۶۰٪ و LCx در ~۴۰٪."),
    ],
    // The node sends axons in both directions: internodal tracts down the RA
    // to the AV node, and Bachmann's bundle across to the LA.
    continuous_with: ["ra", "la", "avnode"],
    dimensions: [
      D("Length", "طول", "10–20 mm"),
      D("Rate at rest", "ضربان در استراحت", "60–100 /min"),
      D("Intrinsic rate, denervated", "ضربان ذاتی، بدون عصب", "100–110 /min"),
    ],
    sections: [
      S(
        "Why it is right-sided and high",
        "چرا راست و بالا است",
        "The SA node is right-sided because it develops where the right cardinal vein (later the SVC) enters the atrium. It sits at the upper end of the crista terminalis so that activation sweeps down the atrium toward the AV node — from the roof, the wavefront has the shortest path to reach everything.",
        "گرهٔ SA راست است چون در جایی ساخته می‌شود که ورید کاردینال راست (بعداً SVC) وارد دهلیز می‌شود. در بالای کریستا ترمینالیس می‌نشیند تا فعال‌سازی از سقف دهلیز به سمت گرهٔ AV جارو شود — از سقف، جبههٔ موج کوتاه‌ترین مسیر را برای رسیدن به همه دارد.",
      ),
      S(
        "Sinus bradycardia after an inferior MI",
        "برادی‌کاردی سینوسی پس از MI تحتانی",
        "The artery that supplies the SA node is an RCA branch in most people. An inferior MI can therefore knock out the pacemaker's blood supply, and the result is sinus bradycardia with a junctional escape — a rhythm problem with a vascular cause, which the anatomy explains.",
        "شریانی که گرهٔ SA را خون می‌دهد در بیشتر افراد شاخهٔ RCA است. پس انفارکت تحتانی می‌تواند خون‌رسانی پیسمیکر را از کار بیندازد و نتیجه برادی‌کاردی سینوسی با فرار جانکشنال است — یک مشکل ریتم با علت عروقی، که آناتومی توضیحش می‌دهد.",
      ),
      S(
        "Sick sinus syndrome",
        "سندرم گره سینوسی",
        "Ageing fibrosis around the node produces alternating bradycardia and tachyarrhythmia — the brady-tachy syndrome. There is no anatomical lesion a model can show; the node looks normal on CT. That is the honest limit of an atlas here.",
        "فیبروز پیری حول گره برادی‌کاردی و تاکی‌آریتمی متناوب می‌سازد — سندرم برادی-تاکی. هیچ ضایعهٔ آناتومیک نیست که مدل نشان دهد؛ گره روی CT طبیعی به نظر می‌رسد. این حد صادقانهٔ یک اطلس در اینجاست.",
      ),
    ],
    limitation: {
      en: "The node is a small glowing capsule. Its position is right, the spindle shape and its relationship to the crista terminalis are not modelled, and the internodal pathway drawn from it is a single tube rather than three anatomically described routes.",
      fa: "گره کپسولی کوچک و درخشان است. موقعیتش درست است، اما شکل دوکی و رابطه‌اش با کریستا ترمینالیس مدل نشده، و مسیر بین‌گرهی کشیده‌شده یک لوله است نه سه مسیر تشریح‌شده.",
    },
    clinical: [
      P("Sinus bradycardia after inferior MI is commonest within 24 hours and usually transient.", "برادی‌کاردی سینوسی پس از MI تحتانی شایع‌ترین در ۲۴ ساعت اول و معمولاً گذراست."),
      P("The denervated SA node fires at 100–110; a resting rate of 60 reflects vagal tone.", "گرهٔ بدون عصب در ۱۰۰ تا ۱۱۰ شلیک می‌کند؛ ضربان ۶۰ در استراحت بازتاب تون واگ است."),
    ],
  },

  /* ==================================================================== */
  avnode: {
    id: "avnode",
    name_en: "Atrioventricular node",
    name_fa: "گرهٔ دهلیزی-بطنی",
    summary_en: "The only electrical bridge between atria and ventricles; conducts slowly, and fails in order in AV block.",
    summary_fa: "تنها پل الکتریکی بین دهلیز و بطن؛ آهسته هدایت می‌کند و در بلوک AV به ترتیب از کار می‌افتد.",
    parts: [
      P("A compact body at the apex of the triangle of Koch.", "بدن فشرده در رأس مثلث کخ."),
      P("Slow-conducting pathway (the target of AVNRT ablation) and a faster one.", "مسیر آهسته (هدف ابلیشن AVNRT) و یک مسیر سریع‌تر."),
      P("Bundle of His, continuing into the right and left bundle branches.", "دستهٔ هیس که به شاخه‌های راست و چپ ادامه می‌یابد."),
    ],
    continuous_with: ["ra", "tricuspid", "sanode"],
    dimensions: [
      D("Conduction velocity", "سرعت هدایت", "0.02–0.05 m/s (slowest in the heart)"),
      D("Delay", "تأخیر", "~0.1 s (which is why the PR is what it is)"),
    ],
    sections: [
      S(
        "The delay is the function",
        "تأخیر خودِ کار است",
        "The AV node conducts more slowly than any other tissue in the heart — about 0.05 m/s against 1 m/s in the atrium. That slowness is not a deficiency: it delays ventricular activation until the atria have finished emptying, so the ventricles fill before they contract. A model of the conduction system that draws a fast wire gets the physiology exactly backwards.",
        "گرهٔ AV آهسته‌تر از هر بافت دیگری در قلب هدایت می‌کند — حدود ۰٫۰۵ متر بر ثانیه در برابر ۱ متر بر ثانیه در دهلیز. این آهستگی نقص نیست: فعال‌سازی بطن را تا تخلیهٔ کامل دهلیزها به تأخیر می‌اندازد، تا بطن‌ها پیش از انقباض پر شوند. مدلی از سیستم هدایت که یک سیم سریع بکشد، فیزیولوژی را کاملاً برعکس می‌گیرد.",
      ),
      S(
        "Block, in order",
        "بلوک، به ترتیب",
        "First-degree block is a lengthened PR; second-degree Mobitz I (Wenckebach) is progressive lengthening until a beat is dropped — both are nodal; Mobitz II is below the node, in the His bundle or bundles, and is the one that needs a pacemaker because it can progress to complete block without warning. The anatomical level of the lesion decides the risk.",
        "بلوک درجهٔ یک PR طولانی است؛ درجهٔ دو موبیتس I (ونکه‌باخ) طولانی شدن تدریجی تا افتادن یک ضربان — هر دو گرهی‌اند؛ موبیتس II زیر گره و در دستهٔ هیس یا شاخه‌هاست و همانی است که پیسمیکر می‌خواهد چون می‌تواند بی‌هشدار به بلوک کامل برسد. سطح آناتومیک ضایعه خطر را تعیین می‌کند.",
      ),
      S(
        "The triangle of Koch is the map",
        "مثلث کخ نقشه است",
        "Every electrophysiology procedure on the AV node starts from its anatomical boundaries: coronary sinus ostium, tendon of Todaro, tricuspid septal leaflet. The node is the apex. A model that places it vaguely 'near the septum' cannot support the procedure it is meant to explain.",
        "هر اقدام الکتروفیزیولوژی روی گرهٔ AV از مرزهای آناتومیک آن شروع می‌شود: دهانهٔ سینوس کرونر، تاندون تودارو، برگچهٔ سپتومی تریکوسپید. گره رأس است. مدلی که آن را مبهم «نزدیک سپتوم» بگذارد نمی‌تواند اقداماتی را که قرار است توضیح دهد پشتیبانی کند.",
      ),
    ],
    limitation: {
      en: "The node is a glowing sphere at the right level; the slow and fast pathways, the bundle branches and the triangle of Koch are not drawn as geometry.",
      fa: "گرهٔ در سطح درست یک کرهٔ درخشان است؛ مسیرهای آهسته و سریع، شاخه‌ها و مثلث کخ به‌صورت هندسه کشیده نشده‌اند.",
    },
    clinical: [
      P("Mobitz II needs pacing; Mobitz I usually does not.", "موبیتس II پیسمیکر می‌خواهد؛ موبیتس I معمولاً نه."),
      P("AVNRT is a re-entry circuit within the node, cured by slow-pathway ablation at the triangle of Koch.", "AVNRT یک مدار ورود مجدد در خود گره است و با ابلیشن مسیر آهسته در مثلث کخ درمان می‌شود."),
    ],
  },

  /* ==================================================================== */
  purkinje: {
    id: "purkinje",
    name_en: "Purkinje network",
    name_fa: "شبکهٔ پورکنژ",
    summary_en: "The fast conduction fibres that activate the ventricles from endocardium to epicardium, apex to base.",
    summary_fa: "فیبرهای هدایت سریع که بطن‌ها را از اندوکارد به اپی‌کارد و از نوک به قاعده فعال می‌کنند.",
    parts: [
      P("Right and left bundle branches descending in the septum.", "شاخه‌های راست و چپ که در سپتوم پایین می‌روند."),
      P("Fascicles: left anterior and left posterior.", "فاسیکول‌ها: قدامی چپ و خلفی چپ."),
      P("Subendocardial network spreading toward the apex and then the free walls.", "شبکهٔ زیراندوکاردی که به نوک و سپس دیواره‌های آزاد پخش می‌شود."),
    ],
    continuous_with: ["avnode", "lv", "rv"],
    dimensions: [
      D("Conduction velocity", "سرعت هدایت", "2–4 m/s (fastest in the heart)"),
      D("Activation sequence", "توالی فعال‌سازی", "septum → apex → free walls → base"),
    ],
    sections: [
      S(
        "Fast, and last",
        "سریع، و آخر",
        "The Purkinje fibres conduct at 2–4 m/s — forty to eighty times the AV node — so that the entire ventricular mass depolarises within about 80 ms. They are the last part of the system to be activated electrically, which is why ventricular premature beats arise from them and why catheter ablation of ventricular tachycardia targets them.",
        "فیبرهای پورکنژ با سرعت ۲ تا ۴ متر بر ثانیه هدایت می‌کنند — چهل تا هشتاد برابر گرهٔ AV — تا کل تودهٔ بطنی در حدود ۸۰ میلی‌ثانیه دپلاریزه شود. آخرین بخش سیستم‌اند که الکتریکی فعال می‌شود، به همین دلیل ضربان‌های زودرس بطنی از آن‌ها برمی‌خیزند و ابلیشن تاکی‌کاردی بطنی آن‌ها را هدف می‌گیرد.",
      ),
      S(
        "Apex to base",
        "از نوک به قاعده",
        "The wavefront reaches the apex first and the base last. That order matters mechanically: squeezing from the apex upward ejects blood toward the outflow tract. When a bundle branch blocks, the sequence reverses on that side and the ventricle contracts asynchronously — which is exactly what cardiac resynchronisation therapy is designed to undo.",
        "جبههٔ موج ابتدا به نوک و در آخر به قاعده می‌رسد. این ترتیب مکانیکاً مهم است: فشردن از نوک به بالا خون را به سمت راه خروجی می‌راند. وقتی یک شاخه بلوک می‌شود، توالی در آن سمت برعکس می‌شود و بطن ناهمگام منقبض می‌شود — و این دقیقاً همان چیزی است که درمان هم‌زمان‌سازی قلبی برای خنثی کردنش طراحی شده.",
      ),
      S(
        "Why the network is invisible on CT",
        "چرا شبکه روی CT دیده نمی‌شود",
        "Purkinje fibres are subendocardial and a fraction of a millimetre thick. No CT or MRI resolution shows them; every drawing of them, including this one, is a reconstruction from histology. An atlas that draws them in solid bright lines is teaching a structure no imaging confirms.",
        "فیبرهای پورکنژ زیراندوکاردی و کسری از میلی‌متر ضخامت دارند. هیچ رزولوشن CT یا MRI آن‌ها را نشان نمی‌دهد؛ هر ترسیمی از آن‌ها، از جمله این یکی، بازسازی از بافت‌شناسی است. اطلسی که آن‌ها را با خطوط روشن و توپر می‌کشد ساختاری را می‌آموزد که هیچ تصویربرداری تأییدش نمی‌کند.",
      ),
    ],
    limitation: {
      en: "Ten glowing tubes, schematically fanned. There are no bundle branches, no fascicles, and the fibres do not follow the endocardial surface as they do in life.",
      fa: "ده لولهٔ درخشان که شماتیک پخش شده‌اند. شاخه‌های دسته، فاسیکول‌ها وجود ندارند و فیبرها سطح اندوکارد را آن‌طور که در بدن دنبال می‌کنند پی نمی‌گیرند.",
    },
    clinical: [
      P("LBBB widens the QRS and causes asynchronous contraction — the substrate for CRT.", "LBBB کمپلکس QRS را پهن می‌کند و انقباض ناهمگام می‌دهد — بستر CRT."),
      P("Fascicular blocks (LAFB, LPFB) show as axis deviation rather than widening.", "بلوک‌های فاسیکولار (LAFB، LPFB) به‌صورت انحراف محور ظاهر می‌شوند نه پهن شدن."),
    ],
  },

  /* ==================================================================== */
  pericardium: {
    id: "pericardium",
    name_en: "Pericardium",
    name_fa: "پریکارد",
    summary_en: "A fibrous sac and a serous lining; 15–50 mL of fluid is normal, and 200 mL can kill if it accumulates fast.",
    summary_fa: "کیسهٔ فیبری و پوشش سروزی؛ ۱۵ تا ۵۰ میلی‌لیتر مایع طبیعی است و ۲۰۰ میلی‌لیتر اگر سریع جمع شود می‌تواند بکشد.",
    parts: [
      P("Fibrous pericardium — tough, attached to the diaphragm and sternum, limiting acute distension.", "پریکارد فیبری — سخت، چسبیده به دیافراگم و استرنوم، که گشادی حاد را محدود می‌کند."),
      P("Serous pericardium: parietal layer and visceral epicardium, with a potential space between.", "پریکارد سروزی: لایهٔ جداری و اپی‌کارد احشایی، با فضایی بالقوه بین آن‌ها."),
      P("Reflections: the transverse and oblique sinuses, where the great vessels enter.", "انعکاس‌ها: سینوس‌های عرضی و مایل، جایی که عروق بزرگ وارد می‌شوند."),
    ],
    continuous_with: ["aorta", "pa"],
    dimensions: [
      D("Normal fluid", "مایع طبیعی", "15–50 mL"),
      D("Tamponade threshold, acute", "آستانهٔ تامپوناد، حاد", "~150–200 mL"),
      D("Tamponade threshold, chronic", "آستانهٔ تامپوناد، مزمن", "> 1–2 L"),
    ],
    sections: [
      S(
        "Why 200 mL can kill",
        "چرا ۲۰۰ میلی‌لیتر می‌تواند بکشد",
        "The fibrous pericardium is stiff. In health there is a small negative pressure between the layers; when fluid enters rapidly the pressure rises steeply because the sac cannot stretch. The result is tamponade: the ventricles cannot fill, so they cannot eject — and it is the right ventricle, with the lowest filling pressure, that collapses first.",
        "پریکارد فیبری سخت است. در سلامت فشار منفی کوچکی بین لایه‌ها وجود دارد؛ وقتی مایع سریع وارد می‌شود فشار به‌تندی بالا می‌رود چون کیسه کش نمی‌آید. نتیجه تامپوناد است: بطن‌ها نمی‌توانند پر شوند، پس نمی‌توانند بیرون برانند — و بطن راست با کمترین فشار پرشدگی اولین جای فروریختن است.",
      ),
      S(
        "The sinuses, and why they are surgical landmarks",
        "سینوس‌ها، و چرا نشانه‌های جراحی‌اند",
        "The transverse sinus passes behind the aorta and pulmonary trunk; the oblique sinus behind the left atrium. The transverse sinus is where a surgeon's finger passes to control a vessel, and the oblique sinus is where the pulmonary veins enter. A translucent sac that does not show the reflections has lost the part that is used.",
        "سینوس عرضی پشت آئورت و تنهٔ ریوی است؛ سینوس مایل پشت دهلیز چپ. سینوس عرضی جایی است که انگشت جراح برای کنترل یک رگ می‌گذرد، و سینوس مایل جایی است که وریدهای ریوی وارد می‌شوند. کیسهٔ نیمه‌شفافی که انعکاس‌ها را نشان ندهد، بخشی را که به کار می‌آید از دست داده است.",
      ),
      S(
        "What the sac is not",
        "کیسه چیست، نه چه",
        "The pericardium is not required for life: congenital absence is usually asymptomatic, and a total pericardiectomy is a treatment for constrictive pericarditis. Its functions — mechanical protection, limiting acute distension, reducing friction — are limits and protections, not participation in the cardiac cycle.",
        "پریکارد برای زندگی لازم نیست: غیاب مادرزادی آن معمولاً بی‌علامت است و پرکاردیکتومی کامل درمان پریکاردیت کنستریکتیو است. کارهایش — محافظت مکانیکی، محدود کردن گشادی حاد، کاهش اصطکاک — محدودیت و محافظت‌اند، نه مشارکت در چرخهٔ قلب.",
      ),
    ],
    limitation: {
      en: "A single translucent ellipsoid with no reflections, no attachment points, and no separation between parietal and visceral layers.",
      fa: "یک بیضوی نیمه‌شفاف بدون انعکاس‌ها، بدون نقاط چسبندگی و بدون جدایی لایهٔ جداری و احشایی.",
    },
    clinical: [
      P("Tamponade: Beck's triad of hypotension, distended neck veins and muffled heart sounds is a late sign.", "تامپوناد: سه‌گانهٔ بک با افت فشار، وریدهای گردنی متسع و صداهای خفه علیرغم دیررس است."),
      P("Constrictive pericarditis: the sac becomes rigid and fills in diastole, giving a pericardial knock.", "پریکاردیت کنستریکتیو: کیسه سخت می‌شود و در دیاستول پر می‌کند و ناک پریکاردیال می‌دهد."),
    ],
  },

  /* ==================================================================== */
  papillary: {
    id: "papillary",
    name_en: "Papillary muscles and chordae",
    name_fa: "عضلات پاپیلری و کوردا",
    summary_en: "Two LV muscles and their chordae; part of the mitral apparatus, and a site where an infarct causes acute mechanical failure.",
    summary_fa: "دو عضلهٔ بطن چپ و کورداهایشان؛ بخشی از دستگاه میترال، و جایی که انفارکت باعث نارسایی مکانیکی حاد می‌شود.",
    parts: [
      P("Anterolateral papillary muscle — supplied by the LAD and LCx (dual supply).", "عضلهٔ پاپیلری انترولترال — از LAD و LCx (خون‌رسانی مضاعف)."),
      P("Posteromedial papillary muscle — usually a single supply from the RCA. This is why it infarcts first.", "عضلهٔ پاپیلری پوسترومدیال — معمولاً یک منبع از RCA. همین دلیل انفارکت زودتر آن است."),
      P("Chordae tendineae, in three orders depending on where they attach on the leaflet.", "کوردا تندینه‌آ، در سه درجه بسته به محل اتصال روی برگچه."),
    ],
    continuous_with: ["lv", "mitral"],
    dimensions: [
      D("Papillary muscle length", "طول عضلهٔ پاپیلری", "1.5–2.5 cm"),
      D("Chordae diameter", "قطر کوردا", "0.3–1.0 mm"),
    ],
    sections: [
      S(
        "Why one muscle infarcts and the other does not",
        "چرا یکی انفارکت می‌شود و دیگری نه",
        "The posteromedial papillary muscle usually receives blood from a single coronary — posterior descending branches of the RCA — while the anterolateral one is fed by both the LAD and the LCx. That asymmetry is the reason posteromedial papillary muscle rupture is a recognised complication of inferior MI and anterolateral rupture is rare.",
        "عضلهٔ پاپیلری پوسترومدیال معمولاً از یک کرونر — شاخه‌های نزولی خلفی RCA — خون می‌گیرد، در حالی که انترولترال از هر دو LAD و LCx. همین نابرابری دلیل آن است که پارگی عضلهٔ پوسترومدیال عارضهٔ شناخته‌شدهٔ MI تحتانی است و پارگی انترولترال نادر.",
      ),
      S(
        "Rupture is a surgical emergency",
        "پارگی یک اورژانس جراحی است",
        "A ruptured papillary muscle produces acute severe mitral regurgitation with a normal-sized left atrium, so the pressure backs up into the lungs immediately and pulmonary oedema follows within hours. The anatomical fact — that the atrium has not had time to dilate — is why this presentation is different from chronic regurgitation.",
        "پارگی عضلهٔ پاپیلری نارسایی حاد شدید میترال با دهلیز چپ با اندازهٔ طبیعی می‌دهد، پس فشار فوراً به ریه‌ها برمی‌گردد و در عرض چند ساعت ادم ریه می‌آید. همین واقعیت آناتومیک — که دهلیز وقتِ گشاد شدن نداشته — دلیل تفاوت این تظاهر از نارسایی مزمن است.",
      ),
      S(
        "The chordal spectrum",
        "طیف کامل کورداها",
        "Chordae are not tendons with a blood supply to lose; they are avascular collagen. They rupture with myxomatous degeneration or infection rather than ischaemia, and a single ruptured primary chord can produce torrential regurgitation because it is the primary chords that tether the free edge.",
        "کورداها تاندون‌هایی با خون‌رسانی نیستند که از دست برود؛ کلاژن بدون عروق‌اند. با دژنراسیون میکسوماتوز یا عفونت پاره می‌شوند نه ایسکمی، و پارگی یک کوردای اولیه می‌تواند نارسایی سیل‌آسا بدهد چون همین کورداهای اولیه لبهٔ آزاد را مهار می‌کنند.",
      ),
    ],
    limitation: {
      en: "Two capsules with straight threads. There are no first/second/third order chordae, no fan-like branching, and the muscles are not continuous with the ventricular wall as they are in life.",
      fa: "دو کپسول با نخ‌های صاف. کورداهای درجهٔ اول و دوم و سوم وجود ندارند، انشعاب بادبزنی نیست، و عضلات آن‌طور که در بدن‌اند با دیوارهٔ بطن پیوسته نیستند.",
    },
    clinical: [
      P("Posteromedial papillary rupture after inferior MI causes acute pulmonary oedema with a normal-sized LA.", "پارگی پوسترومدیال پس از MI تحتانی ادم حاد ریه با دهلیز چپ با اندازهٔ طبیعی می‌دهد."),
      P("Functional regurgitation in dilated cardiomyopathy is tethering, not rupture — the treatment is different.", "نارسایی عملکردی در کاردیومیوپاتی دیلاته کشیدگی است نه پارگی — درمان متفاوت است."),
    ],
  },

  /* ==================================================================== */
  "coronary-sinus": {
    id: "coronary-sinus",
    name_en: "Coronary sinus",
    name_fa: "سینوس کرونر",
    summary_en: "The great cardiac vein after its junctions; drains most of the heart into the right atrium and is the route to the LV epicardium.",
    summary_fa: "ورید قلبی بزرگ پس از اتصال‌ها؛ بیشتر قلب را به دهلیز راست می‌ریزد و راه رسیدن به اپی‌کارد بطن چپ است.",
    parts: [
      P("Great cardiac vein, which becomes the coronary sinus at the valve of Vieussens.", "ورید قلبی بزرگ که در دریچهٔ ویوسنس سینوس کرونر می‌شود."),
      P("Middle and small cardiac veins joining it in the posterior AV groove.", "وریدهای قلبی میانی و کوچک که در شیار AV خلفی به آن می‌پیوندند."),
      P("Ostium in the right atrium, guarded by the Thebesian valve.", "دهانه در دهلیز راست، با دریچهٔ تبسیوس."),
      P("The oblique vein of Marshall, a remnant of the left SVC, in its wall.", "ورید مایل مارشال، بقایای SVC چپ، در دیوارهٔ آن."),
    ],
    continuous_with: ["ra", "lcx"],
    dimensions: [
      D("Diameter", "قطر", "6–10 mm"),
      D("Length", "طول", "3–5 cm"),
      D("Venous return", "بازگشت وریدی", "~70 % of cardiac venous blood"),
    ],
    sections: [
      S(
        "The drainage that has no artery to match",
        "زهکشی‌ای که شریان همتایی ندارد",
        "Most of the heart's venous blood returns through the coronary sinus, but the Thebesian veins drain directly into the chambers — so some blood bypasses the sinus entirely, and a small amount reaches the left ventricle. That is why coronary sinus blood flow is a measurement of ischaemia but not a complete one.",
        "بیشتر خون وریدی قلب از سینوس کرونر برمی‌گردد، اما وریدهای تبسیوس مستقیماً به حفره‌ها می‌ریزند — پس بخشی از خون کاملاً از سینوس عبور نمی‌کند و مقدار کمی به بطن چپ می‌رسد. به همین دلیل جریان سینوس کرونر اندازه‌گیری ایسکمی است اما نه اندازه‌گیری کامل.",
      ),
      S(
        "The CRT route",
        "سینوس کرونر و مسیر سیم CRT",
        "A biventricular pacemaker's left ventricular lead is passed through the right atrium, into the coronary sinus, and out through a cardiac vein onto the LV epicardium. The procedure exists because of this anatomy: the epicardial surface of the LV is reachable from inside, through the venous system, without a thoracotomy.",
        "سیم بطن چپ پیسمیکر دو بطنی از دهلیز راست، به سینوس کرونر و از یک ورید قلبی به اپی‌کارد بطن چپ هدایت می‌شود. این اقدام به دلیل همین آناتومی ممکن است: سطح اپی‌کاردی بطن چپ از داخل و از طریق سیستم وریدی، بدون توراکوتومی، قابل دسترسی است.",
      ),
      S(
        "The vein of Marshall",
        "ورید مارشال",
        "The oblique vein of Marshall is a remnant of the left superior vena cava. It runs in the coronary sinus wall and can itself be an arrhythmic trigger — which is why it has become a target in its own right, ethanolsed or ablated, when AF recurs after ordinary pulmonary vein isolation.",
        "ورید مایل مارشال بقایای SVC چپ است. در دیوارهٔ سینوس کرونر حرکت می‌کند و خودش می‌تواند محرک آریتمی باشد — به همین دلیل وقتی AF پس از ایزولاسیون معمول ورید ریوی عود می‌کند، خودش هدفی مستقل شده است.",
      ),
    ],
    limitation: {
      en: "A swept tube in the posterior groove with no ostium, no valve, and no veins joining it. It is drawn a little too straight for a vessel that curves round the back of the heart.",
      fa: "لوله‌ای جاروب‌شده در شیار خلفی بدون دهانه، بدون دریچه و بدون وریدهای پیوسته. کمی صاف‌تر از رگی کشیده شده که دور پشت قلب می‌چرخد.",
    },
    clinical: [
      P("Coronary sinus flow is used to measure coronary flow reserve; it overestimates ischaemia-free territory because Thebesian veins bypass it.", "جریان سینوس کرونر برای اندازه‌گیری ذخیرهٔ جریان کرونر استفاده می‌شود؛ قلمرو بدون ایسکمی را بیش‌برآورد می‌کند چون وریدهای تبسیوس آن را دور می‌زنند."),
      P("The CRT lead's position through a cardiac vein is a major determinant of response to biventricular pacing.", "موقعیت سیم CRT از طریق ورید قلبی از تعیین‌کننده‌های اصلی پاسخ به پیسینگ دو بطنی است."),
    ],
  },
};

export function atlasEntry(id: string): AtlasEntry | undefined {
  return ATLAS[id];
}
