export type FieldType = "number" | "boolean" | "select" | "enum";

export type Field = {
  key: string;
  label_en: string;
  label_fa: string;
  type: FieldType;
  min?: number;
  max?: number;
  step?: number;
  options?: { value: string; label_en: string; label_fa: string }[];
  help_en?: string;
  help_fa?: string;
  default?: number | boolean | string;
};

export type CalculatorDef = {
  key: string;
  name_en: string;
  name_fa: string;
  short_en: string;
  short_fa: string;
  fields: Field[];
};

export const CALCULATORS: CalculatorDef[] = [
  {
    key: "cha2ds2-vasc",
    name_en: "CHA₂DS₂-VASc",
    name_fa: "CHA₂DS₂-VASc",
    short_en: "Stroke risk in atrial fibrillation",
    short_fa: "ریسک سکته در فیبریلاسیون دهلیزی",
    fields: [
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 120, default: 70 },
      { key: "sex", label_en: "Sex", label_fa: "جنسیت", type: "select", default: "male", options: [
        { value: "male", label_en: "Male", label_fa: "مرد" },
        { value: "female", label_en: "Female", label_fa: "زن" },
      ] },
      { key: "chf", label_en: "Heart failure", label_fa: "نارسایی قلبی", type: "boolean", default: false },
      { key: "hypertension", label_en: "Hypertension", label_fa: "فشار خون بالا", type: "boolean", default: false },
      { key: "diabetes", label_en: "Diabetes", label_fa: "دیابت", type: "boolean", default: false },
      { key: "stroke_tia", label_en: "Prior stroke/TIA", label_fa: "سابقه سکته/TIA", type: "boolean", default: false },
      { key: "vascular_disease", label_en: "Vascular disease", label_fa: "بیماری عروقی", type: "boolean", default: false },
    ],
  },
  {
    key: "has-bled",
    name_en: "HAS-BLED",
    name_fa: "HAS-BLED",
    short_en: "Bleeding risk on anticoagulation",
    short_fa: "ریسک خونریزی در ضدانعقاد",
    fields: [
      { key: "hypertension", label_en: "Uncontrolled hypertension", label_fa: "فشار خون کنترل‌نشده", type: "boolean", default: false },
      { key: "abnormal_renal", label_en: "Abnormal renal function", label_fa: "اختلال عملکرد کلیه", type: "boolean", default: false },
      { key: "abnormal_liver", label_en: "Abnormal liver function", label_fa: "اختلال عملکرد کبد", type: "boolean", default: false },
      { key: "stroke", label_en: "Prior stroke", label_fa: "سابقه سکته", type: "boolean", default: false },
      { key: "bleeding", label_en: "Bleeding history", label_fa: "سابقه خونریزی", type: "boolean", default: false },
      { key: "labile_inr", label_en: "Labile INR", label_fa: "INR ناپایدار", type: "boolean", default: false },
      { key: "elderly", label_en: "Age > 65", label_fa: "سن بالای ۶۵", type: "boolean", default: false },
      { key: "drugs", label_en: "Antiplatelet / NSAID use", label_fa: "مصرف ضدپلاکت / NSAID", type: "boolean", default: false },
      { key: "alcohol", label_en: "Alcohol excess", label_fa: "مصرف زیاد الکل", type: "boolean", default: false },
    ],
  },
  {
    key: "heart",
    name_en: "HEART Score",
    name_fa: "امتیاز HEART",
    short_en: "Chest pain MACE risk",
    short_fa: "ریسک MACE در درد قفسه سینه",
    fields: [
      { key: "history", label_en: "History", label_fa: "شرح حال", type: "select", default: "0", options: [
        { value: "0", label_en: "Slightly suspicious", label_fa: "کم‌شک" },
        { value: "1", label_en: "Moderately suspicious", label_fa: "متوسط" },
        { value: "2", label_en: "Highly suspicious", label_fa: "بسیار مشکوک" },
      ] },
      { key: "ecg", label_en: "ECG", label_fa: "نوار قلب", type: "select", default: "0", options: [
        { value: "0", label_en: "Normal", label_fa: "طبیعی" },
        { value: "1", label_en: "Non-specific repolarisation changes", label_fa: "تغییرات غیراختصاصی" },
        { value: "2", label_en: "Significant ST deviation", label_fa: "انحراف معنادار ST" },
      ] },
      { key: "age", label_en: "Age group", label_fa: "گروه سنی", type: "select", default: "1", options: [
        { value: "0", label_en: "< 45 years", label_fa: "کمتر از ۴۵" },
        { value: "1", label_en: "45–64 years", label_fa: "۴۵ تا ۶۴" },
        { value: "2", label_en: "≥ 65 years", label_fa: "۶۵ و بیشتر" },
      ] },
      { key: "risk_factors", label_en: "Risk factors", label_fa: "عوامل خطر", type: "select", default: "1", options: [
        { value: "0", label_en: "None known", label_fa: "ندارد" },
        { value: "1", label_en: "1–2 risk factors", label_fa: "۱ تا ۲ عامل" },
        { value: "2", label_en: "≥ 3 or known atherosclerosis", label_fa: "۳ یا بیشتر یا آترواسکلروز" },
      ] },
      { key: "troponin", label_en: "Troponin", label_fa: "تروپونین", type: "select", default: "0", options: [
        { value: "0", label_en: "Normal", label_fa: "طبیعی" },
        { value: "1", label_en: "1–3 × upper limit", label_fa: "۱ تا ۳ برابر حد بالا" },
        { value: "2", label_en: "> 3 × upper limit", label_fa: "بیش از ۳ برابر" },
      ] },
    ],
  },
  {
    key: "ascvd",
    name_en: "ASCVD 10-year Risk (PCE)",
    name_fa: "ریسک ۱۰ ساله ASCVD",
    short_en: "Pooled Cohort Equations",
    short_fa: "معادلات کوهورت تجمیعی",
    fields: [
      { key: "age", label_en: "Age (40–79)", label_fa: "سن (۴۰ تا ۷۹)", type: "number", min: 40, max: 79, default: 55 },
      { key: "sex", label_en: "Sex", label_fa: "جنسیت", type: "select", default: "male", options: [
        { value: "male", label_en: "Male", label_fa: "مرد" },
        { value: "female", label_en: "Female", label_fa: "زن" },
      ] },
      { key: "race", label_en: "Race / ancestry", label_fa: "نژاد", type: "select", default: "white", options: [
        { value: "white", label_en: "White or other", label_fa: "سفید یا دیگر" },
        { value: "african_american", label_en: "African American", label_fa: "آفریقایی‌تبار" },
      ] },
      { key: "total_cholesterol", label_en: "Total cholesterol (mg/dL)", label_fa: "کلسترول تام (mg/dL)", type: "number", min: 100, max: 400, default: 213 },
      { key: "hdl", label_en: "HDL (mg/dL)", label_fa: "HDL (mg/dL)", type: "number", min: 10, max: 120, default: 50 },
      { key: "systolic_bp", label_en: "Systolic BP (mmHg)", label_fa: "فشار سیستولیک", type: "number", min: 80, max: 220, default: 120 },
      { key: "treated_hypertension", label_en: "On BP treatment", label_fa: "تحت درمان فشار خون", type: "boolean", default: false },
      { key: "smoker", label_en: "Current smoker", label_fa: "سیگاری", type: "boolean", default: false },
      { key: "diabetes", label_en: "Diabetes", label_fa: "دیابت", type: "boolean", default: false },
    ],
  },
  {
    key: "h2fpef",
    name_en: "H₂FPEF",
    name_fa: "H₂FPEF",
    short_en: "HFpEF probability",
    short_fa: "احتمال HFpEF",
    fields: [
      { key: "bmi", label_en: "BMI (kg/m²)", label_fa: "BMI", type: "number", min: 15, max: 60, step: 0.1, default: 31 },
      { key: "atrial_fibrillation", label_en: "Atrial fibrillation", label_fa: "فیبریلاسیون دهلیزی", type: "boolean", default: false },
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 110, default: 70 },
      { key: "n_antihypertensives", label_en: "Number of antihypertensives", label_fa: "تعداد داروهای ضد فشار", type: "number", min: 0, max: 6, default: 2 },
      { key: "e_over_e_prime", label_en: "E/e′ ratio", label_fa: "نسبت E/e′", type: "number", min: 3, max: 30, step: 0.1, default: 10 },
      { key: "pulmonary_artery_pressure", label_en: "PASP (mmHg)", label_fa: "PASP", type: "number", min: 10, max: 90, default: 36 },
    ],
  },
  {
    key: "wells-pe",
    name_en: "Wells Score (PE)",
    name_fa: "امتیاز Wells (PE)",
    short_en: "Pulmonary embolism probability",
    short_fa: "احتمال آمبولی ریه",
    fields: [
      { key: "dvt_signs", label_en: "Clinical signs of DVT", label_fa: "نشانه‌های DVT", type: "boolean", default: false },
      { key: "pe_most_likely", label_en: "PE most likely diagnosis", label_fa: "PE محتمل‌ترین تشخیص", type: "boolean", default: false },
      { key: "tachycardia", label_en: "HR > 100", label_fa: "ضربان بیشتر از ۱۰۰", type: "boolean", default: false },
      { key: "immobilisation_or_surgery", label_en: "Immobilisation/surgery", label_fa: "بی‌حرکتی/جراحی", type: "boolean", default: false },
      { key: "previous_pe_dvt", label_en: "Previous DVT/PE", label_fa: "سابقه DVT/PE", type: "boolean", default: false },
      { key: "haemoptysis", label_en: "Haemoptysis", label_fa: "هموپتیزی", type: "boolean", default: false },
      { key: "malignancy", label_en: "Active malignancy", label_fa: "بدخیمی فعال", type: "boolean", default: false },
    ],
  },
  {
    key: "egfr",
    name_en: "eGFR (CKD-EPI 2021)",
    name_fa: "eGFR (CKD-EPI 2021)",
    short_en: "Renal function",
    short_fa: "عملکرد کلیه",
    fields: [
      { key: "creatinine_mg_dl", label_en: "Creatinine (mg/dL)", label_fa: "کراتینین", type: "number", min: 0.2, max: 15, step: 0.01, default: 1.0 },
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 110, default: 55 },
      { key: "sex", label_en: "Sex", label_fa: "جنسیت", type: "select", default: "male", options: [
        { value: "male", label_en: "Male", label_fa: "مرد" },
        { value: "female", label_en: "Female", label_fa: "زن" },
      ] },
    ],
  },
  {
    key: "bmi",
    name_en: "Body Mass Index",
    name_fa: "شاخص توده بدنی",
    short_en: "Weight classification",
    short_fa: "طبقه‌بندی وزن",
    fields: [
      { key: "weight_kg", label_en: "Weight (kg)", label_fa: "وزن (کیلوگرم)", type: "number", min: 20, max: 300, default: 80 },
      { key: "height_cm", label_en: "Height (cm)", label_fa: "قد (سانتی‌متر)", type: "number", min: 100, max: 230, default: 175 },
    ],
  },
  {
    key: "grace",
    name_en: "GRACE 2.0 (demo)",
    name_fa: "GRACE 2.0 (نمایشی)",
    short_en: "ACS mortality — unvalidated approximation",
    short_fa: "مرگ‌ومیر ACS — تقریب اعتبارسنجی‌نشده",
    fields: [
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 110, default: 65 },
      { key: "heart_rate", label_en: "Heart rate", label_fa: "ضربان قلب", type: "number", min: 30, max: 250, default: 85 },
      { key: "systolic_bp", label_en: "Systolic BP", label_fa: "فشار سیستولیک", type: "number", min: 50, max: 250, default: 130 },
      { key: "creatinine_mg_dl", label_en: "Creatinine (mg/dL)", label_fa: "کراتینین", type: "number", min: 0.2, max: 15, step: 0.01, default: 1.0 },
      { key: "killip_class", label_en: "Killip class", label_fa: "کلاس Killip", type: "select", default: "1", options: [
        { value: "1", label_en: "I", label_fa: "I" },
        { value: "2", label_en: "II", label_fa: "II" },
        { value: "3", label_en: "III", label_fa: "III" },
        { value: "4", label_en: "IV", label_fa: "IV" },
      ] },
      { key: "cardiac_arrest", label_en: "Cardiac arrest at admission", label_fa: "ایست قلبی در بدو ورود", type: "boolean", default: false },
      { key: "st_deviation", label_en: "ST deviation", label_fa: "انحراف ST", type: "boolean", default: false },
      { key: "elevated_enzymes", label_en: "Elevated enzymes", label_fa: "آنزیم‌های قلبی بالا", type: "boolean", default: false },
    ],
  },

  // ---------------------------------------------------------------------
  // General medicine. Added when the platform stopped being cardiology-only;
  // before this the web listed nine calculators while the API served twenty-four,
  // so thirteen instruments existed and could not be reached from the interface.
  // Field keys are the engine's parameter names exactly — a mismatch is a 422 at
  // the API, not a silent wrong answer, but it is still a broken button.
  // ---------------------------------------------------------------------
  {
    key: "perc",
    name_en: "PERC rule",
    name_fa: "قاعدهٔ PERC",
    short_en: "Excluding PE at low pretest probability",
    short_fa: "رد آمبولی ریه در احتمال پیش‌آزمون پایین",
    fields: [
      { key: "age_ge_50", label_en: "Age ≥ 50", label_fa: "سن ≥ ۵۰", type: "boolean", default: false },
      { key: "heart_rate_ge_100", label_en: "Heart rate ≥ 100", label_fa: "ضربان قلب ≥ ۱۰۰", type: "boolean", default: false },
      { key: "oxygen_sat_lt_95", label_en: "SpO₂ < 95%", label_fa: "اشباع اکسیژن < ۹۵٪", type: "boolean", default: false },
      { key: "unilateral_leg_swelling", label_en: "Unilateral leg swelling", label_fa: "تورم یک‌طرفهٔ پا", type: "boolean", default: false },
      { key: "haemoptysis", label_en: "Haemoptysis", label_fa: "خلط خونی", type: "boolean", default: false },
      { key: "prior_dvt_pe", label_en: "Prior DVT/PE", label_fa: "سابقهٔ DVT/PE", type: "boolean", default: false },
      { key: "recent_surgery_or_trauma", label_en: "Surgery or trauma in the last 4 weeks", label_fa: "جراحی یا تروما در ۴ هفتهٔ اخیر", type: "boolean", default: false },
      { key: "oestrogen_use", label_en: "Oestrogen use", label_fa: "مصرف استروژن", type: "boolean", default: false },
    ],
  },
  {
    key: "curb65",
    name_en: "CURB-65",
    name_fa: "CURB-65",
    short_en: "30-day mortality in community-acquired pneumonia",
    short_fa: "مرگ‌ومیر ۳۰ روزه در پنومونی اکتسابی از جامعه",
    fields: [
      { key: "confusion", label_en: "Confusion", label_fa: "گیجی", type: "boolean", default: false },
      { key: "urea_mmol_l", label_en: "Urea (mmol/L)", label_fa: "اوره (mmol/L)", type: "number", min: 0, max: 60, step: 0.1, default: 5.0,
        help_en: "Millimoles per litre, not mg/dL of urea nitrogen.", help_fa: "میلی‌مول بر لیتر، نه mg/dL اورهٔ نیتروژن." },
      { key: "respiratory_rate", label_en: "Respiratory rate", label_fa: "تعداد تنفس", type: "number", min: 4, max: 70, default: 18 },
      { key: "systolic_bp", label_en: "Systolic BP", label_fa: "فشار سیستولیک", type: "number", min: 40, max: 260, default: 130 },
      { key: "diastolic_bp", label_en: "Diastolic BP", label_fa: "فشار دیاستولیک", type: "number", min: 20, max: 150, default: 80 },
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 120, default: 70 },
    ],
  },
  {
    key: "qsofa",
    name_en: "qSOFA",
    name_fa: "qSOFA",
    short_en: "Bedside sepsis screen outside the ICU",
    short_fa: "غربالگری سپسیس خارج از ICU",
    fields: [
      { key: "respiratory_rate_ge_22", label_en: "Respiratory rate ≥ 22", label_fa: "تعداد تنفس ≥ ۲۲", type: "boolean", default: false },
      { key: "altered_mentation", label_en: "Altered mentation (GCS < 15)", label_fa: "تغییر وضعیت ذهنی (GCS < ۱۵)", type: "boolean", default: false },
      { key: "systolic_bp_le_100", label_en: "Systolic BP ≤ 100", label_fa: "فشار سیستولیک ≤ ۱۰۰", type: "boolean", default: false },
    ],
  },
  {
    key: "sofa",
    name_en: "SOFA",
    name_fa: "SOFA",
    short_en: "Sequential organ failure assessment",
    short_fa: "ارزیابی متوالی نارسایی ارگان",
    fields: [
      { key: "pao2_fio2", label_en: "PaO₂/FiO₂ ratio", label_fa: "نسبت PaO₂/FiO₂", type: "number", min: 40, max: 600, default: 400 },
      { key: "platelets_10e3_ul", label_en: "Platelets (×10³/µL)", label_fa: "پلاکت (×۱۰³/µL)", type: "number", min: 1, max: 900, default: 200 },
      { key: "bilirubin_mg_dl", label_en: "Bilirubin (mg/dL)", label_fa: "بیلی‌روبین (mg/dL)", type: "number", min: 0, max: 60, step: 0.1, default: 0.9 },
      { key: "map_mmhg", label_en: "Mean arterial pressure", label_fa: "فشار شریانی متوسط", type: "number", min: 20, max: 160, default: 80 },
      { key: "gcs", label_en: "Glasgow Coma Scale", label_fa: "معیار کمای گلاسکو", type: "number", min: 3, max: 15, default: 15 },
      { key: "creatinine_mg_dl", label_en: "Creatinine (mg/dL)", label_fa: "کراتینین (mg/dL)", type: "number", min: 0.2, max: 20, step: 0.01, default: 1.0 },
    ],
  },
  {
    key: "apache2",
    name_en: "APACHE II",
    name_fa: "APACHE II",
    short_en: "ICU severity of disease classification",
    short_fa: "طبقه‌بندی شدت بیماری در ICU",
    fields: [
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 120, default: 60 },
      { key: "temperature_c", label_en: "Temperature (°C)", label_fa: "دما (°C)", type: "number", min: 25, max: 45, step: 0.1, default: 37 },
      { key: "mean_arterial_pressure", label_en: "Mean arterial pressure", label_fa: "فشار شریانی متوسط", type: "number", min: 20, max: 180, default: 80 },
      { key: "heart_rate", label_en: "Heart rate", label_fa: "ضربان قلب", type: "number", min: 20, max: 250, default: 80 },
      { key: "respiratory_rate", label_en: "Respiratory rate", label_fa: "تعداد تنفس", type: "number", min: 3, max: 70, default: 16 },
      { key: "oxygenation", label_en: "FiO₂ (fraction)", label_fa: "FiO₂ (کسر)", type: "number", min: 0.21, max: 1, step: 0.01, default: 0.21,
        help_en: "Room air is 0.21. The original score also uses PaO₂; this implementation takes FiO₂ only.",
        help_fa: "هوای اتاق ۰٫۲۱ است. نسخهٔ اصلی PaO₂ را هم می‌گیرد؛ این پیاده‌سازی فقط FiO₂ را می‌گیرد." },
      { key: "arterial_ph", label_en: "Arterial pH", label_fa: "pH شریانی", type: "number", min: 6.5, max: 8, step: 0.01, default: 7.40 },
      { key: "sodium_mmol_l", label_en: "Sodium (mmol/L)", label_fa: "سدیم (mmol/L)", type: "number", min: 100, max: 200, default: 140 },
      { key: "potassium_mmol_l", label_en: "Potassium (mmol/L)", label_fa: "پتاسیم (mmol/L)", type: "number", min: 1, max: 10, step: 0.1, default: 4.0 },
      { key: "creatinine_mg_dl", label_en: "Creatinine (mg/dL)", label_fa: "کراتینین (mg/dL)", type: "number", min: 0.2, max: 20, step: 0.01, default: 1.0 },
      { key: "haematocrit_pct", label_en: "Haematocrit (%)", label_fa: "هماتوکریت (٪)", type: "number", min: 10, max: 70, default: 42 },
      { key: "wbc_10e3_ul", label_en: "WBC (×10³/µL)", label_fa: "گلبول سفید (×۱۰³/µL)", type: "number", min: 0.1, max: 100, step: 0.1, default: 8 },
      { key: "gcs", label_en: "Glasgow Coma Scale", label_fa: "معیار کمای گلاسکو", type: "number", min: 3, max: 15, default: 15 },
      { key: "chronic_health", label_en: "Severe chronic organ insufficiency", label_fa: "نارسایی مزمن شدید ارگان", type: "boolean", default: false },
      { key: "acute_renal_failure", label_en: "Acute renal failure", label_fa: "نارسایی حاد کلیه", type: "boolean", default: false },
    ],
  },
  {
    key: "child-pugh",
    name_en: "Child-Pugh",
    name_fa: "Child-Pugh",
    short_en: "Cirrhosis severity",
    short_fa: "شدت سیروز",
    fields: [
      { key: "bilirubin_mg_dl", label_en: "Bilirubin (mg/dL)", label_fa: "بیلی‌روبین (mg/dL)", type: "number", min: 0.1, max: 60, step: 0.1, default: 1.2 },
      { key: "albumin_g_dl", label_en: "Albumin (g/dL)", label_fa: "آلبومین (g/dL)", type: "number", min: 1, max: 6, step: 0.1, default: 3.8 },
      { key: "inr", label_en: "INR", label_fa: "INR", type: "number", min: 0.5, max: 8, step: 0.05, default: 1.1 },
      { key: "ascites", label_en: "Ascites", label_fa: "آسیت", type: "select", default: "none", options: [
        { value: "none", label_en: "None", label_fa: "ندارد" },
        { value: "mild", label_en: "Mild / controlled", label_fa: "خفیف / کنترل‌شده" },
        { value: "severe", label_en: "Severe / refractory", label_fa: "شدید / مقاوم" },
      ] },
      { key: "encephalopathy", label_en: "Encephalopathy", label_fa: "آنسفالوپاتی", type: "select", default: "none", options: [
        { value: "none", label_en: "None", label_fa: "ندارد" },
        { value: "mild", label_en: "Grade 1–2", label_fa: "درجهٔ ۱–۲" },
        { value: "moderate", label_en: "Grade 3", label_fa: "درجهٔ ۳" },
        { value: "severe", label_en: "Grade 4", label_fa: "درجهٔ ۴" },
      ] },
    ],
  },
  {
    key: "meld",
    name_en: "MELD-Na",
    name_fa: "MELD-Na",
    short_en: "90-day mortality in end-stage liver disease",
    short_fa: "مرگ‌ومیر ۹۰ روزه در بیماری کبدی انتهایی",
    fields: [
      { key: "bilirubin_mg_dl", label_en: "Bilirubin (mg/dL)", label_fa: "بیلی‌روبین (mg/dL)", type: "number", min: 0.1, max: 60, step: 0.1, default: 2.0 },
      { key: "inr", label_en: "INR", label_fa: "INR", type: "number", min: 0.5, max: 8, step: 0.05, default: 1.4 },
      { key: "creatinine_mg_dl", label_en: "Creatinine (mg/dL)", label_fa: "کراتینین (mg/dL)", type: "number", min: 0.2, max: 15, step: 0.01, default: 1.0 },
      { key: "sodium_mmol_l", label_en: "Sodium (mmol/L)", label_fa: "سدیم (mmol/L)", type: "number", min: 100, max: 160, default: 137,
        help_en: "Leave at 137 for plain MELD; anything lower computes MELD-Na.", help_fa: "برای MELD ساده ۱۳۷ بگذارید؛ مقدار پایین‌تر MELD-Na را محاسبه می‌کند." },
      { key: "dialysis_in_last_week", label_en: "Dialysis in the last week", label_fa: "دیالیز در هفتهٔ گذشته", type: "boolean", default: false },
    ],
  },
  {
    key: "cockcroft-gault",
    name_en: "Cockcroft-Gault CrCl",
    name_fa: "کلیرانس Cockcroft-Gault",
    short_en: "Creatinine clearance for drug dosing",
    short_fa: "کلیرانس کراتینین برای دوزدهی",
    fields: [
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 120, default: 70 },
      { key: "weight_kg", label_en: "Actual body weight (kg)", label_fa: "وزن واقعی (kg)", type: "number", min: 20, max: 300, step: 0.5, default: 70 },
      { key: "creatinine_mg_dl", label_en: "Creatinine (mg/dL)", label_fa: "کراتینین (mg/dL)", type: "number", min: 0.2, max: 20, step: 0.01, default: 1.0 },
      { key: "sex", label_en: "Sex", label_fa: "جنسیت", type: "select", default: "male", options: [
        { value: "male", label_en: "Male", label_fa: "مرد" },
        { value: "female", label_en: "Female", label_fa: "زن" },
      ] },
    ],
  },
  {
    key: "corrected-calcium",
    name_en: "Corrected calcium",
    name_fa: "کلسیم تصحیح‌شده",
    short_en: "Albumin-corrected serum calcium",
    short_fa: "کلسیم سرم تصحیح‌شده با آلبومین",
    fields: [
      { key: "calcium_mg_dl", label_en: "Measured calcium (mg/dL)", label_fa: "کلسیم اندازه‌گیری‌شده (mg/dL)", type: "number", min: 2, max: 20, step: 0.1, default: 8.5 },
      { key: "albumin_g_dl", label_en: "Albumin (g/dL)", label_fa: "آلبومین (g/dL)", type: "number", min: 1, max: 6, step: 0.1, default: 3.5 },
    ],
  },
  {
    key: "anion-gap",
    name_en: "Anion gap",
    name_fa: "گپ آنیونی",
    short_en: "Serum anion gap for metabolic acidosis",
    short_fa: "گپ آنیونی سرم برای اسیدوز متابولیک",
    fields: [
      { key: "sodium_mmol_l", label_en: "Sodium (mmol/L)", label_fa: "سدیم (mmol/L)", type: "number", min: 100, max: 180, default: 140 },
      { key: "chloride_mmol_l", label_en: "Chloride (mmol/L)", label_fa: "کلراید (mmol/L)", type: "number", min: 60, max: 140, default: 102 },
      { key: "bicarbonate_mmol_l", label_en: "Bicarbonate (mmol/L)", label_fa: "بی‌کربنات (mmol/L)", type: "number", min: 2, max: 45, default: 24 },
    ],
  },
  {
    key: "osmolality",
    name_en: "Serum osmolality",
    name_fa: "اسمولالیتی سرم",
    short_en: "Calculated osmolality and the osmolal gap",
    short_fa: "اسمولالیتی محاسبه‌شده و گپ اسمولال",
    fields: [
      { key: "sodium_mmol_l", label_en: "Sodium (mmol/L)", label_fa: "سدیم (mmol/L)", type: "number", min: 100, max: 180, default: 140 },
      { key: "glucose_mg_dl", label_en: "Glucose (mg/dL)", label_fa: "گلوکز (mg/dL)", type: "number", min: 10, max: 1500, default: 90 },
      { key: "bun_mg_dl", label_en: "BUN (mg/dL)", label_fa: "اورهٔ خون (mg/dL)", type: "number", min: 1, max: 200, default: 14 },
      { key: "ethanol_mg_dl", label_en: "Ethanol (mg/dL)", label_fa: "اتانول (mg/dL)", type: "number", min: 0, max: 800, default: 0,
        help_en: "Leave at 0 when no ethanol level is available; the term is then omitted.", help_fa: "اگر سطح اتانول ندارید ۰ بگذارید؛ آن‌گاه جمله حذف می‌شود." },
      { key: "measured_osmolality", label_en: "Measured osmolality (mOsm/kg)", label_fa: "اسمولالیتی اندازه‌گیری‌شده", type: "number", min: 0, max: 500, default: 0,
        help_en: "A measured value is needed for the osmolal gap; 0 omits it.", help_fa: "برای گپ اسمولال مقدار اندازه‌گیری‌شده لازم است؛ ۰ آن را حذف می‌کند." },
    ],
  },
  {
    key: "qtc",
    name_en: "QTc",
    name_fa: "QTc",
    short_en: "Rate-corrected QT by four formulae",
    short_fa: "QT تصحیح‌شده با نرخ، با چهار فرمول",
    fields: [
      { key: "qt_ms", label_en: "QT (ms)", label_fa: "QT (میلی‌ثانیه)", type: "number", min: 100, max: 900, default: 400 },
      { key: "rr_ms", label_en: "RR (ms)", label_fa: "RR (میلی‌ثانیه)", type: "number", min: 200, max: 2500, default: 800,
        help_en: "From the same beat as the QT. RR 600 ms is 100 bpm.", help_fa: "از همان ضربان QT. RR برابر ۶۰۰ یعنی ۱۰۰ ضربه در دقیقه." },
      { key: "formula", label_en: "Formula", label_fa: "فرمول", type: "select", default: "bazett", options: [
        { value: "bazett", label_en: "Bazett", label_fa: "Bazett" },
        { value: "fridericia", label_en: "Fridericia", label_fa: "Fridericia" },
        { value: "framingham", label_en: "Framingham", label_fa: "Framingham" },
        { value: "hodges", label_en: "Hodges", label_fa: "Hodges" },
      ] },
    ],
  },
  {
    key: "apgar",
    name_en: "APGAR",
    name_fa: "APGAR",
    short_en: "Newborn condition at 1 and 5 minutes",
    short_fa: "وضعیت نوزاد در دقیقهٔ ۱ و ۵",
    fields: [
      { key: "heart_rate", label_en: "Heart rate", label_fa: "ضربان قلب", type: "select", default: "2", options: [
        { value: "0", label_en: "Absent", label_fa: "غایب" },
        { value: "1", label_en: "< 100", label_fa: "< ۱۰۰" },
        { value: "2", label_en: "≥ 100", label_fa: "≥ ۱۰۰" },
      ] },
      { key: "respiratory_effort", label_en: "Respiratory effort", label_fa: "تلاش تنفسی", type: "select", default: "2", options: [
        { value: "0", label_en: "Apnoeic", label_fa: "بی‌تنفس" },
        { value: "1", label_en: "Slow / irregular", label_fa: "کند / نامنظم" },
        { value: "2", label_en: "Good cry", label_fa: "گریهٔ خوب" },
      ] },
      { key: "muscle_tone", label_en: "Muscle tone", label_fa: "تون عضلانی", type: "select", default: "2", options: [
        { value: "0", label_en: "Flaccid", label_fa: "شل" },
        { value: "1", label_en: "Some flexion", label_fa: "فلکسیون جزئی" },
        { value: "2", label_en: "Active motion", label_fa: "حرکت فعال" },
      ] },
      { key: "reflex_irritability", label_en: "Reflex irritability", label_fa: "تحریک‌پذیری رفلکسی", type: "select", default: "2", options: [
        { value: "0", label_en: "No response", label_fa: "بدون پاسخ" },
        { value: "1", label_en: "Grimace", label_fa: "گریمیس" },
        { value: "2", label_en: "Cry / active cough", label_fa: "گریه / سرفهٔ فعال" },
      ] },
      { key: "colour", label_en: "Colour", label_fa: "رنگ", type: "select", default: "2", options: [
        { value: "0", label_en: "Blue / pale", label_fa: "کبود / پریدهرنگ" },
        { value: "1", label_en: "Acrocyanosis", label_fa: "آکروسیانوز" },
        { value: "2", label_en: "Completely pink", label_fa: "کاملاً صورتی" },
      ] },
    ],
  },
  {
    key: "timi-nstemi",
    name_en: "TIMI (NSTEMI)",
    name_fa: "TIMI (NSTEMI)",
    short_en: "Risk of events in unstable angina / NSTEMI",
    short_fa: "خطر رخداد در آنژین ناپایدار / NSTEMI",
    fields: [
      { key: "age_65_or_older", label_en: "Age ≥ 65", label_fa: "سن ≥ ۶۵", type: "boolean", default: false },
      { key: "cad_risk_factors_3_or_more", label_en: "≥ 3 CAD risk factors", label_fa: "≥ ۳ عامل خطر CAD", type: "boolean", default: false },
      { key: "known_cad_stenosis_50", label_en: "Known CAD stenosis ≥ 50%", label_fa: "تنگی ≥ ۵۰٪ شناخته‌شده", type: "boolean", default: false },
      { key: "acs_ecg_changes", label_en: "ECG changes", label_fa: "تغییرات نوار قلب", type: "boolean", default: false },
      { key: "aspirin_use_in_7_days", label_en: "Aspirin in the last 7 days", label_fa: "آسپرین در ۷ روز اخیر", type: "boolean", default: false },
      { key: "severe_angina_2_episodes_24h", label_en: "≥ 2 angina episodes in 24 h", label_fa: "≥ ۲ حملهٔ آنژین در ۲۴ ساعت", type: "boolean", default: false },
      { key: "st_deviation", label_en: "ST deviation ≥ 0.5 mm", label_fa: "انحراف ST ≥ ۰٫۵ میلی‌متر", type: "boolean", default: false },
      { key: "positive_marker", label_en: "Positive cardiac marker", label_fa: "مارکر قلبی مثبت", type: "boolean", default: false },
    ],
  },
  {
    key: "cha2ds2-va",
    name_en: "CHA₂DS₂-VA",
    name_fa: "CHA₂DS₂-VA",
    short_en: "2024 ESC stroke risk, sex category removed",
    short_fa: "خطر سکتهٔ ESC ۲۰۲۴، بدون مقولهٔ جنس",
    fields: [
      { key: "age", label_en: "Age", label_fa: "سن", type: "number", min: 18, max: 120, default: 70 },
      { key: "chf", label_en: "Heart failure", label_fa: "نارسایی قلبی", type: "boolean", default: false },
      { key: "hypertension", label_en: "Hypertension", label_fa: "فشار خون بالا", type: "boolean", default: false },
      { key: "diabetes", label_en: "Diabetes", label_fa: "دیابت", type: "boolean", default: false },
      { key: "stroke_tia", label_en: "Prior stroke/TIA", label_fa: "سابقه سکته/TIA", type: "boolean", default: false },
      { key: "vascular_disease", label_en: "Vascular disease", label_fa: "بیماری عروقی", type: "boolean", default: false },
    ],
  },
];

export function defaultsFor(calc: CalculatorDef): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of calc.fields) out[f.key] = f.default ?? (f.type === "boolean" ? false : "");
  return out;
}
