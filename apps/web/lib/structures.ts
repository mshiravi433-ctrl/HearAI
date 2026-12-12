/**
 * THE STRUCTURE LIST, WITH NO DEPENDENCIES.
 *
 * This list used to live inside HeartModel.tsx, next to the Three.js scene. It is
 * pure data, but importing it pulled the whole renderer into whatever imported
 * it — so the anatomy page's text atlas could not be shown until three.js had
 * loaded, and it was dead on any device without WebGL.
 *
 * The id is the contract: it is the same string used by the scene's meshes, by
 * `ATLAS_STRUCTURE_IDS` in lib/atlas.ts, by the scenario focus lists, and by the
 * keys of lib/atlas-detail.ts. `anatomy.test.mjs` and `atlas.test.mjs` pin those
 * four lists against each other, so an id cannot be added to one and forgotten
 * in another.
 */
export type Structure = {
  id: string;
  name_en: string;
  name_fa: string;
  note_en: string;
  note_fa: string;
};

export const STRUCTURES: Structure[] = [
  { id: "lv", name_en: "Left ventricle", name_fa: "بطن چپ", note_en: "Thick-walled cone forming the apex; ejects blood to the aorta. LVEF is measured here.", note_fa: "مخروط ضخیم‌دیوار که نوک قلب را می‌سازد؛ خون را به آئورت می‌راند. کسر جهشی در اینجا اندازه‌گیری می‌شود." },
  { id: "rv", name_en: "Right ventricle", name_fa: "بطن راست", note_en: "Crescent-shaped, wrapped around the anterior LV. Pumps deoxygenated blood to the pulmonary artery.", note_fa: "هلالی‌شکل، دور سطح قدامی بطن چپ پیچیده. خون بدون اکسیژن را به شریان ریوی می‌راند." },
  { id: "la", name_en: "Left atrium", name_fa: "دهلیز چپ", note_en: "Receives the four pulmonary veins; source of AF triggers at the pulmonary vein ostia.", note_fa: "چهار ورید ریوی را دریافت می‌کند؛ محل شروع محرک‌های AF در دهانه وریدهای ریوی." },
  { id: "ra", name_en: "Right atrium", name_fa: "دهلیز راست", note_en: "Receives the vena cavae and coronary sinus; contains the SA node.", note_fa: "وریدهای اجوف و سینوس کرونر را دریافت می‌کند؛ گره SA در آن قرار دارد." },
  { id: "aorta", name_en: "Aorta", name_fa: "آئورت", note_en: "Systemic outflow. Dissection usually begins in the ascending aorta just above the valve.", note_fa: "خروجی سیستمیک. دایسکشن معمولاً از آئورت صعودی بلافاصله بالای دریچه شروع می‌شود." },
  { id: "pa", name_en: "Pulmonary artery", name_fa: "شریان ریوی", note_en: "Carries blood to the lungs; site of embolic obstruction.", note_fa: "خون را به ریه می‌برد؛ محل انسداد آمبولیک." },
  { id: "mitral", name_en: "Mitral valve", name_fa: "دریچه میترال", note_en: "Left AV valve — stenosis is usually rheumatic; regurgitation can be degenerative.", note_fa: "دریچه دهلیزی-بطنی چپ — تنگی معمولاً روماتیسمی؛ بی‌کفایتی می‌تواند دژنراتیو باشد." },
  { id: "aortic", name_en: "Aortic valve", name_fa: "دریچه آئورت", note_en: "Tricuspid, three cusps. A bicuspid valve in 1–2% of people is the commonest congenital cardiac anomaly and the usual substrate for aortic stenosis before 60.", note_fa: "سه‌لتی با سه کاسپ. دریچه دولتی در ۱ تا ۲٪ افراد شایع‌ترین ناهنجاری مادرزادی قلبی و بستر معمول تنگی آئورت پیش از ۶۰ سالگی است." },
  { id: "pulmonary", name_en: "Pulmonary valve", name_fa: "دریچه ریوی", note_en: "Tricuspid, and the most anterior of the four valves — which is why it is the easiest to image and the hardest to injure.", note_fa: "سه‌لتی و قدامی‌ترین دریچه از چهار دریچه — به همین دلیل آسان‌ترین برای تصویربرداری و سخت‌ترین برای آسیب." },
  { id: "tricuspid", name_en: "Tricuspid valve", name_fa: "دریچه تریکوسپید", note_en: "Right AV valve; commonly involved in infective endocarditis in IV drug use.", note_fa: "دریچه دهلیزی-بطنی راست؛ در اندوکاردیت عفونی مصرف‌کنندگان تزریقی شایع است." },
  { id: "avnode", name_en: "AV node", name_fa: "گره AV", note_en: "The only electrical bridge between atria and ventricles — blockade causes AV block.", note_fa: "تنها پل الکتریکی بین دهلیز و بطن — مسدود شدن آن بلوک AV ایجاد می‌کند." },
  { id: "lad", name_en: "Left anterior descending (LAD)", name_fa: "شریان LAD", note_en: "Supplies the anterior wall and apex; occlusion causes a large anterior MI. The proximal LAD is the highest-risk single lesion in the heart.", note_fa: "دیواره قدامی و نوک قلب را خون‌رسانی می‌کند؛ انسداد آن سکته قلبی قدامی وسیع می‌دهد. تنگی پروگزیمال LAD پرخطرترین ضایعه تک‌رگه است." },
  { id: "lcx", name_en: "Left circumflex (LCx)", name_fa: "شریان سیرکومفلکس چپ", note_en: "Runs in the left AV groove; supplies the lateral and posterior wall. In left-dominant systems it also feeds the AV node.", note_fa: "در شیار AV چپ حرکت می‌کند؛ دیواره لترال و خلفی را خون‌رسانی می‌کند. در دمینانس چپ گره AV را هم تغذیه می‌کند." },
  { id: "rca", name_en: "Right coronary artery (RCA)", name_fa: "شریان کرونر راست", note_en: "Supplies the right ventricle and, in 80–85% of people, the inferior wall and SA/AV nodes. Occlusion causes inferior MI with bradycardia.", note_fa: "بطن راست و در ۸۰ تا ۸۵٪ افراد دیواره تحتانی و گره‌های SA/AV را خون‌رسانی می‌کند. انسداد آن سکته تحتانی با برادی‌کاردی می‌دهد." },
  { id: "sanode", name_en: "SA node", name_fa: "گره سینوسی", note_en: "The natural pacemaker, 60–100/min, at the junction of the SVC and the right atrium. Ischaemia here causes sick sinus syndrome.", note_fa: "پیسمیکر طبیعی، ۶۰ تا ۱۰۰ در دقیقه، در محل تلاقی SVC و دهلیز راست. ایسکمی این ناحیه سندرم گره سینوسی می‌دهد." },
  { id: "purkinje", name_en: "Purkinje network", name_fa: "شبکه پورکنژ", note_en: "Rapid conduction fibres that activate the ventricles from apex to base — the target of ablation for ventricular arrhythmias.", note_fa: "فیبرهای هدایت سریع که بطن‌ها را از نوک به قاعده فعال می‌کنند — هدف ابلیشن آریتمی‌های بطنی." },
  { id: "coronary-sinus", name_en: "Coronary sinus", name_fa: "سینوس کرونر", note_en: "Drains most of the heart's venous blood into the right atrium. It runs in the posterior left AV groove, and its anatomy is why a CRT lead can be threaded to the LV epicardium.", note_fa: "بیشتر خون وریدی قلب را به دهلیز راست می‌ریزد. در شیار AV چپ خلفی حرکت می‌کند و آناتومی آن دلیل امکان‌پذیری هدایت سیم CRT به اپی‌کارد بطن چپ است." },
  { id: "pericardium", name_en: "Pericardium", name_fa: "پریکارد", note_en: "The fibrous sac around the heart. Fluid accumulation here causes tamponade; inflammation causes pericarditis.", note_fa: "کیسه فیبری اطراف قلب. تجمع مایع تامپوناد و التهاب پریکاردیت ایجاد می‌کند." },
  { id: "papillary", name_en: "Papillary muscles & chordae", name_fa: "عضلات پاپیلری و کوردا", note_en: "Anchor the AV valve leaflets. Rupture after MI causes acute severe mitral regurgitation and pulmonary oedema.", note_fa: "برگچه‌های دریچه‌های دهلیزی-بطنی را نگه می‌دارند. پارگی پس از MI باعث بی‌کفایتی حاد شدید میترال و ادم ریه می‌شود." },
];

/**
 * Anatomical colours, not decoration: myocardium is a desaturated ox-blood red,
 * atria are thinner and paler, pulmonary circulation is venous blue, and the
 * coronary arteries are bright enough to follow against the muscle.
 */
