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
];

export function defaultsFor(calc: CalculatorDef): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  for (const f of calc.fields) out[f.key] = f.default ?? (f.type === "boolean" ? false : "");
  return out;
}
