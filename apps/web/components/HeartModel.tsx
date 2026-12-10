"use client";

/**
 * Procedural 3D heart atlas (Three.js).
 *
 * This is a *stylised anatomical model* built from primitives — it teaches
 * chamber/vessel relationships and conduction flow. It is NOT a clinical
 * reconstruction of any patient. Master Spec §7 (3D Atlas) requires a
 * licensed anatomical mesh with expert review before medical use.
 */

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import type { Lang } from "@/lib/i18n";

type Structure = {
  id: string;
  name_en: string;
  name_fa: string;
  note_en: string;
  note_fa: string;
};

export const STRUCTURES: Structure[] = [
  { id: "lv", name_en: "Left ventricle", name_fa: "بطن چپ", note_en: "Thick-walled pump; ejects blood to the aorta. LVEF is measured here.", note_fa: "پمپ ضخیم‌دیوار؛ خون را به آئورت می‌راند. کسر جهشی در اینجا اندازه‌گیری می‌شود." },
  { id: "rv", name_en: "Right ventricle", name_fa: "بطن راست", note_en: "Pumps deoxygenated blood to the pulmonary artery.", note_fa: "خون بدون اکسیژن را به شریان ریوی می‌راند." },
  { id: "la", name_en: "Left atrium", name_fa: "دهلیز چپ", note_en: "Receives pulmonary veins; source of AF triggers at the pulmonary vein ostia.", note_fa: "وریدهای ریوی را دریافت می‌کند؛ محل شروع محرک‌های AF در دهانه وریدهای ریوی." },
  { id: "ra", name_en: "Right atrium", name_fa: "دهلیز راست", note_en: "Receives the vena cavae; contains the SA node.", note_fa: "وریدهای اجوف را دریافت می‌کند؛ گره SA در آن قرار دارد." },
  { id: "aorta", name_en: "Aorta", name_fa: "آئورت", note_en: "Systemic outflow. Dissection usually begins in the ascending aorta.", note_fa: "خروجی سیستمیک. دایسکشن معمولاً از آئورت صعودی شروع می‌شود." },
  { id: "pa", name_en: "Pulmonary artery", name_fa: "شریان ریوی", note_en: "Carries blood to the lungs; site of embolic obstruction.", note_fa: "خون را به ریه می‌برد؛ محل انسداد آمبولیک." },
  { id: "mitral", name_en: "Mitral valve", name_fa: "دریچه میترال", note_en: "Left AV valve — stenosis is usually rheumatic; regurgitation can be degenerative.", note_fa: "دریچه دهلیزی-بطنی چپ — تنگی معمولاً روماتیسمی؛ بی‌کفایتی می‌تواند دژنراتیو باشد." },
  { id: "tricuspid", name_en: "Tricuspid valve", name_fa: "دریچه تریکوسپید", note_en: "Right AV valve; commonly involved in infective endocarditis in IV drug use.", note_fa: "دریچه دهلیزی-بطنی راست؛ در اندوکاردیت عفونی مصرف‌کنندگان تزریقی شایع است." },
  { id: "avnode", name_en: "AV node", name_fa: "گره AV", note_en: "The only electrical bridge between atria and ventricles — blockade causes AV block.", note_fa: "تنها پل الکتریکی بین دهلیز و بطن — مسدود شدن آن بلوک AV ایجاد می‌کند." },
  { id: "lad", name_en: "Left anterior descending (LAD)", name_fa: "شریان LAD", note_en: "Supplies the anterior wall and apex; occlusion causes a large anterior MI. The proximal LAD is the highest-risk single lesion in the heart.", note_fa: "دیواره قدامی و نوک قلب را خون‌رسانی می‌کند؛ انسداد آن سکته قلبی قدامی وسیع می‌دهد. تنگی پروگزیمال LAD پرخطرترین ضایعه تک‌رگه است." },
  { id: "lcx", name_en: "Left circumflex (LCx)", name_fa: "شریان سیرکومفلکس چپ", note_en: "Runs in the AV groove; supplies the lateral and posterior wall. Dominance determines whether it feeds the AV node and inferior wall.", note_fa: "در شیار AV حرکت می‌کند؛ دیواره لترال و خلفی را خون‌رسانی می‌کند. نوع دمینانس تعیین می‌کند گره AV و دیواره تحتانی از آن تغذیه شوند." },
  { id: "rca", name_en: "Right coronary artery (RCA)", name_fa: "شریان کرونر راست", note_en: "Supplies the right ventricle and, in 80–85% of people, the inferior wall and SA/AV nodes. Occlusion causes inferior MI with bradycardia.", note_fa: "بطن راست و در ۸۰ تا ۸۵٪ افراد دیواره تحتانی و گره‌های SA/AV را خون‌رسانی می‌کند. انسداد آن سکته تحتانی با برادی‌کاردی می‌دهد." },
  { id: "sanode", name_en: "SA node", name_fa: "گره سینوسی", note_en: "The natural pacemaker, 60–100/min, in the upper right atrium at the RCA/LCx junction. Ischaemia here causes sick sinus syndrome.", note_fa: "پیسمیکر طبیعی، ۶۰ تا ۱۰۰ در دقیقه، در دهلیز راست فوقانی. ایسکمی این ناحیه سندرم گره سینوسی می‌دهد." },
  { id: "purkinje", name_en: "Purkinje network", name_fa: "شبکه پورکنژ", note_en: "Rapid conduction fibres that activate the ventricles from apex to base — the target of ablation for ventricular arrhythmias.", note_fa: "فیبرهای هدایت سریع که بطن‌ها را از نوک به قاعده فعال می‌کنند — هدف ابلیشن آریتمی‌های بطنی." },
  { id: "pericardium", name_en: "Pericardium", name_fa: "پریکارد", note_en: "The fibrous sac around the heart. Fluid accumulation here causes tamponade; inflammation causes pericarditis.", note_fa: "کیسه فیبری اطراف قلب. تجمع مایع تامپوناد و التهاب پریکاردیت ایجاد می‌کند." },
  { id: "papillary", name_en: "Papillary muscles & chordae", name_fa: "عضلات پاپیلری و کوردا", note_en: "Anchor the mitral and tricuspid leaflets. Rupture after MI causes acute severe mitral regurgitation and pulmonary oedema.", note_fa: "برگچه‌های میترال و تریکوسپید را نگه می‌دارند. پارگی پس از MI باعث بی‌کفایتی حاد شدید میترال و ادم ریه می‌شود." },
];

