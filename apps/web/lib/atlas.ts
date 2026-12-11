/**
 * Disease → 3D atlas binding.
 *
 * This is the single source of truth for "select a disease, see the lesion".
 * The anatomy page, the disease detail page and the API all read from it, so a
 * new disease cannot silently ship without a 3D target.
 *
 * Two kinds of mapping:
 *  - `scenario`: the disease has a dedicated pathology overlay (8 of them).
 *  - `focus`   : the disease has no dedicated overlay, but a precise set of
 *                structures to highlight. These are real anatomical claims, not
 *                decoration — every entry below names the structure that the
 *                disease actually damages.
 *
 * `verifyAtlasCoverage` is exported so a test can assert that *every* disease
 * slug in the knowledge base either maps to at least one existing structure id
 * or is declared out of scope. An undeclared gap is the failure mode worth
 * catching: it renders a blank panel that looks like a bug in the model.
 */

export type AtlasBinding = {
  /** Overlay scenario id from HeartModel's SCENARIOS, when one exists. */
  scenario?: string;
  /** Structure ids to highlight (must exist in HeartModel STRUCTURES). */
  focus: string[];
  /** One-line anatomical justification, shown under the model. */
  rationale_en: string;
  rationale_fa: string;
};

/** Structure ids that exist in HeartModel.tsx — the contract with the 3D scene. */
export const ATLAS_STRUCTURE_IDS = [
  "lv", "rv", "la", "ra", "aorta", "pa", "mitral", "tricuspid", "aortic", "pulmonary",
  "avnode", "lad", "lcx", "rca", "sanode", "purkinje", "pericardium", "papillary",
  "coronary-sinus",
] as const;

export type AtlasStructureId = (typeof ATLAS_STRUCTURE_IDS)[number];

/**
 * Every disease slug in `data/seed/diseases.json` must appear here.
 * Keyed by slug; the value states which structures the disease damages and why.
 */
/**
 * Diseases this model deliberately does not show.
 *
 * The 3D scene is a heart. A disease of the uterus, the hip or the cervical
 * lymph nodes has no honest target inside it, and inventing one — lighting up
 * the pericardium for pre-eclampsia because it is "the nearest thing" — would
 * be a false anatomical claim, which is worse than an absent card. So each
 * out-of-scope disease is named here with the model that would be needed.
 *
 * This is a declared absence, not a silent one: `verifyAtlasCoverage` fails on
 * any disease in neither map, so adding a cardiac disease still cannot ship
 * without a binding, and adding a non-cardiac one forces this decision to be
 * made explicitly. The UI reads this to explain the gap instead of hiding it.
 */
