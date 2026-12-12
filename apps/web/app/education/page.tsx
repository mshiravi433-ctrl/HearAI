"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useLang } from "@/components/LangProvider";
import { PageHeader, Disclaimer } from "@/components/ui";
import { IconArrow, IconCheck, IconGrad, IconX } from "@/components/Icons";

type Question = {
  q_en: string;
  q_fa: string;
  options_en: string[];
  options_fa: string[];
  answer: number;
  explain_en: string;
  explain_fa: string;
};

const QUIZ: Question[] = [
  {
    q_en: "A 78-year-old woman with atrial fibrillation has a CHA₂DS₂-VASc of 3. What is the guideline-recommended management?",
    q_fa: "خانم ۷۸ ساله با فیبریلاسیون دهلیزی، CHA₂DS₂-VASc برابر ۳ دارد. مدیریت توصیه‌شده چیست؟",
    options_en: ["No anticoagulation needed", "Start oral anticoagulation unless contraindicated", "Only add aspirin", "Cardiovert immediately"],
    options_fa: ["نیازی به ضدانعقاد نیست", "شروع ضدانعقاد خوراکی در صورت نبود منع", "فقط آسپرین اضافه شود", "همین حالا کاردیوورژن"],
    answer: 1,
    explain_en: "CHA₂DS₂-VASc ≥ 2 in women is a class I indication for oral anticoagulation unless contraindicated. A DOAC is preferred over warfarin in non-valvular AF.",
    explain_fa: "CHA₂DS₂-VASc ≥ ۲ در زنان اندیکاسیون کلاس I برای ضدانعقاد خوراکی است. در AF غیردریچه‌ای DOAC بر وارفارین ترجیح دارد.",
  },
  {
    q_en: "Which 4 drug classes form the four pillars of GDMT in HFrEF?",
    q_fa: "کدام ۴ گروه دارویی چهار ستون اصلی GDMT در HFrEF هستند؟",
    options_en: ["ACEi, statin, nitrate, aspirin", "ARNI/ACEi/ARB, beta-blocker, MRA, SGLT2 inhibitor", "Digoxin, diuretic, amiodarone, warfarin", "Aspirin, PPI, nitrate, ranolazine"],
    options_fa: ["ACEi، استاتین، نیترات، آسپرین", "ARNI/ACEi/ARB، بتا-بلوکر، MRA، مهارکننده SGLT2", "دیگوکسین، دیورتیک، آمیودارون، وارفارین", "آسپرین، PPI، نیترات، رانولازین"],
    answer: 1,
    explain_en: "The four pillars are ARNI (or ACEi/ARB), evidence-based beta-blocker, MRA and SGLT2 inhibitor — each reduces mortality.",
    explain_fa: "چهار ستون شامل ARNI (یا ACEi/ARB)، بتا-بلوکر با شواهد، MRA و SGLT2i است — هر یک مرگ‌ومیر را کاهش می‌دهد.",
  },
  {
    q_en: "A patient on warfarin starts amiodarone. What is the most important immediate action?",
    q_fa: "بیماری تحت وارفارین، آمیودارون شروع می‌کند. مهم‌ترین اقدام فوری چیست؟",
    options_en: ["Increase warfarin dose", "Stop amiodarone", "Reduce warfarin dose and monitor INR weekly", "Switch to aspirin"],
    options_fa: ["افزایش دوز وارفارین", "قطع آمیودارون", "کاهش دوز وارفارین و پایش هفتگی INR", "تغییر به آسپرین"],
    answer: 2,
    explain_en: "Amiodarone inhibits CYP2C9 and can raise INR by up to 50%. Reduce the warfarin dose by 30–50% and check INR weekly for 4 weeks.",
    explain_fa: "آمیودارون CYP2C9 را مهار و INR را تا ۵۰٪ افزایش می‌دهد. کاهش ۳۰ تا ۵۰ درصدی دوز وارفارین و پایش هفتگی INR به مدت ۴ هفته.",
  },
  {
    q_en: "Which ECG finding on a routine 12-lead is an immediate emergency?",
    q_fa: "کدام یافته نوار قلب ۱۲ لید یک اورژانس فوری است؟",
    options_en: ["PR 160 ms", "QRS 95 ms", "ST elevation of 2 mm in V2–V3", "Mild T-wave flattening"],
    options_fa: ["PR ۱۶۰ میلی‌ثانیه", "QRS ۹۵ میلی‌ثانیه", "بالا رفتن ST به ۲ میلی‌متر در V2–V3", "کاهش خفیف موج T"],
    answer: 2,
    explain_en: "ST elevation in contiguous leads suggests an acute coronary occlusion (STEMI). Reperfusion is time-critical.",
    explain_fa: "بالا رفتن ST در لیدهای مجاور مطرح‌کننده انسداد حاد کرونر (STEMI) است. بازگشایی وابسته به زمان است.",
  },
  {
    q_en: "In suspected pulmonary embolism, what does a D-dimer test primarily do?",
    q_fa: "در شک به آمبولی ریه، D-dimer اساساً چه نقشی دارد؟",
    options_en: ["Confirms the diagnosis", "Rules out PE in low/intermediate probability", "Measures RV strain", "Replaces CT angiography"],
    options_fa: ["تشخیص را تأیید می‌کند", "PE را در احتمال پایین/متوسط رد می‌کند", "کشش بطن راست را می‌سنجد", "جایگزین CTPA است"],
    answer: 1,
    explain_en: "D-dimer has high sensitivity and low specificity: a negative result in a low/intermediate pretest probability can rule out PE, but a positive result cannot confirm it.",
    explain_fa: "D-dimer حساسیت بالا و ویژگی پایین دارد: نتیجه منفی در احتمال پیش‌آزمون پایین/متوسط می‌تواند PE را رد کند، اما نتیجه مثبت آن را تأیید نمی‌کند.",
  },
  {
    q_en: "A patient on spironolactone presents with K⁺ 6.2 mmol/L, PR 260 ms and QRS 140 ms. What is the immediate priority?",
    q_fa: "بیماری تحت اسپیرونولاکتون با K⁺ ۶٫۲، PR ۲۶۰ میلی‌ثانیه و QRS ۱۴۰ میلی‌ثانیه مراجعه می‌کند. اولویت فوری چیست؟",
    options_en: ["Repeat the potassium in 24 h", "IV calcium, then shift and remove potassium", "Stop the diuretic and observe", "Give a beta-blocker"],
    options_fa: ["تکرار پتاسیم در ۲۴ ساعت", "کلسیم وریدی، سپس جابه‌جایی و حذف پتاسیم", "قطع دیورتیک و مشاهده", "تجویز بتا-بلوکر"],
    answer: 1,
    explain_en: "Hyperkalaemia with conduction delay (long PR, wide QRS) is pre-arrest physiology. Give IV calcium immediately for membrane stabilisation, then insulin–glucose and removal. Do not wait for a repeat sample.",
    explain_fa: "هیپرکالمی با تأخیر هدایت (PR طولانی، QRS پهن) فیزیولوژی پیش از ایست قلبی است. کلسیم وریدی فوری برای تثبیت غشا، سپس انسولین-گلوکز و حذف. برای نمونه تکراری صبر نکنید.",
  },
  {
    q_en: "Which herbal product most dangerously reduces warfarin effect?",
    q_fa: "کدام فرآورده گیاهی خطرناک‌ترین کاهش اثر وارفارین را دارد؟",
    options_en: ["Licorice", "St John's wort", "Ginger", "Chamomile"],
    options_fa: ["شیرین‌بیان", "گل راعی (St John's wort)", "زنجبیل", "بابونه"],
    answer: 1,
    explain_en: "St John's wort induces CYP2C9 and P-glycoprotein, lowering INR and causing anticoagulation failure with thromboembolism. Licorice does the opposite — it causes pseudohyperaldosteronism and hypokalaemia.",
    explain_fa: "گل راعی CYP2C9 و P-gp را القا و INR را کاهش می‌دهد و شکست ضدانعقاد و ترومبوآمبولی می‌دهد. شیرین‌بیان برعکس عمل می‌کند — شبه‌هایپرآلدوسترونیسم و هیپوکالمی.",
  },
  {
    q_en: "In a patient with mechanical aortic valve, which anticoagulant must be used?",
    q_fa: "در بیمار با دریچه مکانیکی آئورت، کدام ضدانعقاد باید استفاده شود؟",
    options_en: ["Apixaban", "Rivaroxaban", "Warfarin (INR 2.5–3.5)", "Aspirin alone"],
    options_fa: ["آپیکسابان", "ریواروکسابان", "وارفارین (INR ۲٫۵ تا ۳٫۵)", "آسپرین تنها"],
    answer: 2,
    explain_en: "DOACs are contraindicated with mechanical valves (RE-ALIGN trial showed excess thromboembolism and bleeding). Warfarin with a target INR of 2.5–3.0 (up to 3.5 in mitral position) is mandatory.",
    explain_fa: "DOAC در دریچه مکانیکی منع مصرف دارد (مطالعه RE-ALIGN افزایش ترومبوآمبولی و خونریزی را نشان داد). وارفارین با هدف INR ۲٫۵ تا ۳٫۰ (تا ۳٫۵ در موقعیت میترال) الزامی است.",
  },
  {
    q_en: "Which AF patient should NOT receive a calcium-channel blocker for rate control?",
    q_fa: "کدام بیمار AF نباید برای کنترل ضربان بلاکر کانال کلسیم بگیرد؟",
    options_en: ["A patient with LVEF 60%", "A patient with LVEF 30%", "A patient with hypertension", "A patient with COPD"],
    options_fa: ["بیمار با LVEF ۶۰٪", "بیمار با LVEF ۳۰٪", "بیمار با پرفشاری خون", "بیمار با COPD"],
    answer: 1,
    explain_en: "Diltiazem and verapamil are negative inotropes and are contraindicated in HFrEF (LVEF < 40%). Use a beta-blocker or digoxin instead.",
    explain_fa: "دیلتیازم و وراپامیل اینوتروپ منفی‌اند و در HFrEF (LVEF کمتر از ۴۰٪) منع مصرف دارند. از بتا-بلوکر یا دیگوکسین استفاده کنید.",
  },
  {
    q_en: "Which finding on ECG requires immediate defibrillation rather than synchronised cardioversion?",
    q_fa: "کدام یافته ECG نیازمند دفیبریلاسیون فوری به‌جای کاردیوورژن سنکرون است؟",
    options_en: ["Atrial flutter with 2:1 block", "Polymorphic VT / VF", "Atrial fibrillation", "Stable monomorphic VT"],
    options_fa: ["فلاتر دهلیزی با بلوک ۲:۱", "VT پلی‌مورف / VF", "فیبریلاسیون دهلیزی", "VT مونومورف پایدار"],
    answer: 1,
    explain_en: "VF and polymorphic VT are shockable but cannot be synchronised — deliver an unsynchronised shock immediately. Synchronised cardioversion is for organised rhythms with a pulse.",
    explain_fa: "VF و VT پلی‌مورف شوک‌پذیرند اما قابل سنکرون نیستند — شوک غیرسنکرون فوری. کاردیوورژن سنکرون برای ریتم‌های منظم با نبض است.",
  },
  {
    q_en: "What is the most important determinant of stroke risk in AF?",
    q_fa: "مهم‌ترین عامل تعیین‌کننده خطر سکته در AF چیست؟",
    options_en: ["Heart rate", "CHA₂DS₂-VASc score", "Left atrial size", "Symptoms"],
    options_fa: ["ضربان قلب", "امتیاز CHA₂DS₂-VASc", "اندازه دهلیز چپ", "علائم"],
    answer: 1,
    explain_en: "Stroke risk is driven by clinical risk factors captured in CHA₂DS₂-VASc, not by the rhythm or rate. Anticoagulation is decided by that score, independent of rate control.",
    explain_fa: "خطر سکته را عوامل خطر بالینی در CHA₂DS₂-VASc تعیین می‌کنند، نه ریتم یا ضربان. ضدانعقاد بر اساس همان امتیاز و مستقل از کنترل ضربان تصمیم‌گیری می‌شود.",
  },
  {
    q_en: "Which procedure is preferred for a 78-year-old with severe symptomatic AS and high surgical risk?",
    q_fa: "برای بیمار ۷۸ ساله با AS شدید علامت‌دار و ریسک جراحی بالا کدام روش ترجیح دارد؟",
    options_en: ["SAVR", "TAVR", "Balloon valvuloplasty alone", "Medical therapy only"],
    options_fa: ["SAVR", "TAVR", "بالون والولوپلاستی تنها", "فقط درمان دارویی"],
    answer: 1,
    explain_en: "TAVR is preferred for age > 75 or high/intermediate surgical risk. Balloon valvuloplasty is only a bridge. Medical therapy alone does not change the prognosis of severe symptomatic AS.",
    explain_fa: "TAVR برای سن بالای ۷۵ یا ریسک بالا/متوسط ترجیح دارد. بالون والولوپلاستی فقط پل است. درمان دارویی تنها پیش‌آگهی AS شدید علامت‌دار را تغییر نمی‌دهد.",
  },
  {
    q_en: "After ROSC from cardiac arrest, which oxygen target should be used?",
    q_fa: "پس از ROSC در ایست قلبی، هدف اکسیژن چه باید باشد؟",
    options_en: ["SpO₂ 100%", "SpO₂ 94–98%", "No oxygen", "SpO₂ 85–90%"],
    options_fa: ["SpO₂ ۱۰۰٪", "SpO₂ ۹۴ تا ۹۸٪", "بدون اکسیژن", "SpO₂ ۸۵ تا ۹۰٪"],
    answer: 1,
    explain_en: "Target SpO₂ 94–98%. Hyperoxia increases reperfusion injury and is associated with worse outcomes; hypoxaemia is worse still.",
    explain_fa: "هدف SpO₂ ۹۴ تا ۹۸٪. هیپراکسی آسیب بازخون‌رسانی را افزایش و با پیامد بدتر همراه است؛ هیپوکسمی بدتر هم هست.",
  },
  {
    q_en: "Which drug should never be combined with vericiguat?",
    q_fa: "کدام دارو هرگز نباید با وریسیگوات ترکیب شود؟",
    options_en: ["A beta-blocker", "A nitrate or PDE5 inhibitor", "A statin", "An SGLT2 inhibitor"],
    options_fa: ["بتا-بلوکر", "نیترات یا مهارکننده PDE5", "استاتین", "مهارکننده SGLT2"],
    answer: 1,
    explain_en: "Vericiguat stimulates soluble guanylate cyclase; adding a nitrate or PDE5 inhibitor causes profound hypotension — a labelled contraindication.",
    explain_fa: "وریسیگوات sGC را تحریک می‌کند؛ افزودن نیترات یا مهارکننده PDE5 افت شدید فشار می‌دهد — منع مصرف برچسب‌شده.",
  },
  {
    q_en: "A healthy 30-year-old on no drugs has a QTc of 510 ms. What matters most?",
    q_fa: "جوان ۳۰ ساله سالم بدون دارو، QTc برابر ۵۱۰ میلی‌ثانیه دارد. مهم‌ترین نکته چیست؟",
    options_en: ["Nothing — QTc varies", "Screen for congenital long QT and family history of sudden death", "Start a beta-blocker immediately", "Repeat in one year"],
    options_fa: ["چیز مهمی نیست — QTc متغیر است", "بررسی QT طولانی مادرزادی و سابقه خانوادگی مرگ ناگهانی", "شروع فوری بتا-بلوکر", "تکرار در یک سال"],
    answer: 1,
    explain_en: "QTc > 500 ms in a young person without drugs suggests a congenital channelopathy. Take a family history of sudden death, check electrolytes, review the ECG, and refer for genetic/electrophysiology assessment.",
    explain_fa: "QTc بالای ۵۰۰ در جوان بدون دارو مطرح‌کننده کانالوپاتی مادرزادی است. سابقه خانوادگی مرگ ناگهانی، الکترولیت‌ها، بازبینی ECG و ارجاع برای ارزیابی ژنتیک/الکتروفیزیولوژی.",
  },
];

