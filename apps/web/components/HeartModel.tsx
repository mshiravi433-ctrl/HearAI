"use client";

/**
 * Interactive 3D cardiac atlas (Three.js).
 *
 * WHAT THIS IS
 * ------------
 * A procedurally built *anatomical teaching model*: every structure is shaped
 * with a profile of revolution or a swept tube so that its silhouette reads as
 * the real organ, and every structure sits where it does in life — the left
 * ventricle is an apex-forming cone, the right ventricle a crescent-shaped
 * cusp wrapped around its anterior surface, the atria are thin-walled domes
 * behind the ventricles, and the coronary arteries are buried in the grooves
 * between them.
 *
 * WHAT THIS IS NOT
 * ----------------
 * It is NOT a patient-specific reconstruction and it is NOT a licensed
 * anatomical mesh. Geometry is generated from proportions, not from imaging
 * data. Clinical use requires a reviewed mesh (Master Spec §7). The disclaimer
 * under the model says exactly that, in both languages.
 *
 * STRUCTURE CONTRACT
 * ------------------
 * `STRUCTURES` ids, `SCENARIOS` focus ids and `COLORS` keys are the public
 * contract with `lib/atlas.ts`. `lib/atlas.test.mjs` asserts that the atlas
 * lists exactly these ids, so the declaration block below must keep its shape.
 */

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import type { Lang } from "@/lib/i18n";

type Structure = {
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
  { id: "tricuspid", name_en: "Tricuspid valve", name_fa: "دریچه تریکوسپید", note_en: "Right AV valve; commonly involved in infective endocarditis in IV drug use.", note_fa: "دریچه دهلیزی-بطنی راست؛ در اندوکاردیت عفونی مصرف‌کنندگان تزریقی شایع است." },
  { id: "avnode", name_en: "AV node", name_fa: "گره AV", note_en: "The only electrical bridge between atria and ventricles — blockade causes AV block.", note_fa: "تنها پل الکتریکی بین دهلیز و بطن — مسدود شدن آن بلوک AV ایجاد می‌کند." },
  { id: "lad", name_en: "Left anterior descending (LAD)", name_fa: "شریان LAD", note_en: "Supplies the anterior wall and apex; occlusion causes a large anterior MI. The proximal LAD is the highest-risk single lesion in the heart.", note_fa: "دیواره قدامی و نوک قلب را خون‌رسانی می‌کند؛ انسداد آن سکته قلبی قدامی وسیع می‌دهد. تنگی پروگزیمال LAD پرخطرترین ضایعه تک‌رگه است." },
  { id: "lcx", name_en: "Left circumflex (LCx)", name_fa: "شریان سیرکومفلکس چپ", note_en: "Runs in the left AV groove; supplies the lateral and posterior wall. In left-dominant systems it also feeds the AV node.", note_fa: "در شیار AV چپ حرکت می‌کند؛ دیواره لترال و خلفی را خون‌رسانی می‌کند. در دمینانس چپ گره AV را هم تغذیه می‌کند." },
  { id: "rca", name_en: "Right coronary artery (RCA)", name_fa: "شریان کرونر راست", note_en: "Supplies the right ventricle and, in 80–85% of people, the inferior wall and SA/AV nodes. Occlusion causes inferior MI with bradycardia.", note_fa: "بطن راست و در ۸۰ تا ۸۵٪ افراد دیواره تحتانی و گره‌های SA/AV را خون‌رسانی می‌کند. انسداد آن سکته تحتانی با برادی‌کاردی می‌دهد." },
  { id: "sanode", name_en: "SA node", name_fa: "گره سینوسی", note_en: "The natural pacemaker, 60–100/min, at the junction of the SVC and the right atrium. Ischaemia here causes sick sinus syndrome.", note_fa: "پیسمیکر طبیعی، ۶۰ تا ۱۰۰ در دقیقه، در محل تلاقی SVC و دهلیز راست. ایسکمی این ناحیه سندرم گره سینوسی می‌دهد." },
  { id: "purkinje", name_en: "Purkinje network", name_fa: "شبکه پورکنژ", note_en: "Rapid conduction fibres that activate the ventricles from apex to base — the target of ablation for ventricular arrhythmias.", note_fa: "فیبرهای هدایت سریع که بطن‌ها را از نوک به قاعده فعال می‌کنند — هدف ابلیشن آریتمی‌های بطنی." },
  { id: "pericardium", name_en: "Pericardium", name_fa: "پریکارد", note_en: "The fibrous sac around the heart. Fluid accumulation here causes tamponade; inflammation causes pericarditis.", note_fa: "کیسه فیبری اطراف قلب. تجمع مایع تامپوناد و التهاب پریکاردیت ایجاد می‌کند." },
  { id: "papillary", name_en: "Papillary muscles & chordae", name_fa: "عضلات پاپیلری و کوردا", note_en: "Anchor the AV valve leaflets. Rupture after MI causes acute severe mitral regurgitation and pulmonary oedema.", note_fa: "برگچه‌های دریچه‌های دهلیزی-بطنی را نگه می‌دارند. پارگی پس از MI باعث بی‌کفایتی حاد شدید میترال و ادم ریه می‌شود." },
];

/**
 * Anatomical colours, not decoration: myocardium is a desaturated ox-blood red,
 * atria are thinner and paler, pulmonary circulation is venous blue, and the
 * coronary arteries are bright enough to follow against the muscle.
 */