export const ATLAS_OUT_OF_SCOPE: Record<string, { reason_en: string; reason_fa: string }> = {
  "atopic-dermatitis": {
    reason_en:
      "An inflammatory skin disease. Its pathology is in the epidermis and dermal infiltrate — barrier failure and a Th2 response — and this is a model of the heart, which has no skin to draw.",
    reason_fa:
      "یک بیماری التهابی پوست است. آسیب‌شناسی آن در اپیدرم و ارتشاح درم است — نقص سد دفاعی و پاسخ Th2 — و این مدل قلب است، که پوستی برای رسم ندارد.",
  },
  "allergic-contact-dermatitis": {
    reason_en:
      "A delayed-type hypersensitivity reaction confined to the skin at the site of contact. There is no cardiac structure involved at any stage.",
    reason_fa:
      "واکنش بیش‌حساسیتی تأخیری محدود به پوست در محل تماس است. هیچ ساختار قلبی در هیچ مرحله‌ای درگیر نیست.",
  },
  "irritant-contact-dermatitis": {
    reason_en:
      "A direct toxic injury to the epidermis from an irritant. It involves keratinocytes and the skin barrier only, not the heart.",
    reason_fa:
      "آسیب سمی مستقیم به اپیدرم از یک محرک است. تنها کراتینوسیت‌ها و سد پوستی را درگیر می‌کند، نه قلب.",
  },
  "seborrheic-dermatitis": {
    reason_en:
      "An inflammatory eruption of sebaceous-gland-bearing skin. The organ is the skin and its sebaceous glands, which this cardiac model does not contain.",
    reason_fa:
      "بثورات التهابی پوست نواحی دارای غدد سباسه است. اندام درگیر پوست و غدد سباسهٔ آن است که در این مدل قلبی وجود ندارند.",
  },
  "nummular-eczema": {
    reason_en:
      "A chronic eczematous eruption of dry skin on the limbs. It is a barrier and epidermal disease with no cardiac component.",
    reason_fa:
      "بثورات اگزمایی مزمن پوست خشک اندام‌ها است. بیماری سد دفاعی و اپیدرم است و مؤلفهٔ قلبی ندارد.",
  },
  "dyshidrotic-eczema": {
    reason_en:
      "Spongiotic vesicles in the thick epidermis of the palms and soles. It is confined to acral skin, which this model of the heart does not represent.",
    reason_fa:
      "وزیکول‌های اسپانژیوتیک در اپیدرم ضخیم کف دست و پا است. محدود به پوست آکرال است که این مدل قلب آن را نشان نمی‌دهد.",
  },
  "drug-induced-dermatitis": {
    reason_en:
      "A T-cell-mediated reaction to a drug, expressed in the skin. The heart appears only in the sense that a severe cutaneous reaction can cause haemodynamic instability — not as the site of the lesion.",
    reason_fa:
      "واکنش سلول T به یک دارو که در پوست بروز می‌کند. قلب تنها از این جهت مطرح است که واکنش شدید پوستی می‌تواند ناپایداری همودینامیک ایجاد کند — نه به‌عنوان محل ضایعه.",
  },
  "plaque-psoriasis": {
    reason_en:
      "An immune-mediated disease of skin and joints. It raises cardiovascular risk through systemic inflammation, but the plaques and the arthritis are not cardiac lesions this model can draw.",
    reason_fa:
      "بیماری ایمنی‌واسطهٔ پوست و مفاصل است. از راه التهاب سیستمیک خطر قلبی‌عروقی را بالا می‌برد، اما پلاک‌ها و آرتریت ضایعات قلبی نیستند که این مدل بتواند رسم کند.",
  },
  preeclampsia: {
    reason_en:
      "A hypertensive disorder of pregnancy. Its lesions are in the placenta, the uterine spiral arteries and the maternal vasculature — none of which this cardiac model contains.",
    reason_fa:
      "یک اختلال فشارخونی بارداری است. ضایعات آن در جفت، شریان‌های مارپیچی رحم و عروق مادر است — هیچ‌یک از این‌ها در این مدل قلبی وجود ندارد.",
  },
  "paediatric-fever-limp": {
    reason_en:
      "A child presenting with a limp points to the hip, the growth plate or the marrow (septic arthritis, Perthes, osteomyelitis). The heart is not the organ in question.",
    reason_fa:
      "لنگش در کودک به لگن، صفحهٔ رشد یا مغز استخوان اشاره می‌کند (آرتریت سپتیک، پرتس، استئومیلیت). قلب اندام مورد پرسش نیست.",
  },
  "neck-mass-weight-loss": {
    reason_en:
      "Cervical lymphadenopathy with weight loss is staged in the neck and the lymphatic chains, not in the heart; a head-and-neck model would be required.",
    reason_fa:
      "لنفادنوپاتی گردنی همراه با کاهش وزن در گردن و زنجیره‌های لنفاوی بررسی می‌شود، نه در قلب؛ برای نمایش آن به مدلی از سر و گردن نیاز است.",
  },
};