const COLORS: Record<string, number> = {
  lv: 0xd9584a,
  rv: 0xc4705f,
  la: 0xb8577f,
  ra: 0x8f5f9c,
  aorta: 0xe06a5c,
  pa: 0x5b8fc9,
  mitral: 0xf0dcae,
  tricuspid: 0xd8c8a0,
  avnode: 0xf5c04f,
  lad: 0xe0776a,
  lcx: 0xd95f8f,
  rca: 0x9c6ad9,
  sanode: 0x66e3b8,
  purkinje: 0x8ef0c8,
  pericardium: 0x94a3b8,
  papillary: 0xe8b4a0,
};

/**
 * Pathology overlays: each scenario highlights the structures that are
 * affected and suppresses the ones that are not, so the learner sees the
 * anatomy *through* the disease rather than next to it.
 */
export const SCENARIOS: {
  id: string;
  label_en: string;
  label_fa: string;
  focus: string[];
  note_en: string;
  note_fa: string;
}[] = [
  {
    id: "anterior-mi",
    label_en: "Anterior STEMI",
    label_fa: "STEMI قدامی",
    focus: ["lad", "lv", "papillary"],
    note_en:
      "Proximal LAD occlusion. Look at the LAD territory (anterior wall + apex) and at the papillary muscles — rupture causes acute mitral regurgitation.",
    note_fa:
      "انسداد پروگزیمال LAD. به قلمرو LAD (دیواره قدامی و نوک) و عضلات پاپیلری نگاه کنید — پارگی آن‌ها بی‌کفایتی حاد میترال می‌دهد.",
  },
  {
    id: "inferior-mi",
    label_en: "Inferior STEMI",
    label_fa: "STEMI تحتانی",
    focus: ["rca", "avnode", "rv"],
    note_en:
      "RCA occlusion. AV-node ischaemia explains bradycardia and heart block; RV involvement explains hypotension that responds to fluids, not nitrates.",
    note_fa:
      "انسداد RCA. ایسکمی گره AV برادی‌کاردی و بلوک قلبی را توضیح می‌دهد؛ درگیری RV افت فشاری پاسخ‌دهنده به مایع (نه نیترات) را توضیح می‌دهد.",
  },
  {
    id: "lateral-mi",
    label_en: "Lateral ischaemia (LCx)",
    label_fa: "ایسکمی لترال (LCx)",
    focus: ["lcx", "la"],
    note_en:
      "LCx occlusion is often electrically silent on the standard 12-lead — suspect it with isolated lateral ST changes or a posterior pattern (tall R in V1).",
    note_fa:
      "انسداد LCx اغلب در ۱۲ لید استاندارد بی‌صدا است — با تغییرات ST لترال منفرد یا الگوی خلفی (R بلند در V1) به آن شک کنید.",
  },
  {
    id: "tamponade",
    label_en: "Cardiac tamponade",
    label_fa: "تامپوناد قلبی",
    focus: ["pericardium", "rv", "ra"],
    note_en:
      "Fluid in the pericardial sac compresses the low-pressure right chambers first, so hypotension precedes pulmonary oedema. Pericardiocentesis is curative.",
    note_fa:
      "مایع در کیسه پریکارد ابتدا حفرات راست کم‌فشار را می‌فشارد، بنابراین افت فشار قبل از ادم ریه رخ می‌دهد. پریکاردیوسنتز شفابخش است.",
  },
  {
    id: "complete-heart-block",
    label_en: "Complete heart block",
    label_fa: "بلوک کامل قلبی",
    focus: ["avnode", "sanode", "purkinje"],
    note_en:
      "Atria and ventricles beat independently. The escape rhythm is slow and the patient may need pacing — the conduction system is the whole story here.",
    note_fa:
      "دهلیز و بطن مستقل می‌تپند. ریتم فرار کند است و بیمار ممکن است نیاز به پیسینگ داشته باشد — در اینجا همه ماجرا سیستم هدایت است.",
  },
  {
    id: "af",
    label_en: "Atrial fibrillation",
    label_fa: "فیبریلاسیون دهلیزی",
    focus: ["la", "ra"],
    note_en:
      "Chaotic atrial activation, usually triggered at the pulmonary vein ostia into the left atrium. The appendage is where 90% of thrombi form — the target of LAAO.",
    note_fa:
      "فعال‌سازی آشفته دهلیزی، معمولاً با شروع از دهانه وریدهای ریوی در دهلیز چپ. ۹۰٪ ترومبوس‌ها در زائده تشکیل می‌شوند — هدف LAAO.",
  },
  {
    id: "hfref",
    label_en: "Dilated HFrEF",
    label_fa: "HFrEF گشادشده",
    focus: ["lv", "mitral", "papillary"],
    note_en:
      "A dilated, spherical LV pulls the papillary muscles apart (tethering) and distorts the mitral annulus — functional MR is a ventricular problem, not a valve problem.",
    note_fa:
      "بطن چپ گشاد و کروی، عضلات پاپیلری را از هم می‌کشد (tethering) و آنولوس میترال را بدشکل می‌کند — MR عملکردی مشکل بطن است، نه دریچه.",
  },
  {
    id: "aortic-dissection",
    label_en: "Aortic dissection",
    label_fa: "دایسکشن آئورت",
    focus: ["aorta"],
    note_en:
      "An intimal tear in the ascending aorta propagates distally. Coronary involvement causes MI, and a false lumen can rupture into the pericardium to cause tamponade.",
    note_fa:
      "پارگی اینتیما در آئورت صعودی به سمت دیستال پیشرفت می‌کند. درگیری کرونر MI می‌دهد و لومن کاذب می‌تواند به پریکارد پاره و تامپوناد ایجاد کند.",
  },
];