export default function EducationPage() {
  const { lang } = useLang();
  const fa = lang === "fa";
  const [index, setIndex] = useState(0);
  const [picked, setPicked] = useState<number | null>(null);
  const [score, setScore] = useState(0);
  const [done, setDone] = useState(false);

  const q = QUIZ[index];
  const options = fa ? q.options_fa : q.options_en;

  const choose = (i: number) => {
    if (picked !== null) return;
    setPicked(i);
    if (i === q.answer) setScore((s) => s + 1);
  };

  const next = () => {
    if (index + 1 >= QUIZ.length) {
      setDone(true);
      return;
    }
    setIndex((n) => n + 1);
    setPicked(null);
  };

  const reset = () => {
    setIndex(0);
    setPicked(null);
    setScore(0);
    setDone(false);
  };

  const progress = useMemo(() => Math.round(((index + (picked !== null ? 1 : 0)) / QUIZ.length) * 100), [index, picked]);

  return (
    <div className="animate-fade-up">
      <PageHeader
        breadcrumb={[
          { href: "/", label: fa ? "داشبورد" : "Dashboard" },
          { label: fa ? "آموزش" : "Education" },
        ]}
        eyebrow={fa ? "آموزش پزشکی" : "Medical education"}
        title={fa ? "آزمون و مرور بالینی" : "Clinical Quiz & Review"}
        description={
          fa
            ? "پرسش‌های چهارگزینه‌ای از گایدلاین‌ها با توضیح پاسخ. مناسب دانشجویان پزشکی و داروسازی."
            : "Guideline-based multiple-choice questions with explanations. For medical and pharmacy students."
        }
      />

      <div className="grid gap-4 lg:grid-cols-12">
        <div className="space-y-4 lg:col-span-8">
          <div className="glass p-5">
            <div className="flex items-center justify-between text-[11px] text-slate-500">
              <span>{fa ? "پیشرفت" : "Progress"}</span>
              <span className="tabular-nums">{progress}%</span>
            </div>
            <div className="mt-1.5 h-1.5 overflow-hidden rounded-full bg-white/10">
              <div className="h-full rounded-full bg-mint-400 transition-all" style={{ width: `${progress}%` }} />
            </div>

            {!done ? (
              <>
                <p className="mt-5 text-[11px] font-semibold uppercase tracking-wider text-mint-400">
                  {fa ? `سؤال ${index + 1} از ${QUIZ.length}` : `Question ${index + 1} of ${QUIZ.length}`}
                </p>
                <h2 className="mt-2 text-[15px] font-semibold leading-relaxed text-white">{fa ? q.q_fa : q.q_en}</h2>

                <div className="mt-4 space-y-2">
                  {options.map((opt, i) => {
                    const isAnswer = i === q.answer;
                    const isPicked = picked === i;
                    let cls = "border-white/10 bg-white/[0.02] hover:border-white/25";
                    if (picked !== null) {
                      if (isAnswer) cls = "border-mint-400/50 bg-mint-400/10";
                      else if (isPicked) cls = "border-coral-500/50 bg-coral-500/10";
                      else cls = "border-white/[0.06] bg-white/[0.01] opacity-60";
                    }
                    return (
                      <button
                        key={i}
                        onClick={() => choose(i)}
                        disabled={picked !== null}
                        className={`flex w-full items-center gap-2.5 rounded-xl border px-3.5 py-2.5 text-start text-[12.5px] text-slate-200 transition ${cls}`}
                      >
                        <span className="grid h-5 w-5 shrink-0 place-items-center rounded-full border border-white/15 text-[10px] text-slate-400">
                          {String.fromCharCode(65 + i)}
                        </span>
                        {opt}
                        {picked !== null && isAnswer && <IconCheck className="ms-auto h-4 w-4 text-mint-400" />}
                        {picked !== null && isPicked && !isAnswer && <IconX className="ms-auto h-4 w-4 text-coral-400" />}
                      </button>
                    );
                  })}
                </div>

                {picked !== null && (
                  <div className="mt-4 rounded-xl border border-mint-400/20 bg-mint-400/[0.05] p-3.5">
                    <p className="text-[11px] font-semibold uppercase tracking-wider text-mint-300">
                      {picked === q.answer ? (fa ? "درست" : "Correct") : fa ? "توضیح" : "Explanation"}
                    </p>
                    <p className="mt-1 text-[12.5px] leading-relaxed text-slate-300">
                      {fa ? q.explain_fa : q.explain_en}
                    </p>
                    <button onClick={next} className="btn-primary mt-3 !py-2 !text-xs">
                      {index + 1 >= QUIZ.length ? (fa ? "مشاهده نتیجه" : "See result") : fa ? "سؤال بعدی" : "Next question"}
                      <IconArrow className="h-3.5 w-3.5 flip-rtl" />
                    </button>
                  </div>
                )}
              </>
            ) : (
              <div className="py-6 text-center">
                <div className="mx-auto grid h-16 w-16 place-items-center rounded-2xl bg-mint-500/10 ring-1 ring-mint-400/25">
                  <IconGrad className="h-8 w-8 text-mint-400" />
                </div>
                <h2 className="mt-4 font-display text-xl font-semibold text-white">
                  {fa ? "آزمون تمام شد" : "Quiz complete"}
                </h2>
                <p className="mt-1 text-sm text-slate-400">
                  {fa ? "امتیاز شما" : "Your score"}: <span className="font-semibold text-mint-300">{score} / {QUIZ.length}</span>
                </p>
                <button onClick={reset} className="btn-ghost mt-4">{fa ? "تلاش دوباره" : "Retry"}</button>
              </div>
            )}
          </div>
        </div>

        <aside className="space-y-3 lg:col-span-4">
          <div className="glass p-5">
            <h3 className="text-[13px] font-semibold text-white">{fa ? "مسیرهای یادگیری" : "Learning paths"}</h3>
            <div className="mt-2.5 space-y-2">
              {[
                [fa ? "ECG پایه تا پیشرفته" : "ECG basics to advanced", "/ecg"],
                [fa ? "نارسایی قلبی و GDMT" : "Heart failure & GDMT", "/diseases/hfref"],
                [fa ? "فیبریلاسیون دهلیزی" : "Atrial fibrillation", "/diseases/af"],
                [fa ? "داروشناسی قلب" : "Cardiac pharmacology", "/drugs"],
                [fa ? "تداخل‌های پرخطر" : "High-risk interactions", "/interactions"],
                [fa ? "جزوه‌های تفصیلی" : "Detailed monographs", "/monographs"],
                [fa ? "عمل‌ها و پروسیجرها" : "Procedures & surgery", "/procedures"],
                [fa ? "تحلیل‌گر یکپارچه" : "Unified analyser", "/analyser"],
              ].map(([label, href]) => (
                <Link key={href} href={href} className="flex items-center justify-between rounded-lg border border-white/[0.06] bg-white/[0.02] px-3 py-2 text-[12px] text-slate-300 transition hover:border-mint-400/30 hover:text-mint-300">
                  {label}
                  <IconArrow className="h-3.5 w-3.5 flip-rtl" />
                </Link>
              ))}
            </div>
          </div>
          <div className="glass p-5">
            <h3 className="text-[13px] font-semibold text-white">{fa ? "چگونه یاد بگیریم" : "How to study"}</h3>
            <ul className="mt-2 space-y-1.5 text-[12px] leading-relaxed text-slate-400">
              <li>• {fa ? "هر بیماری را با علائم هشدار شروع کنید." : "Start each disease with its red flags."}</li>
              <li>• {fa ? "محاسبه‌گرها را با کیس واقعی تمرین کنید." : "Practise calculators with real cases."}</li>
              <li>• {fa ? "تداخل‌های major را حفظ کنید، نه حفظ طوطی‌وار همه را." : "Focus on major interactions, not rote lists."}</li>
            </ul>
          </div>
        </aside>
      </div>
      <Disclaimer />
    </div>
  );
}