export const DISEASE_ATLAS: Record<string, AtlasBinding> = {
  // --- heart failure -------------------------------------------------------
  hfref: {
    scenario: "hfref",
    focus: ["lv", "mitral", "papillary"],
    rationale_en:
      "The failing left ventricle dilates and becomes spherical, tethering the mitral leaflets and causing functional regurgitation.",
    rationale_fa:
      "بطن چپ ناکارآمد گشاد و کروی می‌شود، برگچه‌های میترال کشیده می‌شوند و نارسایی عملکردی ایجاد می‌شود.",
  },
  hfpef: {
    focus: ["lv", "la"],
    rationale_en:
      "A stiff, non-compliant left ventricle raises filling pressures, which transmit backwards to dilate the left atrium.",
    rationale_fa:
      "بطن چپ سخت و کم‌کشش، فشار پرشدگی را بالا می‌برد و این فشار به دهلیز چپ منتقل و آن را گشاد می‌کند.",
  },

  // --- acute coronary syndromes -------------------------------------------
  stemi: {
    scenario: "anterior-mi",
    focus: ["lad", "lv", "papillary"],
    rationale_en:
      "In the commonest presentation, proximal LAD occlusion infarcts the anterior wall and apex; the papillary muscles are at risk of rupture.",
    rationale_fa:
      "در شایع‌ترین تظاهر، انسداد پروگزیمال LAD دیواره قدامی و نوک را دچار انفارکتوس می‌کند؛ عضلات پاپیلری در معرض پارگی هستند.",
  },
  nstemi: {
    focus: ["lad", "lcx", "rca"],
    rationale_en:
      "A partial occlusion causes subendocardial ischaemia without full-thickness injury — the culprit vessel territory is still the target.",
    rationale_fa:
      "انسداد ناقص، ایسکمی زیراندوکارد بدون آسیب تمام‌ضخامت ایجاد می‌کند — قلمرو رگ مسئول همچنان هدف است.",
  },
  ccs: {
    focus: ["lad", "lcx", "rca"],
    rationale_en:
      "Stable atherosclerotic plaques limit coronary flow reserve across the epicardial vessels; the LAD is the most frequently involved.",
    rationale_fa:
      "پلاک‌های آترواسکلروتیک پایدار ذخیره جریان کرونر را در عروق اپی‌کاردیال محدود می‌کنند؛ LAD شایع‌ترین رگ درگیر است.",
  },

  // --- arrhythmias --------------------------------------------------------
  af: {
    scenario: "af",
    focus: ["la", "ra"],
    rationale_en:
      "Chaotic atrial activation, triggered at the pulmonary vein ostia; 90% of thrombi form in the left atrial appendage.",
    rationale_fa:
      "فعال‌سازی آشفته دهلیزی با شروع از دهانه وریدهای ریوی؛ ۹۰٪ ترومبوس‌ها در زائده دهلیز چپ تشکیل می‌شوند.",
  },
  vt: {
    focus: ["purkinje", "lv"],
    rationale_en:
      "Most monomorphic VT arises from a re-entrant circuit in scarred ventricular myocardium, propagated by the Purkinje network.",
    rationale_fa:
      "بیشتر VT مونومورفیک از مدار ورود مجدد در میوکارد بطن اسکاردار منشأ می‌گیرد و توسط شبکه پورکنژ هدایت می‌شود.",
  },
  "complete-av-block": {
    scenario: "complete-heart-block",
    focus: ["avnode", "sanode", "purkinje"],
    rationale_en:
      "Conduction fails at the AV node or below; atria and ventricles then beat independently at a slow escape rate.",
    rationale_fa:
      "هدایت در گره AV یا پایین‌تر قطع می‌شود؛ سپس دهلیز و بطن با ریتم فرار کند مستقل می‌تپند.",
  },
  "long-qt": {
    focus: ["purkinje", "lv"],
    rationale_en:
      "Prolonged repolarisation lengthens the vulnerable period, and a triggered beat on the Purkinje network degenerates into torsades.",
    rationale_fa:
      "رپلاریزاسیون طولانی، دوره آسیب‌پذیر را طولانی می‌کند و یک ضربان تریگرد روی شبکه پورکنژ به تورساد تبدیل می‌شود.",
  },

  // --- cardiomyopathy -----------------------------------------------------
  hcm: {
    focus: ["lv", "mitral"],
    rationale_en:
      "Asymmetric septal hypertrophy narrows the outflow tract, and systolic anterior motion of the mitral leaflet obstructs it further.",
    rationale_fa:
      "هیپرتروفی نامتقارن سپتوم راه خروجی را تنگ می‌کند و حرکت سیستولیک قدامی برگچه میترال آن را بیشتر مسدود می‌کند.",
  },
  takotsubo: {
    focus: ["lv"],
    rationale_en:
      "Catecholamine surge stuns the apical and mid segments while the base hypercontracts — the classic apical ballooning shape.",
    rationale_fa:
      "طوفان کاتکول‌آمین بخش‌های نوکی و میانی را سترون می‌کند و قاعده بیش‌فعال می‌شود — شکل کلاسیک بالونی شدن نوک.",
  },

  // --- valvular -----------------------------------------------------------
  "severe-as": {
    focus: ["aorta", "lv"],
    rationale_en:
      "A calcified, narrowed aortic valve forces the left ventricle to generate higher pressure, causing concentric hypertrophy.",
    rationale_fa:
      "دریچه آئورت کلسیفیه و تنگ، بطن چپ را وادار به تولید فشار بالاتر می‌کند و هیپرتروفی کنسنتریک ایجاد می‌شود.",
  },

  // --- infection / pericardium -------------------------------------------
  "infective-endocarditis": {
    focus: ["mitral", "tricuspid"],
    rationale_en:
      "Vegetations seed on the valve leaflets — the mitral valve in native disease, the tricuspid valve in intravenous drug use.",
    rationale_fa:
      "ویدجات روی برگچه‌های دریچه می‌نشینند — دریچه میترال در بیماری بومی، دریچه تریکوسپید در مصرف تزریقی.",
  },
  "acute-pericarditis": {
    focus: ["pericardium"],
    rationale_en:
      "Inflammation of the pericardial sac causes the positional, pleuritic pain; an effusion may follow.",
    rationale_fa:
      "التهاب کیسه پریکارد درد وضعیتی و پلورتیک ایجاد می‌کند؛ ممکن است افیوژن به دنبال آن بیاید.",
  },

  // --- vascular -----------------------------------------------------------
  "pulmonary-embolism": {
    focus: ["pa", "rv"],
    rationale_en:
      "An embolus lodges in the pulmonary arterial tree, acutely raising right-ventricular afterload and causing RV strain.",
    rationale_fa:
      "آمبولی در درخت شریان ریوی گیر می‌کند، پس‌بار بطن راست را حاد بالا می‌برد و استرین RV ایجاد می‌شود.",
  },
  "aortic-dissection": {
    scenario: "aortic-dissection",
    focus: ["aorta"],
    rationale_en:
      "An intimal tear in the ascending aorta creates a false lumen that can occlude coronaries or rupture into the pericardium.",
    rationale_fa:
      "پارگی اینتیما در آئورت صعودی لومن کاذب می‌سازد که می‌تواند کرونر را ببندد یا به پریکارد پاره شود.",
  },
};

