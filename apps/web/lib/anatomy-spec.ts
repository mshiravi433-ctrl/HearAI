/**
 * Anatomical coordinate contract for the 3D heart.
 *
 * Everything that positions anatomy lives here, so the scene can be checked
 * against anatomy without a GPU. `lib/anatomy.test.mjs` imports this module and
 * asserts the invariants that a TypeScript compiler cannot see — above all
 * laterality, which the previous model got wrong (it declared "+X is the
 * patient's left" and then placed the right ventricle at +X).
 *
 * COORDINATES
 * -----------
 *   +X  →  the patient's LEFT      (viewer's right in an anterior view)
 *   +Y  →  SUPERIOR
 *   +Z  →  ANTERIOR                (towards the viewer)
 *
 * Units are arbitrary "model units": the ventricular mass spans roughly
 * 2.6 units from base to apex, which is the scale the camera is framed around.
 *
 * ORIENTATION FACTS THIS ENCODES
 * ------------------------------
 *  · The left ventricle forms the apex and sits on the patient's left.
 *  · The right ventricle is anterior and on the patient's right; it wraps the
 *    LV's antero-right surface and does not reach the apex (the LV does).
 *  · The right atrium is the right-most chamber; the left atrium is posterior.
 *  · The pulmonary trunk arises anteriorly and to the LEFT of the aortic root.
 *  · The ascending aorta is right of the pulmonary trunk; the arch crosses
 *    posteriorly to the patient's left and descends on the left.
 *  · The LAD runs in the anterior interventricular groove, so it sits between
 *    the ventricles, slightly towards the patient's left at the apex.
 */

export const AXES = {
  x: "patient's left",
  y: "superior",
  z: "anterior",
} as const;

export type Vec3 = [number, number, number];

/** Key anatomical landmarks, in the coordinate system documented above. */
export const LANDMARKS = {
  /** Centroid of the left ventricular mass (patient's left, forms the apex). */
  lvCentroid: [0.30, -0.14, 0.10] as Vec3,
  /** Centroid of the right ventricular free wall (patient's right, anterior). */
  rvCentroid: [-0.46, -0.04, 0.34] as Vec3,
  /** Left atrium (patient's left, posterior). */
  laCentroid: [0.34, 0.86, -0.72] as Vec3,
  /** Right atrium (patient's right, posterior-labial). */
  raCentroid: [-0.62, 0.72, -0.34] as Vec3,
  /** The ventricular apex — the lowest, most lateral point of the heart. */
  apex: [0.42, -1.62, 0.16] as Vec3,
  /** Aortic root, wedged centrally and slightly right of the PA. */
  aorticRoot: [-0.06, 0.94, 0.02] as Vec3,
  /** Pulmonary trunk origin: anterior and to the LEFT of the aortic root. */
  paTrunk: [0.30, 0.90, 0.46] as Vec3,
  /** Highest point of the aortic arch. */
  archApex: [0.34, 2.44, -0.72] as Vec3,
  /** Where the arch becomes the descending aorta (patient's left, posterior). */
  archEnd: [0.62, 1.92, -1.30] as Vec3,
  /** Superior vena cava, entering the roof of the right atrium. */
  svc: [-0.66, 1.62, -0.36] as Vec3,
  /** Inferior vena cava, entering the floor of the right atrium. */
  ivc: [-0.62, 0.18, -0.50] as Vec3,
  /** Sinoatrial node: at the SVC–right atrial junction. */
  saNode: [-0.70, 1.30, -0.30] as Vec3,
  /** Atrioventricular node: in the triangle of Koch, near the septum. */
  avNode: [-0.10, 0.52, -0.10] as Vec3,
} as const;

/**
 * The atrioventricular plane separating atria from ventricles. Valves sit here;
 * everything above is atrium, everything below is ventricle. A model that
 * stacks chambers without such a plane cannot show where the valves are.
 */
export const AV_PLANE_Y = 0.74;

/** Mitral annulus: left AV valve, tilted so its anterior leaflet faces the LVOT. */
export const MITRAL_ANNULUS = {
  centre: [0.26, AV_PLANE_Y, -0.06] as Vec3,
  radius: 0.40,
  tilt: -0.16,
};