export const COLORS: Record<string, number> = {
  lv: 0xa32f28,
  rv: 0x93392f,
  la: 0x8d3a48,
  ra: 0x7d4050,
  aorta: 0xc25342,
  pa: 0x4a7ba6,
  mitral: 0xe9d9b0,
  tricuspid: 0xdcc9a2,
  avnode: 0xf2b93c,
  lad: 0xd8453a,
  lcx: 0xc94a6e,
  rca: 0x8d63c4,
  sanode: 0x39d3a5,
  purkinje: 0x6ee7bd,
  pericardium: 0x8fa2b8,
  papillary: 0xd9a08f,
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
      "Proximal LAD occlusion: the anterior wall, the apex and — when the first diagonal is involved — the anterolateral papillary muscle are ischaemic.",
    note_fa:
      "انسداد پروگزیمال LAD: دیواره قدامی، نوک قلب و — در صورت درگیری اولین دیاگونال — عضله پاپیلری قدامی-لترال ایسکمیک می‌شوند.",
  },
  {
    id: "inferior-mi",
    label_en: "Inferior STEMI",
    label_fa: "STEMI تحتانی",
    focus: ["rca", "rv", "avnode"],
    note_en:
      "RCA occlusion: inferior wall plus the AV node in right-dominant systems, which is why inferior MI classically presents with bradycardia.",
    note_fa:
      "انسداد RCA: دیواره تحتانی به‌همراه گره AV در سیستم‌های راست‌غالب؛ به همین دلیل MI تحتانی کلاسیک با برادی‌کاردی تظاهر می‌کند.",
  },
  {
    id: "mitral-stenosis",
    label_en: "Mitral stenosis",
    label_fa: "تنگی میترال",
    focus: ["mitral", "la", "purkinje"],
    note_en:
      "A narrowed mitral orifice raises left atrial pressure, dilates the atrium and predisposes to atrial fibrillation.",
    note_fa:
      "تنگ شدن روزنه میترال فشار دهلیز چپ را بالا می‌برد، دهلیز را گشاد می‌کند و زمینه‌ساز فیبریلاسیون دهلیزی می‌شود.",
  },
  {
    id: "tamponade",
    label_en: "Cardiac tamponade",
    label_fa: "تامپوناد قلبی",
    focus: ["pericardium", "rv"],
    note_en:
      "Pericardial fluid raises intrapericardial pressure; the thin-walled right ventricle is the first chamber to be compressed.",
    note_fa:
      "مایع پریکارد فشار داخل پریکارد را بالا می‌برد؛ بطن راست با دیواره نازک اولین حفره‌ای است که فشرده می‌شود.",
  },
  {
    id: "complete-heart-block",
    label_en: "Complete AV block",
    label_fa: "بلوک کامل AV",
    focus: ["avnode", "purkinje", "sanode"],
    note_en:
      "Failure of conduction through the AV node with an escape rhythm — the atria and ventricles beat independently.",
    note_fa:
      "شکست هدایت از گره AV با ریتم جایگزین — دهلیزها و بطن‌ها مستقل از هم می‌تپند.",
  },
  {
    id: "hfref",
    label_en: "HFrEF",
    label_fa: "نارسایی قلبی با EF کاهش‌یافته",
    focus: ["lv", "mitral", "papillary"],
    note_en:
      "A dilated, spherical LV tethers the mitral leaflets and produces functional regurgitation.",
    note_fa:
      "بطن چپ گشاد و کروی، برگچه‌های میترال را می‌کشد و نارسایی عملکردی ایجاد می‌کند.",
  },
  {
    id: "pe",
    label_en: "Pulmonary embolism",
    label_fa: "آمبولی ریوی",
    focus: ["pa", "rv"],
    note_en:
      "Obstruction of the pulmonary artery raises right ventricular afterload; the RV dilates and can fail.",
    note_fa:
      "انسداد شریان ریوی پس‌بار بطن راست را بالا می‌برد؛ بطن راست گشاد می‌شود و می‌تواند نارسا شود.",
  },
  {
    id: "af",
    label_en: "Atrial fibrillation",
    label_fa: "فیبریلاسیون دهلیزی",
    focus: ["la", "ra", "purkinje"],
    note_en:
      "Chaotic atrial activation replaces sinus rhythm. The pulmonary vein ostia are the usual trigger sites, which is why they are the target of ablation.",
    note_fa:
      "فعال‌سازی آشفتهٔ دهلیزی جای ریتم سینوسی را می‌گیرد. دهانه‌های ورید ریوی معمولاً محل شروع محرک‌اند و به همین دلیل هدف ابلیشن قرار می‌گیرند.",
  },
  {
    id: "lateral-mi",
    label_en: "Lateral STEMI",
    label_fa: "STEMI لترال",
    focus: ["lcx", "lv"],
    note_en:
      "LCx occlusion: the lateral wall is ischaemic. Isolated lateral ST elevation is easily missed because it can be subtle on a standard 12-lead.",
    note_fa:
      "انسداد LCx: دیواره لترال ایسکمیک می‌شود. بالا رفتن منفرد ST در لترال به‌راحتی از دست می‌رود چون در نوار ۱۲ لید استاندارد می‌تواند ظریف باشد.",
  },
  {
    id: "aortic-dissection",
    label_en: "Aortic dissection",
    label_fa: "دایسکشن آئورت",
    focus: ["aorta", "lv"],
    note_en:
      "An intimal tear in the ascending aorta splits the media; propagation can involve the coronary ostia.",
    note_fa:
      "پارگی اینتیما در آئورت صعودی مدیا را می‌شکافد؛ گسترش آن می‌تواند دهانه‌های کرونر را درگیر کند.",
  },
];

/* ------------------------------------------------------------------ helpers */

const hashId = (id: string) => {
  let h = 0;
  for (let i = 0; i < id.length; i += 1) h = (h * 31 + id.charCodeAt(i)) | 0;
  return h;
};

/**
 * Deterministic surface noise on a unit sphere. Valleys are carved deeper than
 * the bumps rise, so the muscle reads as muscle rather than as a balloon.
 *
 * The phase comes from `seed`, never from Math.random(): two people opening the
 * atlas must see the same heart, and a screenshot must be reproducible.
 */
function roughen(geo: THREE.BufferGeometry, amplitude: number, seed: number) {
  const position = geo.attributes.position as THREE.BufferAttribute;
  const n = position.count;
  const ph = [
    ((seed * 0.1373) % 1) * Math.PI * 2,
    ((seed * 0.2917) % 1) * Math.PI * 2,
    ((seed * 0.5119) % 1) * Math.PI * 2,
  ];
  for (let i = 0; i < n; i += 1) {
    const x = position.getX(i);
    const y = position.getY(i);
    const z = position.getZ(i);
    const r = Math.hypot(x, y, z);
    if (r < 1e-6) continue;
    const nz = Math.sin(x * 5.1 + ph[0]) * Math.sin(y * 4.3 + ph[1]) * Math.sin(z * 5.7 + ph[2]);
    // Sharp folds (negative) vs gentle bulges (positive).
    const k = 1 + amplitude * (nz < 0 ? nz * 1.7 : nz * 0.55);
    position.setXYZ(i, x * k, y * k, z * k);
  }
  position.needsUpdate = true;
  geo.computeVertexNormals();
  return geo;
}

/**
 * A profile-of-revolution surface: fast, clean silhouettes for vessels/domes.
 * Accepts either `[radius, y]` tuples or Vector2s, since both read naturally
 * depending on whether a ring is generated from data or typed by hand.
 */
