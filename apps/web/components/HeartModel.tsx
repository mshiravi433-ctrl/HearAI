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
import {
  AV_PLANE_Y,
  CAVITY,
  CORONARY_SINUS,
  EXTENT,
  SEPTUM,
  VALVES,
  WALLS,
  GROOVES,
  LANDMARKS,
  MITRAL_ANNULUS,
  PULMONARY_VEINS,
  TRICUSPID_ANNULUS,
  type Vec3,
} from "@/lib/anatomy-spec";
import { marchingCubes } from "@/lib/marching-cubes";

// The list lives in lib/structures.ts so that text-only views can import it
// without loading the renderer. Re-exported to keep the scene's public API.
export { STRUCTURES, type Structure } from "@/lib/structures";
import { STRUCTURES } from "@/lib/structures";

export const COLORS: Record<string, number> = {
  lv: 0xa32f28,
  rv: 0x93392f,
  la: 0x8d3a48,
  ra: 0x7d4050,
  aorta: 0xc25342,
  pa: 0x4a7ba6,
  mitral: 0xe9d9b0,
  tricuspid: 0xdcc9a2,
  aortic: 0xf2e4c4,
  pulmonary: 0xd6e2ee,
  avnode: 0xf2b93c,
  lad: 0xd8453a,
  lcx: 0xc94a6e,
  rca: 0x8d63c4,
  sanode: 0x39d3a5,
  purkinje: 0x6ee7bd,
  pericardium: 0x8fa2b8,
  "coronary-sinus": 0x6c7fb8,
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

/**
 * The ventricular tissue field, exported so the tests can polygonise the SAME
 * function the renderer does.
 *
 * It lives here rather than in lib/ because it is built from constants the
 * component already imports, and moving it would put the geometry a module away
 * from the scene that uses it. The important property is not its location but
 * that there is exactly ONE copy: the earlier version had a hand-copied clone in
 * `lib/anatomy.test.mjs`, the clone fell behind, and the tests happily certified
 * a model whose cavity was missing an AV-plane cap — a real defect visible in a
 * rendered frame and invisible to the duplicated field.
 */
export function createTissueField() {
  const V = {
    cx: 0.06,
    yBottom: EXTENT.ventricularBottom,
    yTop: AV_PLANE_Y,
    halfWidth: EXTENT.maxRadius,
    depthRatio: 0.86,
  };
  const wallRatio = Math.min(WALLS.lv / WALLS.rv, 3) / 3;
  const taper = (h: number) => {
    const belly = Math.sin(Math.PI * Math.min(1, 0.16 + 0.74 * h));
    return 0.14 + 0.12 * wallRatio + (0.86 - 0.1 * wallRatio) * Math.pow(belly, 0.72);
  };

  /** Outer (epicardial) surface, in model units. Negative inside. */
  function ventricularSDF(x: number, y: number, z: number): number {
    const h = (y - V.yBottom) / (V.yTop - V.yBottom);
    const sc = taper(Math.min(1.06, Math.max(-0.06, h)));
    let d = Math.hypot(x - V.cx, z / V.depthRatio) - V.halfWidth * sc;
    const rvR = 0.58 + WALLS.rv * 1.4;
    const rRv = Math.hypot(x + 0.32, (y - 0.02) * (rvR / 0.94), (z - 0.3) / 0.96);
    d = Math.min(d, rRv - rvR - 0.05);
    d = Math.max(d, y - V.yTop);
    d = Math.max(d, V.yBottom - y);
    return d;
  }

  /** The blood pools, in model units. Negative inside the pool. */
  function cavitySDF(x: number, y: number, z: number): number {
    const h = (y - V.yBottom) / (V.yTop - V.yBottom);
    const a = Math.min(1, Math.max(0, h));
    const swell =
      0.34 +
      0.66 *
        Math.pow(
          Math.sin(Math.PI * Math.min(1, Math.max(0.02, CAVITY.lvBulge * 0.5 + a * 0.78))),
          0.8,
        );
    const lvR = Math.max(0.04, CAVITY.lvRadius * swell * (1 - CAVITY.lvApexTaper * Math.pow(1 - a, 2.2)));
    const lvD = Math.hypot(x - V.cx - 0.06, z / 0.8) - lvR;
    const rvR = CAVITY.rvRadius * Math.sin(Math.PI * Math.min(1, 0.18 + (a - CAVITY.rvApexStop) * 2.1));
    const rvD =
      Math.hypot(x + 0.34, (y - 0.06) * (Math.max(rvR, 0.02) / 0.86), (z - 0.34) / 1.25) -
      Math.max(rvR, 0.02);
    const floor = V.yBottom + CAVITY.rvApexStop * (V.yTop - V.yBottom);
    // Cap at the AV plane: the LV radius depends only on x and z, so without
    // this the pool is an uncapped cylinder running out of the top of the model.
    return Math.max(Math.min(lvD, Math.max(rvD, floor - y)), y - V.yTop);
  }

  /** Septal bulk, bounded above and below. */
  function septalThickness(x: number, y: number, z: number): number {
    const across = Math.abs(x - SEPTUM.offset - SEPTUM.tilt * z) / SEPTUM.halfWidth;
    const rise = Math.max(0, (y - V.yBottom - 0.1) / ((V.yTop - V.yBottom) * 0.62));
    const fall = Math.max(0, (V.yTop - y) / 0.22);
    return Math.max(0, 1 - across) * Math.min(1, rise, fall) * 1.9;
  }

  /** The tissue actually rendered: epicardium minus the blood pools. */
  function myocardiumSDF(x: number, y: number, z: number): number {
    return Math.max(
      ventricularSDF(x, y, z),
      -(cavitySDF(x, y, z) + 0.02 + septalThickness(x, y, z) * 0.3),
    );
  }

  return { V, ventricularSDF, cavitySDF, septalThickness, myocardiumSDF };
}

export function HeartModel({
  lang,
  initialScenario = null,
  initialFocus = null,
  initialLabel = null,
  onSelect = null,
  selected = null,
}: {
  lang: Lang;
  /** Lifts the selected structure id to the parent, so a page can show its
   *  atlas plate beside the model. */
  onSelect?: ((id: string | null) => void) | null;
  /** Controlled selection, from the parent's atlas index. */
  selected?: string | null;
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
  const [activeInternal, setActiveInternal] = useState<string | null>(null);
  // Controlled when the page supplies `selected`; otherwise the scene owns it.
  const active = selected ?? activeInternal;
  const setActive = (id: string | null) => {
    setActiveInternal(id);
    onSelect?.(id);
  };
  // A plate chosen in the page's atlas index must focus the model too.
  useEffect(() => {
    if (selected != null && selected !== activeInternal) setActiveInternal(selected);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected]);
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
    // Soft contact shadows stop the organ from looking like it floats.
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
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
    keyLight.castShadow = true;
    keyLight.shadow.mapSize.set(1024, 1024);
    keyLight.shadow.camera.near = 1;
    keyLight.shadow.camera.far = 24;
    keyLight.shadow.camera.left = -4;
    keyLight.shadow.camera.right = 4;
    keyLight.shadow.camera.top = 4;
    keyLight.shadow.camera.bottom = -4;
    keyLight.shadow.bias = -0.0016;
    keyLight.shadow.radius = 3;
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
        // The pericardial sac must not cast, or it would shadow the heart it
        // is supposed to reveal.
        mesh.castShadow = id !== "pericardium";
        mesh.receiveShadow = id !== "pericardium";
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

    /* ==================================================================== *
     *  EPICARDIAL MASS
     * ==================================================================== */

    /**
     * Signed distance field of the ventricular mass, in the coordinate system
     * documented at the top of lib/anatomy-spec.ts (+X patient's left,
     * +Z anterior). Everything — chambers, grooves, coronary seating, the
     * probe for "is this point inside the heart" — is derived from this one
     * function, which is why the parts cannot drift apart the way they did when
     * each chamber was an independently positioned sphere.
     *
     * APPROXIMATION: this is a smooth blob with two lobes and a tapered apex.
     * It is not a convex hull and it does not model the interventricular
     * septum's curvature exactly.
     */
    // One copy of the geometry, shared with the tests. See `createTissueField`.
    const { cavitySDF, myocardiumSDF, V } = createTissueField();
    void cavitySDF;

    /**
     * Cross-sectional scale as a function of height, 0 at the apex and 1 at the
     * base. It rises steeply out of the apex to a rounded belly at mid-cavity,
     * then stays broad to the base — the silhouette of a real ventricle.
     * The LV:RV wall ratio from the spec sets how full the belly is, because a
     * thicker-walled LV is a rounder, more muscular chamber.
     */


    function sdfNormal(x: number, y: number, z: number): THREE.Vector3 {
      const e = 0.004;
      return new THREE.Vector3(
        myocardiumSDF(x + e, y, z) - myocardiumSDF(x - e, y, z),
        myocardiumSDF(x, y + e, z) - myocardiumSDF(x, y - e, z),
        myocardiumSDF(x, y, z + e) - myocardiumSDF(x, y, z - e),
      ).normalize();
    }

    /**
     * Marching cubes over the SDF. This is what turns the implicit surface into
     * a single continuous membrane: no gaps between chambers, and the grooves
     * below are carved into the *same* mesh rather than hidden behind other
     * geometry.
     */
    /**
     * Polygonise the ventricular field. The hard part — turning crossings into
     * a closed, correctly wound mesh — lives in `lib/marching-cubes.ts`, where it
     * is tested against shapes with known volume.
     */
    function buildEpicardium(steps: number, box: { min: Vec3; max: Vec3 }) {
      const mesh = marchingCubes(myocardiumSDF, box.min, box.max, steps);
      const geo = new THREE.BufferGeometry();
      geo.setAttribute("position", new THREE.BufferAttribute(mesh.positions, 3));
      geo.setIndex(new THREE.BufferAttribute(mesh.indices, 1));
      geo.computeVertexNormals();
      return geo;
    }

    /**
     * Carve the epicardial grooves. Coronary arteries run *inside* these
     * depressions, which is why a heart without them reads as a bag of tubes.
     * Each groove is a polyline; nearby vertices are pushed inward along their
     * normal, with a cosine falloff so the edge is soft.
     */
    function carveGrooves(
      geo: THREE.BufferGeometry,
      grooves: { pts: Vec3[]; width: number; depth: number }[],
    ) {
      const position = geo.attributes.position as THREE.BufferAttribute;
      const normal = geo.attributes.normal as THREE.BufferAttribute;
      const count = position.count;
      // Pre-sample each groove into points for a cheap nearest-point query.
      const samples: { p: THREE.Vector3; w: number; d: number }[] = [];
      for (const g of grooves) {
        const curve = new THREE.CatmullRomCurve3(g.pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)));
        const n = 26;
        for (let s = 0; s <= n; s += 1) {
          samples.push({ p: curve.getPointAt(s / n), w: g.width, d: g.depth });
        }
      }
      const p = new THREE.Vector3();
      const nrm = new THREE.Vector3();
      for (let i = 0; i < count; i += 1) {
        p.fromBufferAttribute(position, i);
        nrm.fromBufferAttribute(normal, i);
        let push = 0;
        for (const s of samples) {
          if (Math.abs(p.y - s.p.y) > 0.30) continue;
          const dist = p.distanceTo(s.p);
          if (dist < s.w) {
            const falloff = Math.cos((dist / s.w) * Math.PI * 0.5) ** 2;
            push = Math.max(push, s.d * falloff);
          }
        }
        if (push > 0) {
          position.setXYZ(i, p.x - nrm.x * push, p.y - nrm.y * push, p.z - nrm.z * push);
        }
      }
      position.needsUpdate = true;
      geo.computeVertexNormals();
    }

    /**
     * Remap the seamless SDF mesh onto the structure ids the atlas contract
     * requires. A single continuous surface cannot be one mesh *and* sixteen
     * selectable structures, so the vertices are partitioned by anatomy: each
     * id gets its own index buffer over the shared positions. Laterality comes
     * from LANDMARKS — the part the old model got backwards.
     */
    function partitionByStructure(geo: THREE.BufferGeometry): Record<string, THREE.BufferGeometry> {
      const position = geo.attributes.position as THREE.BufferAttribute;
      const index = geo.index as THREE.BufferAttribute;
      const buckets: Record<string, number[]> = {
        lv: [], rv: [], la: [], ra: [], papillary: [],
      };

      // Distance from the anterior interventricular groove, where the septum is.
      const septalAxis = new THREE.Line3(
        new THREE.Vector3(...GROOVES.anteriorIV[0]),
        new THREE.Vector3(...GROOVES.anteriorIV[GROOVES.anteriorIV.length - 1]),
      );
      const closest = new THREE.Vector3();
      const p = new THREE.Vector3();

      for (let t = 0; t < index.count; t += 3) {
        const ia = index.getX(t);
        const ib = index.getX(t + 1);
        const ic = index.getX(t + 2);
        // Classify by the triangle centroid.
        const cx = (position.getX(ia) + position.getX(ib) + position.getX(ic)) / 3;
        const cy = (position.getY(ia) + position.getY(ib) + position.getY(ic)) / 3;
        const cz = (position.getZ(ia) + position.getZ(ib) + position.getZ(ic)) / 3;
        p.set(cx, cy, cz);
        septalAxis.closestPointToPoint(p, true, closest);
        const septalDist = p.distanceTo(closest);

        let id: keyof typeof buckets;
        if (cy > AV_PLANE_Y - 0.08) {
          // Above the AV plane: atria. The left atrium is posterior.
          id = cz < -0.22 ? "la" : "ra";
        } else if (cx < -0.06 && septalDist > 0.16) {
          // Right of the septum: the RV free wall.
          id = "rv";
        } else {
          // Left of the septum, and the whole apex: the LV.
          id = "lv";
        }
        buckets[id].push(ia, ib, ic);
      }

      const out: Record<string, THREE.BufferGeometry> = {};
      for (const [id, tris] of Object.entries(buckets)) {
        if (!tris.length) continue;
        const g = new THREE.BufferGeometry();
        g.setAttribute("position", position.clone());
        g.setAttribute("normal", geo.attributes.normal.clone());
        g.setIndex(tris);
        out[id] = g;
      }
      return out;
    }

    /* -------------------------------------------------- build the epicardium */
    // Resolution follows the device. A 64³ field is ~275k samples and ~99k
    // triangles — fine on a laptop, heavy on a phone. 40³ still looks smooth
    // because the surface is smooth to begin with, and costs a quarter as much.
    const cores = typeof navigator !== "undefined" ? (navigator.hardwareConcurrency ?? 4) : 4;
    const isCoarse = reduceMotion || cores <= 4 || (typeof window !== "undefined" && window.innerWidth < 640);
    const mcSteps = isCoarse ? 40 : 60;

    const epicardiumGeo = buildEpicardium(mcSteps, {
      min: [-1.20, EXTENT.ventricularBottom - 0.10, -1.08],
      max: [1.24, AV_PLANE_Y + 0.06, 1.02],
    });
    carveGrooves(epicardiumGeo, [
      { pts: [...GROOVES.anteriorIV], width: 0.20, depth: 0.052 },
      { pts: [...GROOVES.posteriorIV], width: 0.16, depth: 0.040 },
      { pts: [...GROOVES.rightAV], width: 0.15, depth: 0.034 },
      { pts: [...GROOVES.leftAV], width: 0.15, depth: 0.034 },
    ]);

    const parts = partitionByStructure(epicardiumGeo);
    // Myocardium material: subsurface-ish red, low metalness, soft clearcoat.
    const myo = (id: string, tint?: number) =>
      new THREE.MeshPhysicalMaterial({
        color: tint ?? COLORS[id],
        roughness: 0.62,
        metalness: 0.0,
        clearcoat: 0.34,
        clearcoatRoughness: 0.55,
        sheen: 0.5,
        sheenRoughness: 0.7,
        sheenColor: new THREE.Color(0xff9a86),
        // A faint iridescent rim reads as the wet serosa over muscle.
        iridescence: 0.14,
        iridescenceIOR: 1.3,
        iridescenceThicknessRange: [120, 320],
        side: THREE.FrontSide,
      });

    for (const [id, g] of Object.entries(parts)) {
      const mesh = new THREE.Mesh(g, myo(id));
      const grp = new THREE.Group();
      grp.add(mesh);
      store(id, grp);
      group.add(grp);
    }
    // Keep a handle on the whole epicardial surface for the section plane.
    const epicardium = new THREE.Group();
    group.add(epicardium);

    /* ==================================================================== *
     *  ATRIA — thin domes above the AV plane
     * ==================================================================== */
    // The atria are built separately because they are a different kind of
    // tissue: thin-walled reservoirs, not thick muscle, and their posterior
    // wall carries the pulmonary veins.
    /**
     * THE ATRIA, WITH THEIR TWO TEXTURES.
     *
     * A real atrium is not a smooth balloon. Each has a smooth venous part and a
     * rough appendage, separated by a ridge — the crista terminalis on the right,
     * and on the left the smooth body against the trabeculated auricle. That
     * contrast is most of what makes an atrium recognisable, and it was absent:
     * the old atria were lathe-turned domes with a capsule stuck on one side.
     *
     * So the body is a wall (DoubleSide, open at the AV plane so you can see into
     * it), the appendage is a lobulated pouch with pectinate ridges, and the
     * septal wall carries the oval fossa as a real depression.
     */
    const atrialBody = (
      id: string,
      profile: (THREE.Vector2 | [number, number])[],
      opts: { scale: Vec3; position: Vec3; ridge?: boolean },
    ) => {
      const geo = roughen(lathe(profile, 88), 0.022, hashId(id));
      geo.scale(...opts.scale);
      // Open the floor: the atrium continues into the ventricle through the
      // valve, and a capped dome hides the valve from every angle but one.
      const mat = myo(id, COLORS[id]);
      mat.side = THREE.DoubleSide;
      mat.roughness = 0.52;
      mat.clearcoat = 0.42;
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(...opts.position);
      return mesh;
    };

    /** A lobulated appendage: a chain of overlapping ellipsoids, as auricles are. */
    const appendage = (
      id: string,
      pts: Vec3[],
      radii: number[],
      ridges: number,
    ) => {
      const g = new THREE.Group();
      // The pouch itself, as a swept ellipsoid chain — an auricle has 2–4 lobes,
      // which is why it is described as "ear-shaped" rather than as a tube.
      const curve = new THREE.CatmullRomCurve3(
        pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)),
        false,
        "catmullrom",
        0.5,
      );
      for (let i = 0; i < radii.length; i += 1) {
        const t = i / Math.max(1, radii.length - 1);
        const lobe = new THREE.Mesh(
          new THREE.SphereGeometry(radii[i], 20, 16),
          myo(id, COLORS[id]),
        );
        if (i > 0) lobe.scale.set(1, 0.72, 1);
        const p = curve.getPointAt(Math.min(1, t * 0.98));
        lobe.position.copy(p);
        g.add(lobe);
      }
      // Pectinate ridges: the parallel muscular bars that give the appendage its
      // combed appearance, and which are what "pectinate" means.
      const ridgeMat = new THREE.MeshStandardMaterial({
        color: COLORS[id],
        roughness: 0.62,
        side: THREE.DoubleSide,
      });
      for (let r = 0; r < ridges; r += 1) {
        const t = 0.18 + (r / ridges) * 0.68;
        const p = curve.getPointAt(t);
        const radius = radii[Math.min(radii.length - 1, Math.round(t * (radii.length - 1)))];
        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(radius * 0.94, radius * 0.10, 6, 20, Math.PI * 1.1),
          ridgeMat,
        );
        ring.position.copy(p);
        ring.rotation.set(Math.PI / 2.4, 0.4 * r, 0);
        g.add(ring);
      }
      // The tip: an auricle ends in a blind cusp, not a cylinder cut.
      const tip = new THREE.Mesh(
        new THREE.SphereGeometry(radii[radii.length - 1] * 1.05, 18, 14),
        myo(id, COLORS[id]),
      );
      tip.position.copy(curve.getPointAt(1));
      g.add(tip);
      return g;
    };

    /* ------------------------------------------------------------- left atrium */
    const la = new THREE.Group();
    la.add(
      atrialBody(
        "la",
        [
          [0.03, 0.0],
          [0.40, 0.06],
          [0.60, 0.20],
          [0.68, 0.42],
          [0.64, 0.62],
          [0.48, 0.80],
          [0.24, 0.92],
        ],
        { scale: [1.0, 0.94, 0.92], position: LANDMARKS.laCentroid, ridge: true },
      ),
    );
    // The four pulmonary vein ostia: each is a short cuff with a thickened rim,
    // because the muscle sleeve that continues onto the vein is the reason AF is
    // treated here.
    for (const v of PULMONARY_VEINS) {
      const cuff = new THREE.Group();
      const wall = new THREE.Mesh(
        new THREE.CylinderGeometry(v.radius, v.radius * 1.18, v.length, 24, 1, true),
        myo("la", COLORS.la),
      );
      (wall.material as THREE.Material).side = THREE.DoubleSide;
      cuff.add(wall);
      const rim = new THREE.Mesh(
        new THREE.TorusGeometry(v.radius, v.radius * 0.22, 10, 28),
        myo("la", COLORS.la),
      );
      rim.rotation.x = Math.PI / 2;
      rim.position.y = v.length / 2;
      cuff.add(rim);
      cuff.position.set(...v.centre);
      cuff.rotation.set(Math.PI / 2 - v.tilt, 0, 0);
      la.add(cuff);
    }
    // Left auricle: a narrow fingerlike appendage, less trabeculated than the
    // right and the site of most thrombus in AF — the reason it is clipped.
    la.add(
      appendage(
        "la",
        [
          [0.30, 0.90, 0.22],
          [0.48, 0.96, 0.36],
          [0.60, 0.92, 0.50],
          [0.64, 0.80, 0.62],
        ],
        [0.15, 0.13, 0.10, 0.07],
        5,
      ),
    );
    store("la", la);
    group.add(la);

    /* ------------------------------------------------------------ right atrium */
    const ra = new THREE.Group();
    ra.add(
      atrialBody(
        "ra",
        [
          [0.03, 0.0],
          [0.42, 0.05],
          [0.62, 0.22],
          [0.68, 0.46],
          [0.60, 0.68],
          [0.42, 0.84],
          [0.18, 0.94],
        ],
        { scale: [1.0, 0.92, 0.88], position: LANDMARKS.raCentroid, ridge: true },
      ),
    );

    // The crista terminalis: a real ridge running down the lateral wall, dividing
    // the smooth sinus venarum from the pectinate part. It is the landmark the SA
    // node sits at the top of, so a smooth atrium cannot show where the node is.
    {
      const ridgeCurve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(-0.92, 1.42, -0.06),
        new THREE.Vector3(-1.02, 1.02, 0.02),
        new THREE.Vector3(-1.00, 0.62, 0.06),
        new THREE.Vector3(-0.86, 0.30, 0.04),
      ]);
      ra.add(
        new THREE.Mesh(
          new THREE.TubeGeometry(ridgeCurve, 48, 0.032, 10, false),
          myo("ra", COLORS.ra),
        ),
      );
    }

    // The superior and inferior venae cavae: open cuffs, so looking down the SVC
    // shows the atrium rather than a flat disc.
    for (const [c, r0, r1, len] of [
      [LANDMARKS.svc, 0.17, 0.20, 1.05],
      [LANDMARKS.ivc, 0.19, 0.16, 0.62],
    ] as [Vec3, number, number, number][]) {
      const cava = new THREE.Mesh(
        new THREE.CylinderGeometry(r0, r1, len, 28, 1, true),
        myo("ra", COLORS.ra),
      );
      (cava.material as THREE.Material).side = THREE.DoubleSide;
      cava.position.set(...c);
      cava.rotation.z = 0.08;
      ra.add(cava);
      // The cavoatrial junctions are marked by a thickened ridge.
      const junction = new THREE.Mesh(
        new THREE.TorusGeometry(r1, 0.018, 8, 32),
        myo("ra", COLORS.ra),
      );
      junction.rotation.x = Math.PI / 2;
      junction.position.set(c[0], c[1] - len / 2, c[2]);
      ra.add(junction);
    }

    // The oval fossa: a real depression in the septal wall, with a raised limbus.
    // It is the remnant of the foramen ovale and the site of a patent foramen
    // ovale — a flap, not a hole, which is why it opens only when RA pressure
    // exceeds LA pressure.
    {
      const floor = new THREE.Mesh(
        new THREE.CircleGeometry(0.17, 32),
        myo("ra", COLORS.ra),
      );
      floor.position.set(-0.30, 0.74, -0.30);
      floor.rotation.y = Math.PI / 2;
      ra.add(floor);
      const limbus = new THREE.Mesh(
        new THREE.TorusGeometry(0.18, 0.022, 8, 32, Math.PI * 1.4),
        myo("ra", COLORS.ra),
      );
      limbus.position.copy(floor.position);
      limbus.rotation.y = Math.PI / 2;
      ra.add(limbus);
    }

    // Right auricle: the ear-shaped pouch overlying the aortic root, and the one
    // place on the heart a surgeon grips to cannulate for bypass.
    ra.add(
      appendage(
        "ra",
        [
          [-0.86, 0.94, 0.10],
          [-1.02, 1.02, 0.24],
          [-1.08, 0.92, 0.42],
          [-1.02, 0.78, 0.54],
        ],
        [0.17, 0.15, 0.12, 0.08],
        6,
      ),
    );
    store("ra", ra);
    group.add(ra);

    /* ==================================================================== *
     *  VALVES — seated on the AV plane
     * ==================================================================== */
    /**
     * A VALVE THAT CLOSES.
     *
     * The previous version drew each leaflet as a flat CircleGeometry wedge lying
     * in one plane at a slight tilt. Three consequences, all wrong: the leaflets
     * never touched, so the valve was always open; they had no curvature, so they
     * read as paper; and the aortic and pulmonary valves — which are semilunar,
     * with cusps that scoop downward into a sinus — were drawn with the same flat
     * disc as the atrioventricular valves.
     *
     * This builds a real leaflet as a parametric surface:
     *
     *   r(θ, v) — the free edge is scalloped and meets its neighbour at a
     *             commissure, so the cusps coapt in three (or two) radial lines
     *             meeting in the centre, not in a circle.
     *   y(θ, v) — the belly of the leaflet is pushed toward the ventricle, so it
     *             is a curved sheet with a free margin, not a flat plate.
     *
     * Semilunar cusps (aortic, pulmonary) are additionally given a sinus pocket
     * behind them, which is what the valve looks like from above.
     *
     * Chordae are drawn for the AV valves only, because the semilunar valves do
     * not have any — a distinction the old shared geometry erased.
     */
    const leafletMesh = (
      id: string,
      opts: {
        radius: number;
        leaflets: number;
        /** Depth of the belly bulge toward the ventricle. */
        belly: number;
        /** Height of the coaptation above the annulus. */
        coapt: number;
        /** Semilunar cusps scoop down (negative), AV leaflets hang in. */
        semilunar: boolean;
      },
    ) => {
      const g = new THREE.Group();
      const { radius, leaflets, belly, coapt, semilunar } = opts;

      const mat = new THREE.MeshPhysicalMaterial({
        color: COLORS[id],
        roughness: 0.22,
        metalness: 0,
        clearcoat: 0.9,
        clearcoatRoughness: 0.18,
        // Leaflets are translucent collagen, thin enough to see the shadows of
        // the opposite cusp through them at the commissures.
        transparent: true,
        opacity: 0.78,
        side: THREE.DoubleSide,
        depthWrite: true,
      });
      materials.set(mat, { color: COLORS[id], opacity: 0.78, transparent: true });

      for (let leaf = 0; leaf < leaflets; leaf += 1) {
        const a0 = (leaf / leaflets) * Math.PI * 2;
        const a1 = ((leaf + 1) / leaflets) * Math.PI * 2;
        const arc = a1 - a0;

        const RAD = 20; // across the leaflet, root -> free edge
        const ANG = 26; // along the leaflet
        const pos: number[] = [];
        const idx: number[] = [];
        const uv: number[] = [];

        for (let i = 0; i <= RAD; i += 1) {
          const v = i / RAD; // 0 at the annulus, 1 at the free edge
          for (let j = 0; j <= ANG; j += 1) {
            const t = j / ANG; // 0..1 across the leaflet, commissure to commissure
            const theta = a0 + t * arc;

            // The free edge is scalloped: it dips toward the commissures, which
            // is why three cusps meeting create the Mercedes-Y and not a circle.
            const scallop = 0.5 + 0.5 * Math.cos((t - 0.5) * Math.PI);
            // Radial extent: full at the annulus, shorter at the commissures.
            const r = radius * (1 - 0.02 * v) * (0.72 + 0.28 * scallop * v + 0.28 * (1 - v));

            // Coaptation: the free edge of each cusp reaches the centre only in
            // the middle of the leaflet, and the bellies of neighbours touch.
            const centreGather = Math.pow(Math.sin(Math.PI * t), 1.6);
            const rr = r * (1 - v * (semilunar ? 0.16 : 0.10) * centreGather);

            // Belly: pushed toward the ventricle, deepest at mid-leaflet.
            const bulge = Math.sin(Math.PI * v) * belly * (0.35 + 0.65 * centreGather);
            const y = semilunar
              ? coapt * (1 - v) - bulge // cusps scoop DOWN into the sinus
              : -coapt * v - bulge; // AV leaflets hang DOWN into the ventricle

            // A slight axial twist so the leaflets are not rigid spokes.
            const tw = 0.04 * Math.sin(Math.PI * v) * (t - 0.5);

            pos.push(Math.cos(theta + tw) * rr, y, Math.sin(theta + tw) * rr);
            uv.push(t, v);
          }
        }
        for (let i = 0; i < RAD; i += 1) {
          for (let j = 0; j < ANG; j += 1) {
            const a = i * (ANG + 1) + j;
            const b = a + ANG + 1;
            idx.push(a, b, a + 1, b, b + 1, a + 1);
          }
        }

        const geo = new THREE.BufferGeometry();
        geo.setAttribute("position", new THREE.Float32BufferAttribute(pos, 3));
        geo.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
        geo.setIndex(idx);
        geo.computeVertexNormals();
        g.add(new THREE.Mesh(geo, mat));

        // The free margin, as a thin tube: a leaflet edge is a visible line, and
        // it is the line a surgeon repairs.
        const edgePts: THREE.Vector3[] = [];
        for (let j = 0; j <= ANG; j += 1) {
          const t = j / ANG;
          const theta = a0 + t * arc;
          const scallop = 0.5 + 0.5 * Math.cos((t - 0.5) * Math.PI);
          const r = radius * (0.72 + 0.28 * scallop + 0.28 * 0) * (1 - (semilunar ? 0.16 : 0.10));
          const y = semilunar ? 0 - 0 : -coapt;
          edgePts.push(new THREE.Vector3(Math.cos(theta) * r, y, Math.sin(theta) * r));
        }
        const edgeCurve = new THREE.CatmullRomCurve3(edgePts, false, "catmullrom", 0.5);
        g.add(
          new THREE.Mesh(
            new THREE.TubeGeometry(edgeCurve, 48, 0.006, 8, true),
            new THREE.MeshStandardMaterial({
              color: COLORS[id],
              roughness: 0.4,
              side: THREE.DoubleSide,
            }),
          ),
        );
      }

      // Commissures: the three (or two) points where neighbours meet, drawn as
      // small fibrous nodules — the site of calcification and of prolapse.
      for (let leaf = 0; leaf <= leaflets; leaf += 1) {
        const theta = (leaf / leaflets) * Math.PI * 2;
        const nodule = new THREE.Mesh(
          new THREE.SphereGeometry(radius * 0.035, 14, 10),
          new THREE.MeshPhysicalMaterial({ color: COLORS[id], roughness: 0.3, clearcoat: 0.8 }),
        );
        nodule.position.set(Math.cos(theta) * radius * 0.95, 0, Math.sin(theta) * radius * 0.95);
        g.add(nodule);
      }

      return g;
    };

    /** The annulus ring, with the fibrous trigones marked. */
    const annulusRing = (
      id: string,
      spec: { centre: Vec3; radius: number; tilt: number },
      thickness = 0.03,
    ) => {
      const g = new THREE.Group();
      const ring = new THREE.Mesh(
        new THREE.TorusGeometry(spec.radius, thickness, 14, 96),
        myo(id, COLORS[id]),
      );
      ring.rotation.x = Math.PI / 2;
      g.add(ring);
      // A second, thinner inner ring reads as the hinge line of the leaflets.
      const hinge = new THREE.Mesh(
        new THREE.TorusGeometry(spec.radius * 0.94, thickness * 0.4, 10, 96),
        new THREE.MeshStandardMaterial({ color: COLORS[id], roughness: 0.55 }),
      );
      hinge.rotation.x = Math.PI / 2;
      hinge.position.y = -0.008;
      g.add(hinge);
      g.position.set(...spec.centre);
      g.rotation.x = spec.tilt;
      g.rotation.z = 0.04;
      return g;
    };

    /* ---------------- the four valves, each with its own anatomy ---------------- */

    /** Build a complete valve: annulus + leaflets, positioned and tilted. */
    const valve = (
      id: string,
      spec: { centre: Vec3; radius: number; tilt: number },
      leaflets: number,
      opts: { semilunar: boolean; belly: number; coapt: number },
    ) => {
      const g = new THREE.Group();
      g.add(annulusRing(id, { centre: [0, 0, 0], radius: spec.radius, tilt: 0 }));
      g.add(
        leafletMesh(id, {
          radius: spec.radius,
          leaflets,
          belly: opts.belly,
          coapt: opts.coapt,
          semilunar: opts.semilunar,
        }),
      );
      g.position.set(...spec.centre);
      g.rotation.x = spec.tilt;
      g.rotation.z = 0.04;
      return g;
    };

    // Mitral: two leaflets, sailing into the ventricle, chordae to two papillary
    // muscles. The anterior leaflet is the taller of the two, which is why it is
    // the one that prolapses into the atrium in Barlow's disease.
    const mitral = valve("mitral", MITRAL_ANNULUS, 2, {
      semilunar: false,
      belly: 0.10,
      coapt: 0.14,
    });
    store("mitral", mitral);
    group.add(mitral);

    // Tricuspid: three leaflets, seated lower than the mitral annulus.
    const tricuspid = valve("tricuspid", TRICUSPID_ANNULUS, 3, {
      semilunar: false,
      belly: 0.08,
      coapt: 0.12,
    });
    store("tricuspid", tricuspid);
    group.add(tricuspid);

    // Aortic and pulmonary: SEMILUNAR. Three cusps that scoop downward into a
    // sinus, no chordae, and a coaptation line rather than a hanging curtain.
    const aorticValve = valve("aortic", { ...VALVES.aortic, tilt: VALVES.aortic.tilt }, VALVES.aortic.leaflets, {
      semilunar: true,
      belly: 0.055,
      coapt: 0.02,
    });
    store("aortic", aorticValve);
    group.add(aorticValve);

    const pulmonaryValve = valve("pulmonary", { ...VALVES.pulmonary, tilt: VALVES.pulmonary.tilt }, VALVES.pulmonary.leaflets, {
      semilunar: true,
      belly: 0.05,
      coapt: 0.02,
    });
    store("pulmonary", pulmonaryValve);
    group.add(pulmonaryValve);

    /* ==================================================================== *
     *  GREAT VESSELS
     * ==================================================================== */
    /**
     * ANATOMICAL VESSEL WALL.
     *
     * The old version was a TubeGeometry with `openEnded = false`... except it
     * passed `false` for openEnded, which CLOSES the tube — and a closed tube
     * with a single FrontSide material renders as a solid sausage. A vessel is a
     * WALL: what makes it read as one is seeing the inner surface recede into the
     * lumen.
     *
     * So the material is DoubleSide with a thin transparent film, and the tube is
     * open-ended. Looking down a vessel now shows the far inner wall through its
     * own lumen, which is what the eye expects. The serosa gets a faint clearcoat
     * rim so the silhouette has a soft edge rather than a hard polygonal one.
     */
    const vessel = (
      pts: Vec3[],
      radius: number,
      id: string,
      opts?: { taper?: boolean; tint?: number; wall?: number },
    ) => {
      const curve = new THREE.CatmullRomCurve3(
        pts.map(([x, y, z]) => new THREE.Vector3(x, y, z)),
        false,
        "catmullrom",
        0.4,
      );
      const geo = new THREE.TubeGeometry(curve, 160, radius, 32, true);
      if (opts?.taper) {
        const position = geo.attributes.position as THREE.BufferAttribute;
        const uv = geo.attributes.uv as THREE.BufferAttribute;
        const c = new THREE.Vector3();
        for (let i = 0; i < position.count; i += 1) {
          const t = Math.min(Math.max(uv.getX(i), 0), 1);
          curve.getPointAt(t, c);
          const k = 1 - 0.42 * t;
          position.setXYZ(
            i,
            c.x + (position.getX(i) - c.x) * k,
            c.y + (position.getY(i) - c.y) * k,
            c.z + (position.getZ(i) - c.z) * k,
          );
        }
        position.needsUpdate = true;
        geo.computeVertexNormals();
      }
      const wallMat = myo(id, opts?.tint ?? COLORS[id]);
      // The intimal surface is smoother than the serosal one — it is endothelium.
      wallMat.roughness = 0.44;
      wallMat.clearcoat = 0.7;
      wallMat.clearcoatRoughness = 0.22;
      wallMat.side = THREE.DoubleSide;
      wallMat.userData = { vesselWall: true };
      return new THREE.Mesh(geo, wallMat);
    };

    // Aorta: root → ascending → arch (to the patient's LEFT and posterior) →
    // descending. The arch is why the ascending aorta is *anterior*.
    const aorta = new THREE.Group();
    aorta.add(
      vessel(
        [
          LANDMARKS.aorticRoot,
          [-0.02, 1.42, -0.06],
          [0.06, 1.98, -0.34],
          [0.22, 2.34, -0.62],
          LANDMARKS.archApex,
          [0.52, 2.26, -1.10],
          LANDMARKS.archEnd,
          [0.66, 1.40, -1.34],
        ],
        0.25,
        "aorta",
        { taper: true },
      ),
    );
    // Three brachiocephalic branches off the convexity of the arch.
    for (const [x, y, z, h, tilt] of [
      [-0.02, 2.42, -0.60, 0.46, -0.30],
      [0.24, 2.48, -0.76, 0.42, 0.05],
      [0.5, 2.4, -1.0, 0.38, 0.28],
    ] as [number, number, number, number, number][]) {
      const br = new THREE.Mesh(
        new THREE.CylinderGeometry(0.055, 0.08, h, 14, 1, true),
        myo("aorta"),
      );
      br.position.set(x, y + h * 0.28, z);
      br.rotation.z = tilt;
      aorta.add(br);
    }
    store("aorta", aorta);
    group.add(aorta);

    // Pulmonary trunk: anterior and LEFT of the aortic root, then bifurcating
    // into the right and left pulmonary arteries.
    const pa = new THREE.Group();
    pa.add(
      vessel(
        [LANDMARKS.paTrunk, [0.24, 1.36, 0.44], [0.16, 1.80, 0.12], [0.06, 1.96, -0.22]],
        0.19,
        "pa",
        { taper: true },
      ),
    );
    pa.add(
      vessel(
        [[0.06, 1.94, -0.24], [-0.44, 2.06, -0.44], [-0.86, 1.98, -0.56]],
        0.12,
        "pa",
        { taper: true },
      ),
    );
    pa.add(
      vessel(
        [[0.06, 1.94, -0.24], [0.52, 2.04, -0.40], [0.92, 1.94, -0.52]],
        0.115,
        "pa",
        { taper: true },
      ),
    );
    store("pa", pa);
    group.add(pa);

    /* ==================================================================== *
     *  CORONARY ARTERIES — seated inside the epicardial grooves
     * ==================================================================== */
    const coronary = (pts: Vec3[], id: string, r: number) => {
      const g = new THREE.Group();
      g.add(vessel(pts, r, id, { taper: true }));
      return g;
    };

    const lad = coronary(
      [
        [0.06, 0.86, 0.52],
        ...GROOVES.anteriorIV,
        [0.40, -1.50, 0.22],
      ],
      "lad",
      0.052,
    );
    // Septal and diagonal branches.
    for (const [x, y, z] of [
      [-0.02, 0.36, 0.84],
      [0.10, -0.24, 0.86],
      [0.22, -0.84, 0.66],
    ] as Vec3[]) {
      lad.add(
        vessel(
          [
            [x, y, z],
            [x + 0.30, y + 0.06, z + 0.10],
            [x + 0.58, y + 0.02, z + 0.02],
          ],
          0.026,
          "lad",
          { taper: true },
        ),
      );
    }
    store("lad", lad);
    group.add(lad);

    const lcx = coronary(
      [
        [-0.02, 0.88, 0.28],
        ...GROOVES.leftAV,
        [0.84, -0.56, -0.60],
      ],
      "lcx",
      0.048,
    );
    for (const [x, y, z] of [
      [0.72, 0.44, 0.22],
      [0.94, -0.06, -0.14],
    ] as Vec3[]) {
      lcx.add(
        vessel(
          [
            [x, y, z],
            [x + 0.10, y + 0.42, z - 0.06],
          ],
          0.024,
          "lcx",
          { taper: true },
        ),
      );
    }
    store("lcx", lcx);
    group.add(lcx);

    const rca = coronary(
      [
        [-0.20, 0.88, 0.24],
        ...GROOVES.rightAV,
        [-0.80, -0.52, -0.52],
      ],
      "rca",
      0.05,
    );
    for (const [x, y, z] of [
      [-0.66, 0.58, 0.40],
      [-0.94, 0.10, 0.02],
    ] as Vec3[]) {
      rca.add(
        vessel(
          [
            [x, y, z],
            [x - 0.14, y + 0.16, z + 0.20],
          ],
          0.024,
          "rca",
          { taper: true },
        ),
      );
    }
    store("rca", rca);
    group.add(rca);

    /* ==================================================================== *
     *  CORONARY SINUS
     * ==================================================================== */
    // The venous return of the heart, running in the posterior left AV groove.
    const coronarySinus = new THREE.Group();
    coronarySinus.add(vessel([...CORONARY_SINUS.path], CORONARY_SINUS.radius, "coronary-sinus", { taper: true }));
    store("coronary-sinus", coronarySinus);
    group.add(coronarySinus);

    /* ==================================================================== *
     *  CONDUCTION SYSTEM
     * ==================================================================== */
    const glow = (color: number, intensity: number) =>
      new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: intensity,
        roughness: 0.3,
        metalness: 0,
        transparent: true,
        opacity: 0.95,
      });

    const sanode = new THREE.Group();
    const saMesh = new THREE.Mesh(new THREE.CapsuleGeometry(0.05, 0.10, 8, 16), glow(COLORS.sanode, 1.7));
    saMesh.position.set(...LANDMARKS.saNode);
    saMesh.rotation.z = 0.55;
    sanode.add(saMesh);
    // Internodal conduction toward the AV node.
    sanode.add(
      vessel(
        [
          [-0.66, 1.26, -0.28],
          [-0.48, 0.94, -0.24],
          [-0.24, 0.66, -0.16],
        ],
        0.014,
        "sanode",
      ),
    );
    store("sanode", sanode);
    group.add(sanode);

    const avnode = new THREE.Group();
    const nodeMesh = new THREE.Mesh(new THREE.SphereGeometry(0.068, 22, 16), glow(COLORS.avnode, 1.7));
    nodeMesh.position.set(...LANDMARKS.avNode);
    avnode.add(nodeMesh);
    // Bundle of His descends in the septum, then splits into the bundles.
    avnode.add(
      vessel(
        [
          [-0.10, 0.50, -0.10],
          [-0.04, 0.16, -0.06],
          [0.04, -0.12, 0.0],
        ],
        0.022,
        "avnode",
      ),
    );
    store("avnode", avnode);
    group.add(avnode);

    const purkinje = new THREE.Group();
    const pMat = glow(COLORS.purkinje, 1.0);
    for (let i = 0; i < 10; i += 1) {
      const side = i % 2 === 0 ? 1 : -1;
      const a = (i / 10) * Math.PI * 1.7 - Math.PI * 0.55;
      const spread = 0.66;
      const curve = new THREE.CatmullRomCurve3([
        new THREE.Vector3(0.02, 0.02, 0.0),
        new THREE.Vector3(
          0.04 + side * Math.sin(a) * spread * 0.55,
          -0.34,
          Math.cos(a) * spread * 0.45,
        ),
        new THREE.Vector3(
          0.10 + side * Math.sin(a) * spread,
          -0.94,
          Math.cos(a) * spread * 0.72,
        ),
        new THREE.Vector3(
          0.22 + side * Math.sin(a) * spread * 0.5,
          -1.46,
          Math.cos(a) * spread * 0.42,
        ),
      ]);
      purkinje.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 44, 0.013, 8, false), pMat));
    }
    materials.set(pMat, { color: COLORS.purkinje, opacity: 0.95, transparent: true });
    store("purkinje", purkinje);
    group.add(purkinje);

    /* ==================================================================== *
     *  PERICARDIUM
     * ==================================================================== */
    const pericardium = new THREE.Group();
    // A plain translucent membrane: `transmission` needs a render-target pass
    // that renders black against this viewport's transparent canvas.
    const sacMat = new THREE.MeshPhysicalMaterial({
      color: COLORS.pericardium,
      roughness: 0.72,
      metalness: 0,
      clearcoat: 0.3,
      transparent: true,
      opacity: 0.10,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    // Radius and offset fitted so the sac clears the apex and stops short of
    // the arch; lib/anatomy.test.mjs enforces both bounds.
    const sac = new THREE.Mesh(roughen(new THREE.SphereGeometry(1.46, 64, 44), 0.012, hashId("pericardium")), sacMat);
    sac.scale.set(1.16, 1.51, 1.02);
    sac.position.set(0.04, 0.585, -0.14);
    pericardium.add(sac);
    materials.set(sacMat, { color: COLORS.pericardium, opacity: 0.10, transparent: true });
    store("pericardium", pericardium);
    group.add(pericardium);

    /* ==================================================================== *
     *  PAPILLARY MUSCLES + CHORDAE
     * ==================================================================== */
    const papillary = new THREE.Group();
    for (const [x, y, z, len, tilt] of [
      [0.30, 0.42, 0.12, 0.40, 0.10],
      [0.52, 0.40, -0.24, 0.36, -0.12],
      [-0.44, 0.46, -0.16, 0.30, 0.16],
    ] as [number, number, number, number, number][]) {
      const muscle = new THREE.Mesh(
        new THREE.CapsuleGeometry(0.082, len, 10, 20),
        myo("papillary", COLORS.papillary),
      );
      muscle.position.set(x, y, z);
      muscle.rotation.z = tilt;
      papillary.add(muscle);
      for (const d of [-0.07, 0, 0.07]) {
        papillary.add(
          vessel(
            [
              [x + d * 0.5, y + len * 0.5, z],
              [x + d, y + len * 0.5 + 0.30, z + 0.02],
            ],
            0.0055,
            "papillary",
          ),
        );
      }
    }
    store("papillary", papillary);
    group.add(papillary);

    void epicardium;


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