/** Tricuspid annulus: right AV valve, sits lower than the mitral annulus. */
export const TRICUSPID_ANNULUS = {
  centre: [-0.44, AV_PLANE_Y - 0.14, -0.12] as Vec3,
  radius: 0.44,
  tilt: -0.10,
};

/**
 * Wall thickness. The LV wall is roughly three times the RV free wall, which is
 * why pressure overload thickens the LV and volume overload dilates it.
 *
 * REAL RATIO. In life the LV free wall (~10 mm) is not "a bit thicker" than the
 * RV (~4 mm): it is two and a half times thicker, and the interventricular
 * septum is thicker again (~11 mm). The earlier numbers here (0.13 vs 0.045)
 * were in the right direction but far too close together to read on screen, and
 * because the cavity is carved as `outer − wall`, they also left the ventricle
 * a nearly solid block that the section view could not open.
 *
 * These are fractions of the model's half-width (EXTENT.maxRadius ≈ 1.0), so
 * lv: 0.19 is about a fifth of the chamber radius — close to life, where the LV
 * cavity radius is ~2.5 cm against a 1 cm wall.
 */
export const WALLS = {
  lv: 0.19,
  /** Septum is thicker than either free wall, which is why HOCM targets it. */
  septum: 0.21,
  rv: 0.07,
  /** Atrial walls are thinner still — they are volume reservoirs, not pumps. */
  atrium: 0.035,
};

/**
 * The ventricular cavities, as a fraction of the outer surface at the same
 * height. The cavity is a *field of its own*, subtracted from the epicardial
 * field, rather than the outer surface with a constant offset — because a real
 * cavity does not hug the epicardium. The LV cavity is a tapered cylinder whose
 * long axis runs base-to-apex; the RV cavity is a crescent applied against the
 * septum and does not reach the apex.
 */
export const CAVITY = {
  /** Radius of the LV cavity at the widest point, in model units. */
  lvRadius: 0.60,
  /** Where that widest point sits, as a fraction 0=apex .. 1=base. */
  lvBulge: 0.42,
  /** How much the LV cavity tapers toward the apex (1 = lollipop, 0 = cylinder). */
  lvApexTaper: 0.86,
  /** Half-width of the RV cavity, which is a sliver against the septum. */
  rvRadius: 0.34,
  /** The RV cavity stops this far above the apex — the LV forms the apex alone. */
  rvApexStop: 0.30,
};

/**
 * Where the ventricular walls are actually thick. The septum is not a thin
 * membrane between the chambers: it is a slab of muscle, and it is why a
 * septal infarct differs from a free-wall one. Declared here so the field is
 * built from named anatomical regions rather than tuned numbers.
 */
export const SEPTUM = {
  /** Plane offset of the septal midline from the model centre, in x. */
  offset: -0.10,
  /** Half-thickness of the septal slab. */
  halfWidth: 0.20,
  /** Septal tilt: the septum runs from anterior-right to posterior-left. */
  tilt: 0.22,
};

/**
 * The four valves, by their real leaflet counts and the vessels they guard.
 * The 3D scene used to draw the aortic and pulmonary valves as annulus rings
 * only, so a reader could not tell that the aortic valve is tricuspid and the
 * mitral is bicuspid — the single most examined fact about them.
 */
export const VALVES = {
  aortic: { centre: [-0.02, 0.86, 0.04] as Vec3, radius: 0.20, tilt: 0.0, leaflets: 3,
    name_en: "Aortic valve", name_fa: "دریچه آئورت",
    note_en: "Tricuspid; three cusps. Bicuspid anatomy in 1–2% is the commonest congenital cardiac anomaly.",
    note_fa: "سه‌لتی؛ سه کاسپ. دریچه دولتی در ۱ تا ۲٪ شایع‌ترین ناهنجاری مادرزادی قلبی است." },
  pulmonary: { centre: [0.22, 0.90, 0.40] as Vec3, radius: 0.19, tilt: 0.0, leaflets: 3,
    name_en: "Pulmonary valve", name_fa: "دریچه ریوی",
    note_en: "Tricuspid; the most anterior valve, which is why it is the easiest to image on echo.",
    note_fa: "سه‌لتی؛ قدامی‌ترین دریچه، به همین دلیل آسان‌ترین دریچه برای تصویربرداری با اکو است." },
} as const;