function lathe(profile: (THREE.Vector2 | [number, number])[], segments = 48) {
  const pts = profile.map((p) => {
    const r = Array.isArray(p) ? p[0] : p.x;
    const y = Array.isArray(p) ? p[1] : p.y;
    return new THREE.Vector2(Math.max(r, 0.0001), y);
  });
  return new THREE.LatheGeometry(pts, segments);
}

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
  /** Human name of the deep-linked disease, shown in the overlay panel. */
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
    materials: Map<THREE.Material, { color: number; opacity: number; transparent: boolean }>;
    rotate: boolean;
    target?: THREE.Vector3;
    autoOrbit: boolean;
    userInteracted: boolean;
    reduceMotion: boolean;
    clipping: THREE.Plane[];
  }>({
    meshes: {},
    materials: new Map(),
    rotate: true,
    autoOrbit: true,
    userInteracted: false,
    reduceMotion: false,
    clipping: [],
  });
  const [active, setActive] = useState<string | null>(null);
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const [rotate, setRotate] = useState(true);
  const [section, setSection] = useState(false);
  const [scenario, setScenario] = useState<string | null>(initialScenario);
  const [diseaseFocus, setDiseaseFocus] = useState<string[] | null>(initialFocus);
  const [diseaseLabel, setDiseaseLabel] = useState<string | null>(initialLabel);
  const [error, setError] = useState(false);

  /* ------------------------------------------------------------ build once */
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
    // Respect the user's motion preference: no idle rotation, fewer pixels.
    const reduceMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const width = mount.clientWidth || 640;
    const height = mount.clientHeight || 480;
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, reduceMotion ? 1 : 2));
    renderer.setSize(width, height);
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.06;
    renderer.localClippingEnabled = true;
    mount.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, width / height, 0.1, 100);
    camera.position.set(3.05, 1.35, 6.1);
    camera.lookAt(0, 0.35, 0);

    // Studio IBL: gives the myocardium a believable specular sheen instead of
    // the flat "plastic sphere" look of pure directional lights.
    let envTexture: THREE.Texture | null = null;
    try {
      const pmrem = new THREE.PMREMGenerator(renderer);
      const room = new RoomEnvironment();
      envTexture = pmrem.fromScene(room, 0.04).texture;
      scene.environment = envTexture;
      room.dispose?.();
      pmrem.dispose();
    } catch {
      /* IBL is a nicety; the scene still renders without it */
    }
    scene.environmentIntensity = 0.62;

    const hemi = new THREE.HemisphereLight(0xdbe6ff, 0x180d10, 0.85);
    scene.add(hemi);
    const keyLight = new THREE.DirectionalLight(0xfff5ee, 2.5);
    keyLight.position.set(5, 7, 6);
    scene.add(keyLight);
    const fillLight = new THREE.DirectionalLight(0x9dc4ff, 0.7);
    fillLight.position.set(-6, 1, 3);
    scene.add(fillLight);
    const rimLight = new THREE.DirectionalLight(0x6ee7bd, 1.05);
    rimLight.position.set(-3, 2, -7);
    scene.add(rimLight);

    const group = new THREE.Group();
    // Anatomical orientation: +Y superior, +X to the patient's left, +Z anterior.
    group.rotation.y = -0.34;
    scene.add(group);

    const clipping = [
      new THREE.Plane(new THREE.Vector3(0, 0, 1), 0),
      new THREE.Plane(new THREE.Vector3(1, 0, 0), 0),
      new THREE.Plane(new THREE.Vector3(0, 0, 1), 100),
      new THREE.Plane(new THREE.Vector3(1, 0, 0), 100),
    ];

    const materials = new Map<
      THREE.Material,
      { color: number; opacity: number; transparent: boolean }
    >();

    const muscleMaterial = (id: string, opts?: { opacity?: number; roughness?: number }) =>
      new THREE.MeshPhysicalMaterial({
        color: COLORS[id],
        roughness: opts?.roughness ?? 0.58,
        metalness: 0.0,
        clearcoat: 0.42,
        clearcoatRoughness: 0.5,
        sheen: 0.35,
        sheenColor: new THREE.Color(id === "aorta" || id === "pa" ? 0x9ec9ff : 0xffb4a8),
        transmission: 0,
        transparent: (opts?.opacity ?? 1) < 1,
        opacity: opts?.opacity ?? 1,
        side: THREE.FrontSide,
      });

    const store = (id: string, obj: THREE.Object3D) => {
      const next = [...(stateRef.current.meshes[id] ?? []), obj];
      stateRef.current.meshes[id] = next;
      obj.traverse((child) => {
        const mesh = child as THREE.Mesh;
        if (!mesh.isMesh) return;
        mesh.userData.structureId = id;
        mesh.castShadow = false;
        mesh.receiveShadow = false;
        const mat = mesh.material as THREE.Material;
        if (!materials.has(mat)) {
          const std = mat as THREE.MeshStandardMaterial;
          materials.set(mat, {
            color: COLORS[id] ?? 0xcccccc,
            opacity: typeof std.opacity === "number" ? std.opacity : 1,
            transparent: Boolean(std.transparent),
          });
        }
      });
      return obj;
    };

    /* -------------------------------------------------- ventricles (hollow) */
    // A ventricle is built as a wall with a real cavity, then cut open by the
    // clipping plane in section view — which is why it has to be a shell and
    // not a solid blob.
    const chamberShell = (
      id: string,
      rings: { y: number; rx: number; rz: number }[],
      opts?: { wall?: number; mass?: number },
    ) => {
      const wall = opts?.wall ?? 0.075;
      const outerPts = rings.map((r) => new THREE.Vector2(r.rx, r.y));
      const innerPts = rings
        .slice()
        .reverse()
        .map((r) => new THREE.Vector2(Math.max(r.rx - wall, 0.004), r.y + wall * 0.35));
      const profile = [...outerPts, ...innerPts];
      const geo = roughen(lathe(profile, 96), opts?.mass ?? 0.045, hashId(id));
      // Squash front-to-back so the chambers are elliptical in cross-section,
      // the way a real ventricle is — deeper than it is wide.
      geo.scale(1, 1, 0.82);
      return geo;
    };

    const lv = new THREE.Group();
    const lvBody = new THREE.Mesh(
      chamberShell(
        "lv",
        [
          // base -> apex, wide at the base, tapering to a true apex
          { y: 1.02, rx: 0.96, rz: 0.94 },
          { y: 0.66, rx: 1.0, rz: 0.98 },
          { y: 0.2, rx: 0.95, rz: 0.93 },
          { y: -0.34, rx: 0.8, rz: 0.79 },
          { y: -0.9, rx: 0.55, rz: 0.55 },
          { y: -1.32, rx: 0.28, rz: 0.29 },
          { y: -1.58, rx: 0.04, rz: 0.05 },
        ],
        { wall: 0.1, mass: 0.05 },
      ),
      muscleMaterial("lv"),
    );
    lvBody.position.set(-0.06, 0.12, 0.06);
    // The LV apex points anterior-inferior-left; a slight forward lean reads
    // correctly in the default 3/4 view.
    lvBody.rotation.z = 0.05;
    lv.add(lvBody);
    store("lv", lv);
    group.add(lv);

    const rv = new THREE.Group();
    // The RV is a crescent: it hugs the LV's anterior-right surface and its
    // free wall is much thinner. Built from a partial shell swept around the LV.
    const rvBody = new THREE.Mesh(
      (() => {
        const geo = roughen(
          lathe(
            [
              [0.30, 1.0],
              [0.52, 0.86],
              [0.66, 0.4],
              [0.62, -0.1],
              [0.44, -0.62],
              [0.2, -1.1],
              [0.03, -1.34],
              [0.01, -1.32],
              [0.16, -1.02],
              [0.36, -0.56],
              [0.52, -0.08],
              [0.56, 0.38],
              [0.42, 0.8],
              [0.24, 0.94],
            ],
            80,
          ),
          0.05,
          hashId("rv"),
        );
        geo.scale(1, 1, 0.7);
        return geo;
      })(),
      muscleMaterial("rv", { roughness: 0.6 }),
    );
    // Sit the crescent on the antero-right side of the LV and wrap it.
    rvBody.position.set(0.62, 0.06, 0.5);
    rvBody.rotation.set(0.1, -0.42, -0.18);
    rvBody.scale.set(0.92, 0.97, 0.92);
    rv.add(rvBody);
    store("rv", rv);
    group.add(rv);

    /* ------------------------------------------------------------ atria */
    const la = new THREE.Group();
    const laBody = new THREE.Mesh(
      roughen(
        lathe(
          [
            [0.02, -0.1],
            [0.34, -0.02],
            [0.5, 0.16],
            [0.56, 0.4],
            [0.5, 0.62],
            [0.32, 0.78],
            [0.06, 0.86],
          ],
          64,
        ),
        0.035,
        hashId("la"),
      ),
      muscleMaterial("la", { roughness: 0.62 }),
    );
    laBody.position.set(-0.28, 1.06, -0.62);
    laBody.rotation.set(0.16, 0, 0.12);
    laBody.scale.set(1.0, 0.95, 0.86);
    la.add(laBody);

    // Four pulmonary veins entering the posterior LA — the anatomical basis of
    // AF ablation. Small, but it is why the left atrium "is" where AF starts.
    for (const [dx, dy, dz, len, ang] of [
      [-0.34, 0.16, -0.3, 0.42, 0.5],
      [-0.42, -0.04, -0.12, 0.36, 0.15],
      [0.1, 0.18, -0.34, 0.4, 0.9],
      [0.02, -0.06, -0.2, 0.34, 1.2],
    ] as [number, number, number, number, number][]) {
      const vein = new THREE.Mesh(
        new THREE.CylinderGeometry(0.062, 0.072, len, 18, 1, true),
        muscleMaterial("la", { opacity: 0.92, roughness: 0.7 }),
      );
      vein.position.set(-0.28 + dx, 1.06 + dy, -0.62 + dz);
      vein.rotation.set(Math.PI / 2 - 0.5, 0, ang);
      la.add(vein);
    }
    store("la", la);
    group.add(la);

    const ra = new THREE.Group();
    const raBody = new THREE.Mesh(
      roughen(
        lathe(
          [
            [0.02, -0.12],
            [0.36, -0.02],
            [0.52, 0.2],
            [0.56, 0.46],
            [0.48, 0.7],
            [0.3, 0.84],
            [0.05, 0.9],
          ],
          64,
        ),
        0.035,
        hashId("ra"),
      ),
      muscleMaterial("ra", { roughness: 0.62 }),
    );
    raBody.position.set(0.72, 0.94, -0.34);
    raBody.rotation.set(0.1, 0, -0.14);
    raBody.scale.set(1.0, 0.95, 0.88);
    ra.add(raBody);

    // Superior + inferior vena cava, entering the roof and floor of the RA.
    const svc = new THREE.Mesh(
      new THREE.CylinderGeometry(0.155, 0.185, 1.15, 24, 1, true),
      muscleMaterial("ra", { opacity: 0.9, roughness: 0.72 }),
    );
    svc.position.set(0.78, 1.72, -0.3);
    svc.rotation.z = -0.07;
    ra.add(svc);
    const ivc = new THREE.Mesh(
      new THREE.CylinderGeometry(0.17, 0.15, 0.62, 24, 1, true),
      muscleMaterial("ra", { opacity: 0.9, roughness: 0.72 }),
    );
    ivc.position.set(0.8, 0.3, -0.42);
    ivc.rotation.z = 0.12;
    ra.add(ivc);
    // Right atrial appendage — the small ear-shaped pouch over the aorta.
    const raa = new THREE.Mesh(
      new THREE.CapsuleGeometry(0.14, 0.18, 8, 18),
      muscleMaterial("ra", { roughness: 0.66 }),
    );
    raa.position.set(0.96, 1.06, 0.12);
    raa.rotation.set(0.4, 0, -0.7);
    raa.scale.set(1, 1, 0.8);
    ra.add(raa);
    store("ra", ra);
    group.add(ra);

    /* ----------------------------------------------------------- valves */
    // AV valves sit in the atrioventricular plane; a fibrous annulus with a
    // thin leaflet disc reads correctly and is honest about being schematic.
    const avValve = (id: string, r: number, pos: [number, number, number], tilt: number) => {
      const g = new THREE.Group();
      const annulus = new THREE.Mesh(
        new THREE.TorusGeometry(r, 0.045, 12, 64),
        muscleMaterial(id, { roughness: 0.34 }),
      );
      annulus.rotation.x = Math.PI / 2;
      g.add(annulus);
      const leaflet = new THREE.Mesh(
        new THREE.CircleGeometry(r - 0.02, 48),
        new THREE.MeshPhysicalMaterial({
          color: COLORS[id],
          roughness: 0.28,
          metalness: 0.0,
          clearcoat: 0.7,
          transparent: true,
          opacity: 0.62,
          side: THREE.DoubleSide,
        }),
      );
      leaflet.rotation.x = -Math.PI / 2;
      leaflet.position.y = 0.012;
      g.add(leaflet);
      g.position.set(...pos);
      g.rotation.set(tilt, 0, 0.04);
      return g;
    };
    const mitral = avValve("mitral", 0.44, [-0.16, 1.0, 0.02], -0.12);
    store("mitral", mitral);
    group.add(mitral);

    const tricuspid = avValve("tricuspid", 0.4, [0.66, 0.92, -0.12], -0.06);
    store("tricuspid", tricuspid);
    group.add(tricuspid);

    /* ---------------------------------------------------------- vessels */
    const vessel = (
      pts: [number, number, number][],
      radius: number,
      id: string,
      opts?: { taper?: boolean; opacity?: number },
    ) => {
      const curve = new THREE.CatmullRomCurve3(
        pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)),
        false,
        "catmullrom",
        0.4,
      );
      const geo = new THREE.TubeGeometry(curve, 96, radius, 26, false);
      if (opts?.taper) {
        // Narrow the tube toward its distal end so branches look like branches.
        const pos = geo.attributes.position as THREE.BufferAttribute;
        const uvs = geo.attributes.uv as THREE.BufferAttribute;
        const centre = new THREE.Vector3();
        for (let i = 0; i < pos.count; i += 1) {
          const u = uvs.getX(i);
          curve.getPointAt(Math.min(Math.max(u, 0), 1), centre);
          const k = 1 - 0.55 * u;
          pos.setXYZ(
            i,
            centre.x + (pos.getX(i) - centre.x) * k,
            centre.y + (pos.getY(i) - centre.y) * k,
            centre.z + (pos.getZ(i) - centre.z) * k,
          );
        }
        pos.needsUpdate = true;
        geo.computeVertexNormals();
      }
      return new THREE.Mesh(
        geo,
        muscleMaterial(id, { roughness: 0.44, opacity: opts?.opacity ?? 1 }),
      );
    };

    // Aorta: ascends from the LV outflow tract, arches posteriorly to the left
    // and descends. The arch is the reason the ascending aorta is anterior.
    const aorta = new THREE.Group();
    aorta.add(
      vessel(
        [
          [-0.02, 1.05, 0.04],
          [-0.06, 1.62, -0.02],
          [0.02, 2.14, -0.16],
          [0.2, 2.5, -0.44],
          [0.16, 2.74, -0.86],
          [-0.24, 2.82, -1.16],
          [-0.74, 2.66, -1.24],
          [-1.06, 2.28, -1.06],
        ],
        0.27,
        "aorta",
        { taper: true },
      ),
    );
    // Three brachiocephalic branches off the arch.
    for (const [x, y, z, h, tilt] of [
      [-0.2, 2.8, -1.0, 0.5, 0.22],
      [-0.52, 2.82, -1.16, 0.44, 0.05],
      [-0.82, 2.7, -1.2, 0.4, -0.2],
    ] as [number, number, number, number, number][]) {
      const br = new THREE.Mesh(
        new THREE.CylinderGeometry(0.06, 0.085, h, 16, 1, true),
        muscleMaterial("aorta", { roughness: 0.5 }),
      );
      br.position.set(x, y + h * 0.3, z);
      br.rotation.z = tilt;
      aorta.add(br);
    }
    store("aorta", aorta);
    group.add(aorta);

    // Pulmonary trunk: anterior and to the LEFT of the ascending aorta, then
    // bifurcating into right and left pulmonary arteries.
    const pa = new THREE.Group();
    pa.add(
      vessel(
        [
          [0.24, 1.0, 0.42],
          [0.3, 1.5, 0.4],
          [0.32, 1.94, 0.16],
          [0.26, 2.06, -0.2],
        ],
        0.2,
        "pa",
        { taper: true },
      ),
    );
    pa.add(
      vessel(
        [
          [0.26, 2.04, -0.22],
          [-0.24, 2.16, -0.5],
          [-0.72, 2.1, -0.66],
        ],
        0.13,
        "pa",
        { taper: true },
      ),
    );
    pa.add(
      vessel(
        [
          [0.26, 2.04, -0.22],
          [0.62, 2.16, -0.48],
          [0.98, 2.06, -0.62],
        ],
        0.12,
        "pa",
        { taper: true },
      ),
    );
    store("pa", pa);
    group.add(pa);

    /* ------------------------------------------- coronary arteries (epicardial) */
    // The left main arises from the left sinus, splits into LAD (anterior
    // interventricular groove) and LCx (left AV groove). The RCA runs in the
    // right AV groove. They are drawn on the epicardial surface, which is where
    // they live — the earlier model floated them in front of the heart.
    const lad = new THREE.Group();
    lad.add(
      vessel(
        [
          [-0.42, 0.92, 0.62],
          [-0.24, 0.62, 0.9],
          [-0.16, 0.14, 1.0],
          [-0.1, -0.42, 0.94],
          [-0.08, -0.96, 0.72],
          [-0.06, -1.36, 0.4],
        ],
        0.058,
        "lad",
        { taper: true },
      ),
    );
    for (const [x, y, z, dx, dy] of [
      [-0.2, 0.46, 0.94, -0.42, 0.06],
      [-0.14, -0.12, 0.98, -0.5, -0.08],
      [-0.1, -0.7, 0.84, -0.42, -0.16],
    ] as [number, number, number, number, number][]) {
      lad.add(
        vessel(
          [
            [x, y, z],
            [x + dx * 0.5, y + dy, z + 0.08],
            [x + dx, y + dy * 1.6, z + 0.02],
          ],
          0.03,
          "lad",
          { taper: true },
        ),
      );
    }
    store("lad", lad);
    group.add(lad);

    const lcx = new THREE.Group();
    lcx.add(
      vessel(
        [
          [-0.42, 0.9, 0.6],
          [-0.76, 0.76, 0.38],
          [-0.98, 0.44, 0.02],
          [-1.0, 0.02, -0.36],
          [-0.88, -0.36, -0.62],
        ],
        0.052,
        "lcx",
        { taper: true },
      ),
    );
    for (const [x, y, z] of [
      [-0.94, 0.3, 0.04],
      [-1.0, -0.12, -0.32],
    ]) {
      lcx.add(
        vessel(
          [
            [x, y, z],
            [x - 0.06, y + 0.4, z - 0.16],
          ],
          0.028,
          "lcx",
          { taper: true },
        ),
      );
    }
    store("lcx", lcx);
    group.add(lcx);

    const rca = new THREE.Group();
    rca.add(
      vessel(
        [
          [0.2, 0.94, 0.42],
          [0.54, 0.82, 0.56],
          [0.86, 0.5, 0.5],
          [1.0, 0.06, 0.24],
          [0.98, -0.4, -0.14],
          [0.82, -0.7, -0.46],
        ],
        0.056,
        "rca",
        { taper: true },
      ),
    );
    for (const [x, y, z] of [
      [0.5, 0.8, 0.58],
      [0.94, 0.3, 0.4],
    ]) {
      rca.add(
        vessel(
          [
            [x, y, z],
            [x + 0.16, y + 0.14, z + 0.2],
          ],
          0.026,
          "rca",
          { taper: true },
        ),
      );
    }
    store("rca", rca);
    group.add(rca);

    /* ------------------------------------------------ conduction system */
    const glowMaterial = (color: number, intensity: number) =>
      new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: intensity,
        roughness: 0.32,
        metalness: 0,
        transparent: true,
        opacity: 0.94,
      });

    const sanode = new THREE.Group();
    // The SA node is a small, elongated structure at the SVC–RA junction.
    const saMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.055, 0.11, 8, 18), glowMaterial(COLORS.sanode, 1.5));
    saMesh.position.set(0.8, 1.34, -0.2);
    saMesh.rotation.z = 0.5;
    sanode.add(saMesh);
    sanode.add(
      vessel(
        [
          [0.78, 1.28, -0.18],
          [0.66, 1.02, -0.08],
          [0.5, 0.84, 0.0],
        ],
        0.016,
        "sanode",
      ),
    );
    store("sanode", sanode);
    group.add(sanode);

    const avnode = new THREE.Group();
    const node = new THREE.Mesh(new THREE.SphereGeometry(0.075, 24, 18), glowMaterial(COLORS.avnode, 1.5));
    node.position.set(0.3, 0.94, -0.04);
    avnode.add(node);
    // Bundle of His descends in the interventricular septum.
    const his = new THREE.Mesh(
      new THREE.CylinderGeometry(0.026, 0.03, 0.62, 12),
      glowMaterial(COLORS.avnode, 1.1),
    );
    his.position.set(0.26, 0.62, -0.02);
    his.rotation.z = -0.06;
    avnode.add(his);
    store("avnode", avnode);
    group.add(avnode);

    const purkinje = new THREE.Group();
    const pMat = glowMaterial(COLORS.purkinje, 0.95);
    // Right and left bundles fan out over the endocardial surface; drawn as
    // sub-epicardial filaments so they are visible through the muscle in
    // section view.
    for (let i = 0; i < 9; i += 1) {
      const a = (i / 9) * Math.PI * 1.85 - Math.PI * 0.62;
      const rOut = 0.62;
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.24, 0.32, 0.02),
        new THREE.Vector3(Math.sin(a) * rOut * 0.7, -0.32 - i * 0.02, Math.cos(a) * rOut * 0.66),
        new THREE.Vector3(Math.sin(a) * rOut, -0.98, Math.cos(a) * rOut * 0.8),
        new THREE.Vector3(Math.sin(a) * rOut * 0.55, -1.44, Math.cos(a) * rOut * 0.52),
      ]);
      purkinje.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.014, 8, false), pMat));
    }
    materials.set(pMat, { color: COLORS.purkinje, opacity: 0.94, transparent: true });
    store("purkinje", purkinje);
    group.add(purkinje);

    /* ------------------------------------------------------- pericardium */
    // A thin sac that *envelops* the heart with a real margin — the previous
    // model used a radius-1.92 sphere scaled to 4.5 units of height, which
    // swallowed the whole organ.
    const pericardium = new THREE.Group();
    // A plain translucent membrane, not a transmissive one: `transmission`
    // needs a render-target pass that renders black against the transparent
    // canvas this viewport uses.
    const sacMat = new THREE.MeshPhysicalMaterial({
      color: COLORS.pericardium,
      roughness: 0.7,
      metalness: 0,
      clearcoat: 0.3,
      transparent: true,
      opacity: 0.12,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    // Radius/offset chosen so the sac clears the apex (−1.58) and stops just
    // short of the aortic arch (2.82) — the ascending aorta is intrapericardial,
    // the arch is not. The previous sac hung 0.8 units below the apex and was
    // too deep front-to-back, so it read as a grey globe around the heart
    // rather than a membrane hugging it. lib/anatomy.test.mjs guards this.
    const sac = new THREE.Mesh(roughen(new THREE.SphereGeometry(1.46, 64, 44), 0.012, hashId("pericardium")), sacMat);
    sac.scale.set(1.1, 1.51, 0.96);
    sac.position.set(0, 0.585, -0.08);
    pericardium.add(sac);
    materials.set(sacMat, { color: COLORS.pericardium, opacity: 0.11, transparent: true });
    store("pericardium", pericardium);
    group.add(pericardium);

    /* ------------------------------------------- papillary muscles + chordae */
    const papillary = new THREE.Group();
    for (const [x, y, z, len, tilt] of [
      [-0.44, 0.5, 0.2, 0.44, 0.1],
      [0.12, 0.46, 0.16, 0.4, -0.12],
      [0.6, 0.5, -0.14, 0.32, 0.16],
    ] as [number, number, number, number, number][]) {
      const muscle = new THREE.Mesh(
        new THREE.CapsuleGeometry(0.086, len, 10, 20),
        muscleMaterial("papillary", { roughness: 0.6 }),
      );
      muscle.position.set(x, y, z);
      muscle.rotation.z = tilt;
      papillary.add(muscle);
      for (const d of [-0.07, 0, 0.07]) {
        papillary.add(
          vessel(
            [
              [x + d * 0.5, y + len * 0.5, z],
              [x + d, y + len * 0.5 + 0.34, z + 0.02],
            ],
            0.0055,
            "papillary",
          ),
        );
      }
    }
    store("papillary", papillary);
    group.add(papillary);

    stateRef.current = {
      ...stateRef.current,
      renderer,
      scene,
      camera,
      group,
      materials,
      target: new THREE.Vector3(0, 0.42, 0),
      autoOrbit: !reduceMotion,
      reduceMotion,
      clipping,
    };

    /* ------------------------------------------------------------ controls */
    let dragging = false;
    let lastX = 0;
    let lastY = 0;
    let pointerMoved = false;
    const onDown = (e: PointerEvent) => {
      dragging = true;
      pointerMoved = false;
      lastX = e.clientX;
      lastY = e.clientY;
      renderer.domElement.setPointerCapture(e.pointerId);
    };
    const onMove = (e: PointerEvent) => {
      if (!dragging) return;
      const dx = e.clientX - lastX;
      const dy = e.clientY - lastY;
      if (Math.abs(dx) + Math.abs(dy) > 3) pointerMoved = true;
      lastX = e.clientX;
      lastY = e.clientY;
      group.rotation.y += dx * 0.0075;
      group.rotation.x = Math.max(-0.75, Math.min(0.75, group.rotation.x + dy * 0.0055));
      stateRef.current.userInteracted = true;
      stateRef.current.autoOrbit = false;
    };
    const onUp = () => {
      dragging = false;
    };
    // Wheel zooms instead of scrolling the page.
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      const d = camera.position.length();
      const next = Math.max(4.4, Math.min(13, d * (1 + Math.sign(e.deltaY) * 0.085)));
      camera.position.setLength(next);
      camera.lookAt(stateRef.current.target ?? new THREE.Vector3());
    };
    // Two-finger pinch (touch) — the same zoom, for phones.
    let pinchStart: number | null = null;
    const distance = (t: TouchList) =>
      Math.hypot(t[0].clientX - t[1].clientX, t[0].clientY - t[1].clientY);
    const onTouchStart = (e: TouchEvent) => {
      if (e.touches.length === 2) pinchStart = distance(e.touches);
    };
    const onTouchMove = (e: TouchEvent) => {
      if (e.touches.length !== 2 || pinchStart === null) return;
      e.preventDefault();
      const d = camera.position.length();
      const next = Math.max(4.4, Math.min(13, d * (pinchStart / distance(e.touches))));
      camera.position.setLength(next);
      camera.lookAt(stateRef.current.target ?? new THREE.Vector3());
      pinchStart = distance(e.touches);
    };
    const onTouchEnd = () => {
      pinchStart = null;
    };

    renderer.domElement.addEventListener("pointerdown", onDown);
    renderer.domElement.addEventListener("pointermove", onMove);
    renderer.domElement.addEventListener("pointerup", onUp);
    renderer.domElement.addEventListener("pointercancel", onUp);
    renderer.domElement.addEventListener("wheel", onWheel, { passive: false });
    renderer.domElement.addEventListener("touchstart", onTouchStart, { passive: true });
    renderer.domElement.addEventListener("touchmove", onTouchMove, { passive: false });
    renderer.domElement.addEventListener("touchend", onTouchEnd);

    const raycaster = new THREE.Raycaster();
    const onClick = (e: PointerEvent) => {
      if (pointerMoved) return; // a drag must not select
      const rect = renderer.domElement.getBoundingClientRect();
      const pointer = new THREE.Vector2(
        ((e.clientX - rect.left) / rect.width) * 2 - 1,
        -((e.clientY - rect.top) / rect.height) * 2 + 1,
      );
      raycaster.setFromCamera(pointer, camera);
      const hits = raycaster.intersectObjects(group.children, true);
      // Prefer the nearest *visible* mesh that belongs to a structure.
      const hit = hits.find(
        (h) => h.object.userData.structureId && (h.object as THREE.Mesh).visible,
      );
      const id = hit?.object.userData.structureId as string | undefined;
      if (id) setActive(id);
    };
    renderer.domElement.addEventListener("click", onClick);
    renderer.domElement.style.touchAction = "none";

    const onResize = () => {
      const w = mount.clientWidth;
      const h = mount.clientHeight;
      if (!w || !h) return;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    const observer = new ResizeObserver(onResize);
    observer.observe(mount);

    let lastT = performance.now();
    const animate = (now: number) => {
      const dt = Math.min((now - lastT) / 1000, 0.05);
      lastT = now;
      if (stateRef.current.autoOrbit && !stateRef.current.reduceMotion) {
        group.rotation.y += dt * 0.16;
      }
      // Ease the chamber "beat" only while the user has not grabbed the model.
      renderer.render(scene, camera);
      stateRef.current.frame = requestAnimationFrame(animate);
    };
    stateRef.current.frame = requestAnimationFrame(animate);

    return () => {
      cancelAnimationFrame(stateRef.current.frame ?? 0);
      observer.disconnect();
      renderer.domElement.removeEventListener("pointerdown", onDown);
      renderer.domElement.removeEventListener("pointermove", onMove);
      renderer.domElement.removeEventListener("pointerup", onUp);
      renderer.domElement.removeEventListener("pointercancel", onUp);
      renderer.domElement.removeEventListener("wheel", onWheel);
      renderer.domElement.removeEventListener("touchstart", onTouchStart);
      renderer.domElement.removeEventListener("touchmove", onTouchMove);
      renderer.domElement.removeEventListener("touchend", onTouchEnd);
      renderer.domElement.removeEventListener("click", onClick);
      group.traverse((o) => {
        const mesh = o as THREE.Mesh;
        if (mesh.isMesh) {
          mesh.geometry.dispose();
          const m = mesh.material as THREE.Material | THREE.Material[];
          if (Array.isArray(m)) m.forEach((x) => x.dispose());
          else m.dispose();
        }
      });
      envTexture?.dispose();
      renderer.dispose();
      if (renderer.domElement.parentNode === mount) mount.removeChild(renderer.domElement);
    };
  }, []);

  /* ------------------------------------------------- apply visual state */
  useEffect(() => {
    stateRef.current.rotate = rotate;
    stateRef.current.autoOrbit = rotate;
  }, [rotate]);

  useEffect(() => {
    const { materials, meshes, clipping } = stateRef.current;
    const focus = scenario
      ? (SCENARIOS.find((sc) => sc.id === scenario)?.focus ?? [])
      : diseaseFocus;

    // Section view: clip the anterior half so the cavity and septal structures
    // are visible. Anything in front of the plane disappears, which is what a
    // real cross-section does.
    const on = section;
    for (const mat of materials.keys()) {
      const m = mat as THREE.Material & { userData?: Record<string, unknown> };
      if (!m.userData) m.userData = {};
      if (on) {
        m.clippingPlanes = [clipping[0]];
        m.clipShadows = false;
        m.side = THREE.DoubleSide;
      } else {
        m.clippingPlanes = null;
        m.side = THREE.FrontSide;
      }
      (m as THREE.MeshStandardMaterial).needsUpdate = true;
    }
    if (on) {
      // Place the plane just in front of the atrioventricular plane.
      clipping[0].constant = 0.34;
    }

    for (const [id, objects] of Object.entries(meshes)) {
      const inFocus = focus !== null && focus.includes(id);
      const outOfFocus = focus !== null && !inFocus;
      const isShell = id === "pericardium" || id === "purkinje";
      for (const obj of objects) {
        obj.traverse((o) => {
          const mesh = o as THREE.Mesh;
          if (!mesh.isMesh) return;
          if (hidden.has(id)) {
            mesh.visible = false;
            return;
          }
          mesh.visible = true;
          const mat = mesh.material as THREE.MeshStandardMaterial;
          const base = materials.get(mat);
          if (!base) return;
          const highlighted = active === id || inFocus;
          const dimmed = (active !== null && active !== id && !highlighted) || outOfFocus;
          mat.color.setHex(base.color);
          mat.emissive.setHex(highlighted ? base.color : 0x000000);
          mat.emissiveIntensity = active === id ? 0.62 : inFocus ? 0.3 : 1;
          const shellFactor = isShell ? 0.75 : 1;
          mat.opacity = outOfFocus ? base.opacity * 0.09 : dimmed ? base.opacity * 0.24 : base.opacity * shellFactor;
          mat.transparent = true;
          mat.depthWrite = !isShell;
        });
      }
    }
  }, [active, hidden, section, scenario, diseaseFocus]);

  const info = STRUCTURES.find((s) => s.id === active);
  const hex = (id: string) => `#${(COLORS[id] ?? 0xcccccc).toString(16).padStart(6, "0")}`;

  return (
    <div className="grid gap-3 lg:grid-cols-3">
      {/* ------------------------------------------------------- viewport */}
      <div className="glass relative overflow-hidden lg:col-span-2">
        <div
          ref={mountRef}
          className="h-[440px] w-full cursor-grab active:cursor-grabbing sm:h-[540px]"
          role="img"
          aria-label={
            lang === "fa"
              ? "مدل سه‌بعدی تعاملی قلب: بکشید تا بچرخد، اسکرول برای بزرگ‌نمایی، روی ساختار کلیک کنید"
              : "Interactive 3D heart: drag to rotate, scroll to zoom, click a structure"
          }
        />
        {error && (
          <div className="absolute inset-0 grid place-items-center p-6 text-center">
            <p className="max-w-xs text-sm text-fg-muted">
              {lang === "fa"
                ? "WebGL در این مرورگر در دسترس نیست، بنابراین مدل سه‌بعدی رسم نمی‌شود."
                : "WebGL is not available in this browser, so the 3D model cannot render."}
            </p>
          </div>
        )}
        {!error && (
          <div className="pointer-events-none absolute inset-x-0 bottom-0 flex flex-wrap items-end justify-between gap-2 p-3">
            <p className="rounded-lg bg-black/45 px-2.5 py-1 text-[10.5px] text-fg-muted backdrop-blur">
              {lang === "fa"
                ? "بکشید تا بچرخد · اسکرول = بزرگ‌نمایی · کلیک = انتخاب"
                : "Drag to rotate · scroll to zoom · click to select"}
            </p>
            <div className="pointer-events-auto flex gap-1.5">
              <button
                onClick={() => setRotate((r) => !r)}
                aria-pressed={rotate}
                className="chip bg-black/45 backdrop-blur"
              >
                {rotate ? (lang === "fa" ? "توقف چرخش" : "Pause") : lang === "fa" ? "چرخش" : "Rotate"}
              </button>
              <button
                onClick={() => {
                  setSection((s) => !s);
                  if (!section) setHidden(new Set(["pericardium"]));
                  else setHidden(new Set());
                }}
                aria-pressed={section}
                className={`chip backdrop-blur ${
                  section ? "border-accent/50 bg-accent/15 text-accent-soft" : "bg-black/45"
                }`}
              >
                {lang === "fa" ? "نمای مقطع" : "Section view"}
              </button>
            </div>
          </div>
        )}
      </div>

      {/* --------------------------------------------------------- panel */}
      <div className="space-y-3">
        <div className="glass p-4">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-[13px] font-semibold text-fg-strong">
              {info ? (lang === "fa" ? info.name_fa : info.name_en) : lang === "fa" ? "ساختارها" : "Structures"}
            </h3>
            {info && (
              <span
                className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full ring-2 ring-white/15"
                style={{ backgroundColor: hex(info.id) }}
                aria-hidden
              />
            )}
          </div>
          <p className="mt-1.5 text-[12px] leading-relaxed text-fg-muted">
            {info
              ? lang === "fa"
                ? info.note_fa
                : info.note_en
              : lang === "fa"
                ? "یک ساختار را در مدل انتخاب کنید یا از فهرست زیر برگزینید."
                : "Select a structure in the model, or pick one from the list below."}
          </p>
          {active && (
            <div className="mt-2.5 flex gap-1.5">
              <button
                onClick={() =>
                  setHidden((h) => {
                    const n = new Set(h);
                    if (n.has(active)) n.delete(active);
                    else n.add(active);
                    return n;
                  })
                }
                className="btn-ghost !px-2.5 !py-1 !text-[11px]"
              >
                {hidden.has(active)
                  ? lang === "fa"
                    ? "نمایش"
                    : "Show"
                  : lang === "fa"
                    ? "پنهان"
                    : "Hide"}
              </button>
              <button onClick={() => setActive(null)} className="btn-ghost !px-2.5 !py-1 !text-[11px]">
                {lang === "fa" ? "بازنشانی" : "Reset"}
              </button>
            </div>
          )}
        </div>

        <div className="glass p-3">
          <h3 className="text-[11px] font-semibold uppercase tracking-wider text-fg-muted">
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
                aria-pressed={scenario === sc.id}
                className={`rounded-lg px-2 py-1 text-[10.5px] font-medium ring-1 transition ${
                  scenario === sc.id
                    ? "bg-critical/15 text-critical ring-critical/30"
                    : "text-fg-muted ring-transparent hover:bg-white/5 hover:text-fg"
                }`}
              >
                {lang === "fa" ? sc.label_fa : sc.label_en}
              </button>
            ))}
          </div>
          {scenario && (
            <p className="mt-2 rounded-lg border border-white/10 bg-white/[0.03] p-2.5 text-[11.5px] leading-relaxed text-fg">
              {lang === "fa"
                ? SCENARIOS.find((sc) => sc.id === scenario)?.note_fa
                : SCENARIOS.find((sc) => sc.id === scenario)?.note_en}
            </p>
          )}
          {!scenario && diseaseFocus && (
            <p className="mt-2 rounded-lg border border-accent/25 bg-accent/10 p-2.5 text-[11.5px] leading-relaxed text-fg">
              <span className="font-semibold text-accent-soft">
                {diseaseLabel ?? (lang === "fa" ? "تمرکز بیماری" : "Disease focus")}
              </span>
              {" — "}
              {lang === "fa"
                ? "ساختارهای درگیر در مدل برجسته شده‌اند."
                : "The affected structures are highlighted in the model."}
            </p>
          )}
        </div>

        <div className="glass max-h-[300px] overflow-y-auto p-2 scrollbar-thin">
          {STRUCTURES.map((s) => (
            <button
              key={s.id}
              onClick={() => setActive(s.id)}
              aria-pressed={active === s.id}
              className={`flex w-full items-center gap-2.5 rounded-lg px-2.5 py-1.5 text-start text-[12px] transition ${
                active === s.id ? "bg-accent/12 text-accent-soft" : "text-fg hover:bg-white/5"
              } ${hidden.has(s.id) ? "opacity-40" : ""}`}
            >
              <span
                className="h-2.5 w-2.5 shrink-0 rounded-full ring-1 ring-white/20"
                style={{ backgroundColor: hex(s.id) }}
                aria-hidden
              />
              {lang === "fa" ? s.name_fa : s.name_en}
            </button>
          ))}
        </div>

        <p className="rounded-xl border border-amberish-500/20 bg-amberish-500/[0.06] p-3 text-[11px] leading-relaxed text-fg-muted">
          {lang === "fa"
            ? "مدل شماتیک و آموزشی است، نه بازسازی آناتومیک بیمار. هندسه از نسبت‌های آناتومیک ساخته شده، نه از تصویربرداری؛ برای استفاده بالینی، مش دارای مجوز و بازبینی متخصص لازم است."
            : "Stylised educational model — not a patient anatomical reconstruction. Geometry is generated from anatomical proportions, not from imaging; clinical use requires a licensed mesh with expert review."}
        </p>
      </div>
    </div>
  );
}