export function HeartModel({
  lang,
  initialScenario = null,
  initialFocus = null,
  initialLabel = null,
}: {
  lang: Lang;
  /** Overlay scenario id to open on mount (from a disease page deep link). */
  initialScenario?: string | null;
  /** Structure ids to highlight when no scenario overlay exists. */
  initialFocus?: string[] | null;
  /** Human label of the referring disease, shown above the note card. */
  initialLabel?: string | null;
}) {
  const mountRef = useRef<HTMLDivElement>(null);
  const stateRef = useRef<{
    renderer?: THREE.WebGLRenderer;
    scene?: THREE.Scene;
    camera?: THREE.PerspectiveCamera;
    frame?: number;
    group?: THREE.Group;
    meshes: Record<string, THREE.Object3D[]>;
    materials: Map<THREE.Material, { color: number; opacity: number }>;
    rotate: boolean;
  }>({ meshes: {}, materials: new Map(), rotate: true });
  const [active, setActive] = useState<string | null>(null);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [rotate, setRotate] = useState(true);
  const [section, setSection] = useState(false);
  const [scenario, setScenario] = useState<string | null>(initialScenario);
  // A disease may target precise structures without having its own overlay
  // (e.g. HFpEF -> LV + LA). That focus is applied when no scenario is set.
  const [diseaseFocus, setDiseaseFocus] = useState<string[] | null>(initialFocus);
  const [diseaseLabel, setDiseaseLabel] = useState<string | null>(initialLabel);
  const [error, setError] = useState(false);

  // Build scene once
  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      setError(true);
      return;
    }
    const width = mount.clientWidth;
    const height = mount.clientHeight;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.setSize(width, height);
    mount.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100);
    camera.position.set(3.4, 2.2, 5.2);
    camera.lookAt(0, 0.2, 0);

    scene.add(new THREE.HemisphereLight(0xdfe8ff, 0x1a2233, 1.1));
    const key = new THREE.DirectionalLight(0xffffff, 2.1);
    key.position.set(4, 6, 5);
    scene.add(key);
    const rim = new THREE.DirectionalLight(0x66e3b8, 0.9);
    rim.position.set(-5, 1, -4);
    scene.add(rim);

    const group = new THREE.Group();
    scene.add(group);

    const materials = new Map<THREE.Material, { color: number; opacity: number }>();
    const store = (id: string, obj: THREE.Object3D) => {
      const next = [...(stateRef.current.meshes[id] ?? []), obj];
      stateRef.current.meshes[id] = next;
      obj.traverse((child) => {
        const mesh = child as THREE.Mesh;
        if (mesh.isMesh) {
          mesh.userData.structureId = id;
          const mat = mesh.material as THREE.MeshStandardMaterial;
          materials.set(mat, { color: COLORS[id] ?? 0xcccccc, opacity: mat.opacity });
        }
      });
      return obj;
    };

    const sph = (r: number, x: number, y: number, z: number, sx = 1, sy = 1, sxz = 1) => {
      const m = new THREE.Mesh(
        new THREE.SphereGeometry(r, 48, 32),
        new THREE.MeshStandardMaterial({
          color: COLORS.lv,
          roughness: 0.42,
          metalness: 0.08,
          transparent: true,
          opacity: 0.96,
        }),
      );
      if (!materials.has(m.material as THREE.Material)) {
        materials.set(m.material as THREE.Material, { color: COLORS.lv, opacity: 0.96 });
      }
      m.position.set(x, y, z);
      m.scale.set(sx, sy, sxz);
      return m;
    };

    // ---------------------------------------------------------------- chambers
    const lv = new THREE.Group();
    const lvBody = sph(1.02, 0, -0.18, 0.1, 1.0, 1.34, 0.92);
    (lvBody.material as THREE.MeshStandardMaterial).color.setHex(COLORS.lv);
    lv.add(lvBody);
    const lvApex = sph(0.5, 0, -1.42, 0.16, 0.78, 1.05, 0.8);
    (lvApex.material as THREE.MeshStandardMaterial).color.setHex(COLORS.lv);
    lv.add(lvApex);
    store("lv", lv);
    group.add(lv);

    const rv = new THREE.Group();
    const rvBody = sph(0.86, 0.95, -0.12, 0.24, 0.9, 1.28, 0.86);
    (rvBody.material as THREE.MeshStandardMaterial).color.setHex(COLORS.rv);
    rvBody.rotation.z = -0.12;
    rv.add(rvBody);
    const rvApex = sph(0.42, 0.86, -1.35, 0.3, 0.8, 1.0, 0.78);
    (rvApex.material as THREE.MeshStandardMaterial).color.setHex(COLORS.rv);
    rv.add(rvApex);
    store("rv", rv);
    group.add(rv);

    const la = new THREE.Group();
    const laBody = sph(0.58, -0.34, 1.24, -0.1, 1.0, 0.82, 0.95);
    (laBody.material as THREE.MeshStandardMaterial).color.setHex(COLORS.la);
    la.add(laBody);
    store("la", la);
    group.add(la);

    const ra = new THREE.Group();
    const raBody = sph(0.55, 0.62, 1.22, 0.36, 0.95, 0.85, 0.9);
    (raBody.material as THREE.MeshStandardMaterial).color.setHex(COLORS.ra);
    ra.add(raBody);
    const svc = new THREE.Mesh(
      new THREE.CylinderGeometry(0.17, 0.2, 1.0, 24),
      new THREE.MeshStandardMaterial({ color: 0x5b74d6, roughness: 0.5, transparent: true, opacity: 0.95 }),
    );
    svc.position.set(0.68, 1.86, 0.4);
    svc.rotation.z = -0.1;
    materials.set(svc.material as THREE.Material, { color: 0x5b74d6, opacity: 0.95 });
    ra.add(svc);
    store("ra", ra);
    group.add(ra);

    // ---------------------------------------------------------------- valves
    const disc = (r: number, color: number, x: number, y: number, z: number, rx: number) => {
      const mesh = new THREE.Mesh(
        new THREE.TorusGeometry(r, 0.055, 10, 40),
        new THREE.MeshStandardMaterial({ color, roughness: 0.35, metalness: 0.25 }),
      );
      mesh.position.set(x, y, z);
      mesh.rotation.x = rx;
      return mesh;
    };
    const mitral = new THREE.Group();
    mitral.add(disc(0.42, COLORS.mitral, -0.26, 0.62, 0.03, Math.PI / 2.1));
    store("mitral", mitral);
    group.add(mitral);

    const tricuspid = new THREE.Group();
    tricuspid.add(disc(0.4, COLORS.tricuspid, 0.68, 0.6, 0.32, Math.PI / 2.1));
    store("tricuspid", tricuspid);
    group.add(tricuspid);

    // ---------------------------------------------------------------- vessels
    const vessel = (pts: [number, number, number][], r: number, color: number) => {
      const curve = new THREE.CatmullRomCurve3(pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)));
      const mesh = new THREE.Mesh(
        new THREE.TubeGeometry(curve, 64, r, 20, false),
        new THREE.MeshStandardMaterial({ color, roughness: 0.4, metalness: 0.1 }),
      );
      return mesh;
    };

    const aorta = new THREE.Group();
    const aortaTube = vessel(
      [
        [-0.1, 0.72, 0.0],
        [-0.12, 1.5, -0.02],
        [0.02, 2.28, -0.16],
        [0.2, 2.72, -0.4],
        [-0.5, 2.7, -0.7],
      ],
      0.27,
      COLORS.aorta,
    );
    aorta.add(aortaTube);
    store("aorta", aorta);
    group.add(aorta);

    const pa = new THREE.Group();
    const paTube = vessel(
      [
        [0.72, 0.74, 0.34],
        [0.86, 1.5, 0.3],
        [0.8, 2.0, 0.06],
        [1.18, 2.28, -0.12],
      ],
      0.22,
      COLORS.pa,
    );
    pa.add(paTube);
    store("pa", pa);
    group.add(pa);

    // Coronary artery (LAD) — sits on the anterior LV
    const lad = new THREE.Group();
    const ladTube = vessel(
      [
        [-0.5, 0.62, 0.72],
        [-0.34, 0.1, 0.9],
        [-0.16, -0.6, 0.86],
        [-0.02, -1.24, 0.6],
      ],
      0.065,
      COLORS.lad,
    );
    lad.add(ladTube);
    for (const [x, y, z] of [[-0.46, 0.36, 0.82], [-0.26, -0.24, 0.9], [-0.18, -0.9, 0.72]]) {
      const branch = vessel([[x, y, z], [x - 0.3, y + 0.02, z - 0.18]], 0.038, COLORS.lad);
      lad.add(branch);
    }
    store("lad", lad);
    group.add(lad);

    // ------------------------------------------------------ full coronary tree
    // LCx — runs in the left AV groove, lateral to the LV
    const lcx = new THREE.Group();
    const lcxTube = vessel(
      [
        [-0.52, 0.6, 0.44],
        [-0.86, 0.3, 0.22],
        [-1.02, -0.1, -0.12],
        [-0.92, -0.5, -0.42],
      ],
      0.055,
      COLORS.lcx,
    );
    lcx.add(lcxTube);
    for (const [x, y, z] of [[-0.92, 0.12, 0.08], [-0.98, -0.28, -0.28]]) {
      lcx.add(vessel([[x, y, z], [x - 0.24, y - 0.16, z - 0.2]], 0.03, COLORS.lcx));
    }
    store("lcx", lcx);
    group.add(lcx);

    // RCA — courses in the right AV groove toward the crux
    const rca = new THREE.Group();
    const rcaTube = vessel(
      [
        [0.28, 0.82, 0.5],
        [0.72, 0.62, 0.62],
        [1.06, 0.12, 0.5],
        [1.12, -0.42, 0.2],
      ],
      0.06,
      COLORS.rca,
    );
    rca.add(rcaTube);
    // conus + RV marginal branches
    for (const [x, y, z] of [[0.55, 0.6, 0.66], [1.02, 0.0, 0.54], [1.1, -0.5, 0.28]]) {
      rca.add(vessel([[x, y, z], [x + 0.16, y - 0.18, z - 0.06]], 0.028, COLORS.rca));
    }
    store("rca", rca);
    group.add(rca);

    // ------------------------------------------------ conduction: SA -> AV -> His
    const sanode = new THREE.Group();
    const saMesh = new THREE.Mesh(
      new THREE.SphereGeometry(0.085, 22, 16),
      new THREE.MeshStandardMaterial({
        color: COLORS.sanode,
        emissive: COLORS.sanode,
        emissiveIntensity: 0.9,
        roughness: 0.3,
      }),
    );
    saMesh.position.set(0.52, 1.5, 0.34);
    sanode.add(saMesh);
    // internodal pathway arc from SA to AV node
    sanode.add(
      vessel(
        [
          [0.5, 1.44, 0.34],
          [0.42, 1.02, 0.36],
          [0.3, 0.66, 0.28],
        ],
        0.018,
        COLORS.sanode,
      ),
    );
    store("sanode", sanode);
    group.add(sanode);

    // Purkinje fan — apex-up activation
    const purkinje = new THREE.Group();
    const purkinjeMat = new THREE.MeshStandardMaterial({
      color: COLORS.purkinje,
      emissive: COLORS.purkinje,
      emissiveIntensity: 0.55,
      roughness: 0.4,
      transparent: true,
      opacity: 0.85,
    });
    for (let i = 0; i < 7; i += 1) {
      const a = (i / 7) * Math.PI * 1.5 - Math.PI * 0.75;
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.18, -0.2, 0.2),
        new THREE.Vector3(Math.sin(a) * 0.55, -0.85 + i * 0.05, Math.cos(a) * 0.5),
        new THREE.Vector3(Math.sin(a) * 0.78, -1.42, Math.cos(a) * 0.62),
      ]);
      const fib = new THREE.Mesh(new THREE.TubeGeometry(curve, 28, 0.016, 8, false), purkinjeMat);
      purkinje.add(fib);
    }
    materials.set(purkinjeMat, { color: COLORS.purkinje, opacity: 0.85 });
    store("purkinje", purkinje);
    group.add(purkinje);

    // ------------------------------------------------------------- pericardium
    // A thin translucent shell that can be toggled to explain tamponade.
    const pericardium = new THREE.Group();
    const sacMesh = new THREE.Mesh(
      new THREE.SphereGeometry(1.92, 48, 32),
      new THREE.MeshStandardMaterial({
        color: COLORS.pericardium,
        roughness: 0.75,
        transparent: true,
        opacity: 0.075,
        side: THREE.DoubleSide,
        depthWrite: false,
      }),
    );
    sacMesh.scale.set(1.0, 1.18, 0.92);
    sacMesh.position.set(0, -0.12, 0.05);
    pericardium.add(sacMesh);
    materials.set(sacMesh.material as THREE.Material, { color: COLORS.pericardium, opacity: 0.075 });
    store("pericardium", pericardium);
    group.add(pericardium);

    // -------------------------------------------------- papillary & chordae
    const papillary = new THREE.Group();
    for (const [x, y, z, s2] of [
      [-0.34, -0.28, 0.4, 1.0],
      [0.22, -0.3, 0.38, 0.9],
    ]) {
      const muscle = new THREE.Mesh(
        new THREE.CapsuleGeometry(0.075, 0.24, 8, 16),
        new THREE.MeshStandardMaterial({ color: COLORS.papillary, roughness: 0.55 }),
      );
      muscle.position.set(x, y, z);
      muscle.scale.setScalar(s2);
      papillary.add(muscle);
      for (const dx of [-0.06, 0, 0.06]) {
        papillary.add(
          vessel(
            [
              [x + dx * 0.4, y + 0.14, z],
              [x + dx, y + 0.62, z + 0.02],
            ],
            0.006,
            COLORS.papillary,
          ),
        );
      }
    }
    store("papillary", papillary);
    group.add(papillary);

    // AV node — conduction system highlight
    const avnode = new THREE.Group();
    const node = new THREE.Mesh(
      new THREE.SphereGeometry(0.1, 24, 18),
      new THREE.MeshStandardMaterial({ color: COLORS.avnode, emissive: 0xf5c04f, emissiveIntensity: 0.85, roughness: 0.3 }),
    );
    node.position.set(0.24, 0.56, 0.22);
    avnode.add(node);
    const his = new THREE.Mesh(
      new THREE.CylinderGeometry(0.028, 0.028, 0.5, 12),
      new THREE.MeshStandardMaterial({ color: COLORS.avnode, emissive: 0xf5c04f, emissiveIntensity: 0.7 }),
    );
    his.position.set(0.22, 0.3, 0.22);
    avnode.add(his);
    store("avnode", avnode);
    group.add(avnode);

    stateRef.current = { ...stateRef.current, renderer, scene, camera, group, materials };

    // --------------------------------------------------------------- interaction
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    const onDown = (e: PointerEvent) => {
      dragging = true;
      lastX = e.clientX;
      lastY = e.clientY;
      renderer.domElement.setPointerCapture(e.pointerId);
    };
    const onMove = (e: PointerEvent) => {
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      lastX = e.clientX;
      lastY = e.clientY;
      group.rotation.y += dx * 0.008;
      group.rotation.x = Math.max(-0.6, Math.min(0.6, group.rotation.x + dy * 0.006));
    };
    const onUp = () => {
      dragging = false;
    };
    renderer.domElement.addEventListener("pointerdown", onDown);
    renderer.domElement.addEventListener("pointermove", onMove);
    renderer.domElement.addEventListener("pointerup", onUp);
    renderer.domElement.addEventListener("pointercancel", onUp);

    const raycaster = new THREE.Raycaster();
    const onClick = (e: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect();
      const pointer = new THREE.Vector2(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1,
      );
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(group.children, true);
      const id = hits.find((h) => h.object.userData.structureId)?.object.userData.structureId as string | undefined;
      if (id) setActive(id);
    };
    renderer.domElement.addEventListener("click", onClick);

    const onResize = () => {
      const w = mount.clientWidth;
      const h = mount.clientHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    const observer = new ResizeObserver(onResize);
    observer.observe(mount);

    const animate = () => {
      if (stateRef.current.rotate) group.rotation.y += 0.0035;
      renderer.render(scene, camera);
      stateRef.current.frame = requestAnimationFrame(animate);
    };
    animate();

    return () => {
      cancelAnimationFrame(stateRef.current.frame ?? 0);
      observer.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onDown);
      renderer.domElement.removeEventListener("pointermove", onMove);
      renderer.domElement.removeEventListener("pointerup", onUp);
      renderer.domElement.removeEventListener("pointercancel", onUp);
      renderer.domElement.removeEventListener("click", onClick);
      renderer.dispose();
      group.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (mesh.isMesh) {
          mesh.geometry.dispose();
          (mesh.material as THREE.Material).dispose();
        }
      });
      if (renderer.domElement.parentNode === mount) mount.removeChild(renderer.domElement);
    };
  }, []);

  // Highlight / hide / section reactions
  useEffect(() => {
    const { materials } = stateRef.current;
    materials.forEach((original, mat) => {
      const material = mat as THREE.MeshStandardMaterial;
      const id = (mat as THREE.Material & { userData?: { structureId?: string } }).name;
      void id;
      material.emissive?.setHex(0x000000);
      material.emissiveIntensity = 1;
      material.color.setHex(original.color);
      material.opacity = original.opacity;
    });
    stateRef.current.meshes = Object.fromEntries(
      Object.entries(stateRef.current.meshes),
    );
  }, [active]);

  useEffect(() => {
    const { meshes } = stateRef.current;
    stateRef.current.rotate = rotate;
    const focus = scenario
      ? (SCENARIOS.find((sc) => sc.id === scenario)?.focus ?? [])
      : diseaseFocus;
    const faded = new Set<string>();

    for (const [id, objects] of Object.entries(meshes)) {
      const outOfFocus = focus !== null && !focus.includes(id);
      // The pericardial sac is a shell: keep it faint even when in focus.
      const isShell = id === "pericardium";
      for (const obj of objects) {
        obj.traverse((o) => {
          const mesh = o as THREE.Mesh;
          if (!mesh.isMesh) return;
          const mat = mesh.material as THREE.MeshStandardMaterial;
          const color = COLORS[id] ?? 0xcccccc;
          if (hidden.has(id)) {
            mesh.visible = false;
            return;
          }
          mesh.visible = true;
          const highlighted = active === id || (focus !== null && focus.includes(id));
          const dim = (active !== null && active !== id && !highlighted) || outOfFocus;
          if (dim) faded.add(id);
          mat.color.setHex(color);
          mat.emissive.setHex(highlighted ? color : 0x000000);
          mat.emissiveIntensity = active === id ? 0.5 : highlighted ? 0.34 : 1;
          mat.opacity = outOfFocus ? 0.06 : dim ? 0.2 : isShell ? 0.16 : 0.96;
          mat.transparent = true;
          mat.depthWrite = !isShell;
        });
      }
    }
  }, [active, hidden, section, rotate, scenario, diseaseFocus]);

  const info = STRUCTURES.find((s) => s.id === active);

  return (
    <div className="grid gap-3 lg:grid-cols-3">
      <div className="card relative overflow-hidden lg:col-span-2">
        <div ref={mountRef} className="h-[420px] w-full cursor-grab active:cursor-grabbing sm:h-[500px]" />
        {error && (
          <div className="absolute inset-0 grid place-items-center p-6 text-center">
            <p className="text-sm text-slate-400">
              WebGL is not available in this browser, so the 3D model cannot render.
            </p>
          </div>
        )}
        <div className="pointer-events-none absolute inset-x-0 bottom-0 flex items-end justify-between p-3">
          <p className="rounded-lg bg-ink-950/70 px-2.5 py-1 text-[10.5px] text-slate-400 backdrop-blur">
            {lang === "fa" ? "بکشید تا بچرخد · روی ساختار کلیک کنید" : "Drag to rotate · click a structure"}
          </p>
          <div className="pointer-events-auto flex gap-1.5">
            <button onClick={() => setRotate((r) => !r)} className="chip bg-ink-950/70 backdrop-blur">
              {rotate ? (lang === "fa" ? "توقف چرخش" : "Pause") : lang === "fa" ? "چرخش" : "Rotate"}
            </button>
            <button
              onClick={() => { setSection((s) => !s); setHidden(section ? new Set() : new Set(["rv", "ra", "pa", "pericardium"])); }}
              className={`chip backdrop-blur ${section ? "border-mint-400/40 bg-mint-400/15 text-mint-300" : "bg-ink-950/70"}`}
            >
              {lang === "fa" ? "نمای مقطع" : "Section view"}
            </button>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        <div className="card p-4">
          <h3 className="text-[13px] font-semibold text-white">
            {info ? (lang === "fa" ? info.name_fa : info.name_en) : lang === "fa" ? "ساختارها" : "Structures"}
          </h3>
          <p className="mt-1.5 text-[12px] leading-relaxed text-slate-400">
            {info
              ? lang === "fa"
                ? info.note_fa
                : info.note_en
              : lang === "fa"
                ? "یک ساختار را در مدل انتخاب کنید تا توضیح آن نمایش داده شود."
                : "Select a structure in the model to see its description."}
          </p>
          {active && (
            <div className="mt-2.5 flex gap-1.5">
              <button
                onClick={() => setHidden((h) => {
                  const n = new Set(h);
                  n.has(active) ? n.delete(active) : n.add(active);
                  return n;
                })}
                className="btn-ghost !px-2.5 !py-1 !text-[11px]"
              >
                {hidden.has(active) ? (lang === "fa" ? "نمایش" : "Show") : lang === "fa" ? "پنهان" : "Hide"}
              </button>
              <button onClick={() => setActive(null)} className="btn-ghost !px-2.5 !py-1 !text-[11px]">
                {lang === "fa" ? "بازنشانی" : "Reset"}
              </button>
            </div>
          )}
        </div>

        <div className="card p-3">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
            {lang === "fa" ? "پوشش بیماری" : "Pathology overlay"}
          </h3>
          <div className="mt-2 flex flex-wrap gap-1.5">
            {SCENARIOS.map((sc) => (
              <button
                key={sc.id}
                onClick={() => {
                  setScenario(scenario === sc.id ? null : sc.id);
                  setDiseaseFocus(null);
                  setDiseaseLabel(null);
                  setActive(null);
                }}
                className={`rounded-lg px-2 py-1 text-[10.5px] font-medium ring-1 transition ${
                  scenario === sc.id
                    ? "bg-coral-500/15 text-coral-300 ring-coral-400/30"
                    : "text-slate-400 ring-transparent hover:bg-white/[0.05] hover:text-slate-200"
                }`}
              >
                {lang === "fa" ? sc.label_fa : sc.label_en}
              </button>
            ))}
          </div>
          {scenario && (
            <p className="mt-2 rounded-lg border border-white/[0.06] bg-white/[0.02] p-2.5 text-[11.5px] leading-relaxed text-slate-300">
              {lang === "fa"
                ? SCENARIOS.find((sc) => sc.id === scenario)?.note_fa
                : SCENARIOS.find((sc) => sc.id === scenario)?.note_en}
            </p>
          )}
          {!scenario && diseaseFocus && (
            <p className="mt-2 rounded-lg border border-mint-400/20 bg-mint-400/[0.06] p-2.5 text-[11.5px] leading-relaxed text-slate-300">
              <span className="font-semibold text-mint-300">
                {diseaseLabel ?? (lang === "fa" ? "تمرکز بیماری" : "Disease focus")}
              </span>
              {" — "}
              {lang === "fa"
                ? "ساختارهای درگیر در مدل برجسته شده‌اند."
                : "The affected structures are highlighted in the model."}
            </p>
          )}
        </div>

        <div className="card max-h-[330px] overflow-y-auto p-2 scrollbar-thin">
          {STRUCTURES.map((s) => (
            <button
              key={s.id}
              onClick={() => setActive(s.id)}
              className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-start text-[12px] transition ${
                active === s.id ? "bg-mint-400/10 text-mint-300" : "text-slate-300 hover:bg-white/[0.04]"
              } ${hidden.has(s.id) ? "opacity-40" : ""}`}
            >
              <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ backgroundColor: `#${(COLORS[s.id] ?? 0xcccccc).toString(16).padStart(6, "0")}` }} />
              {lang === "fa" ? s.name_fa : s.name_en}
            </button>
          ))}
        </div>
        <p className="rounded-xl border border-amberish-500/20 bg-amberish-500/[0.05] p-3 text-[11px] leading-relaxed text-slate-400">
          {lang === "fa"
            ? "مدل شماتیک و آموزشی است، نه بازسازی آناتومیک بیمار. برای استفاده بالینی، مش آناتومیک دارای مجوز و بازبینی متخصص لازم است."
            : "Stylised educational model — not a patient anatomical reconstruction. Clinical use requires a licensed mesh with expert review."}
        </p>
      </div>
    </div>
  );
}