/** Chamber extents (base to apex) used to shape the epicardial mass. */
export const EXTENT = {
  /** Top of the ventricular mass, at the AV plane. */
  ventricularTop: AV_PLANE_Y,
  /** Bottom of the ventricular mass, at the apex. */
  ventricularBottom: LANDMARKS.apex[1] - 0.06,
  /** Largest cross-sectional radius of the ventricular mass. */
  maxRadius: 1.02,
};

/**
 * Grooves are the epicardial landmarks that make a heart read as a heart: the
 * coronary arteries run *inside* them, so a model without grooves looks like a
 * bag with tubes stuck on.
 */
export const GROOVES = {
  /** Anterior interventricular sulcus (LAD), sweeping from base towards apex. */
  anteriorIV: [
    [-0.18, 0.76, 0.74],
    [-0.06, 0.34, 0.86],
    [0.06, -0.20, 0.88],
    [0.20, -0.86, 0.70],
    [0.32, -1.30, 0.42],
  ] as Vec3[],
  /** Posterior interventricular sulcus (PDA in right-dominant hearts). */
  posteriorIV: [
    [-0.10, 0.72, -0.66],
    [0.02, 0.24, -0.80],
    [0.14, -0.40, -0.74],
    [0.28, -1.00, -0.50],
  ] as Vec3[],
  /** Right AV groove (RCA), from the aortic root round the right border. */
  rightAV: [
    [-0.30, 0.80, 0.20],
    [-0.72, 0.66, 0.42],
    [-0.94, 0.26, 0.20],
    [-0.92, -0.18, -0.22],
  ] as Vec3[],
  /** Left AV groove (LCx), running round the left border. */
  leftAV: [
    [-0.22, 0.80, 0.20],
    [0.52, 0.66, 0.44],
    [0.94, 0.20, 0.10],
    [0.92, -0.26, -0.40],
  ] as Vec3[],
} as const;

/**
 * The four pulmonary veins enter the posterior wall of the left atrium. They
 * are why atrial fibrillation is treated by isolating the pulmonary veins, so
 * they are modelled as real ostia rather than decorative tubes.
 */
export const PULMONARY_VEINS: { centre: Vec3; radius: number; length: number; tilt: number }[] = [
  { centre: [0.10, 1.26, -0.94], radius: 0.075, length: 0.44, tilt: 0.55 },
  { centre: [0.16, 0.82, -1.00], radius: 0.068, length: 0.40, tilt: 0.30 },
  { centre: [0.90, 1.22, -0.80], radius: 0.075, length: 0.46, tilt: -0.42 },
  { centre: [0.92, 0.80, -0.86], radius: 0.068, length: 0.42, tilt: -0.24 },
];

/**
 * The coronary sinus: the great cardiac vein after it is joined by the middle
 * and small cardiac veins, running in the posterior left AV groove and emptying
 * into the right atrium at the Thebesian valve.
 *
 * It is in the reference model by name and it earns the place: it is the venous
 * drainage of most of the heart, the landmark for the triangle of Koch, and the
 * route by which a biventricular pacemaker's left ventricular lead reaches the
 * epicardial surface of the LV — which is why CRT depends on its anatomy.
 */
export const CORONARY_SINUS = {
  /** From the great cardiac vein at the left AV groove round to the RA ostium. */
  path: [
    [0.62, 0.30, -0.52],
    [0.30, 0.44, -0.76],
    [-0.10, 0.48, -0.80],
    [-0.44, 0.50, -0.62],
  ] as Vec3[],
  radius: 0.062,
  ostium: [-0.52, 0.52] as [number, number],
};

/**
 * A point on the epicardial mass, used to seat coronary arteries in grooves.
 * Declared as data so tests can check that a vessel stays on the surface.
 */
export function onSurface(theta: number, y: number, radii = EXTENT.maxRadius): Vec3 {
  // The ventricular mass is elliptical in cross-section, deeper than it is wide.
  const depth = 0.86;
  const x = Math.cos(theta) * radii;
  const z = Math.sin(theta) * radii * depth;
  return [x, y, z];
}