/** Look up the binding, or a safe fallback (never throws). */
export function atlasFor(slug: string): AtlasBinding | undefined {
  return DISEASE_ATLAS[slug];
}

/**
 * Validate that every disease has a binding and that every referenced
 * structure/scenario id is real. Returns human-readable problems; an empty
 * array means the atlas contract holds.
 */
export function verifyAtlasCoverage(
  diseaseSlugs: string[],
  scenarioIds: string[],
): string[] {
  const problems: string[] = [];
  const structures = new Set<string>(ATLAS_STRUCTURE_IDS);
  const scenarios = new Set(scenarioIds);

  for (const slug of diseaseSlugs) {
    const binding = DISEASE_ATLAS[slug];
    if (!binding) {
      // Out of scope is acceptable when it is declared and explained; a gap in
      // neither map is not, because it looks like a broken model.
      if (!ATLAS_OUT_OF_SCOPE[slug]) {
        problems.push(`disease "${slug}" has no atlas binding`);
      }
      continue;
    }
    for (const id of binding.focus) {
      if (!structures.has(id)) {
        problems.push(`disease "${slug}" references unknown structure "${id}"`);
      }
    }
    if (binding.scenario && !scenarios.has(binding.scenario)) {
      problems.push(`disease "${slug}" references unknown scenario "${binding.scenario}"`);
    }
    if (!binding.focus.length) {
      problems.push(`disease "${slug}" has an empty focus set`);
    }
    if (!binding.rationale_en || !binding.rationale_fa) {
      problems.push(`disease "${slug}" is missing a bilingual rationale`);
    }
  }

  for (const slug of Object.keys(DISEASE_ATLAS)) {
    if (!diseaseSlugs.includes(slug)) {
      problems.push(`atlas binding "${slug}" has no matching disease`);
    }
  }
  for (const slug of Object.keys(ATLAS_OUT_OF_SCOPE)) {
    if (!diseaseSlugs.includes(slug)) {
      problems.push(`out-of-scope declaration "${slug}" has no matching disease`);
    }
    if (DISEASE_ATLAS[slug]) {
      problems.push(`disease "${slug}" is both bound and declared out of scope`);
    }
  }
  return problems;
}
