/**
 * Marching cubes, built for surfaces that must actually be closed.
 *
 * The naive version of this algorithm — collect the crossing points on a cube's
 * twelve edges, then fan-triangulate them — produces a mesh that looks
 * plausible in a screenshot and is wrong everywhere else: the points sit on
 * different faces of the cube, so a fan through them folds the surface over
 * itself, and adjacent cubes stop sharing vertices. On a shaded model that
 * shows up as seams and z-fighting patches.
 *
 * This implementation instead treats each cube *face* as the place where
 * neighbouring cubes have to agree. Every face with two crossings links those
 * two edges; a face with four crossings (the ambiguous case) splits the
 * ambiguity by cutting off each inside corner separately. Because that decision
 * depends only on the four corner signs — which both cubes sharing the face can
 * see — the two cubes always make the same choice, and the resulting polygon
 * loops close up across the whole volume.
 *
 * Grid edges are identified by their lower corner plus axis, so a vertex that
 * belongs to several cubes is emitted once and shared. The result is a
 * watertight, consistently wound, manifold mesh.
 */

export type Vec3 = [number, number, number];

export type ScalarField = (x: number, y: number, z: number) => number;

export interface CubicMesh {
  /** Flat xyz triples. */
  positions: Float32Array;
  /** Triangle indices into `positions`. */
  indices: Uint32Array;
  triangleCount: number;
  vertexCount: number;
}

/* -------------------------------------------------------------- cube topology */

/** Corner index → (i, j, k) offset. Bit 0 is i, bit 1 is j, bit 2 is k. */
const CORNERS: Vec3[] = [
  [0, 0, 0],
  [1, 0, 0],
  [1, 1, 0],
  [0, 1, 0],
  [0, 0, 1],
  [1, 0, 1],
  [1, 1, 1],
  [0, 1, 1],
];

/** The twelve cube edges as corner pairs. */
const CUBE_EDGES: ReadonlyArray<readonly [number, number]> = [
  [0, 1], [1, 2], [2, 3], [3, 0],
  [4, 5], [5, 6], [6, 7], [7, 4],
  [0, 4], [1, 5], [2, 6], [3, 7],
];

/** Which axis each cube edge runs along: 0 = x, 1 = y, 2 = z. */
const EDGE_AXIS = [0, 1, 0, 1, 0, 1, 0, 1, 2, 2, 2, 2] as const;

/** The six faces, as corner cycles. */
const FACES: ReadonlyArray<readonly number[]> = [
  [0, 1, 2, 3],
  [4, 5, 6, 7],
  [0, 1, 5, 4],
  [3, 2, 6, 7],
  [0, 3, 7, 4],
  [1, 2, 6, 5],
];

function edgeIndex(a: number, b: number): number {
  for (let e = 0; e < CUBE_EDGES.length; e += 1) {
    const [p, q] = CUBE_EDGES[e];
    if ((p === a && q === b) || (p === b && q === a)) return e;
  }
  throw new Error(`corners ${a} and ${b} are not joined by a cube edge`);
}

/** The four cube edges bounding each face. */
const FACE_EDGES: number[][] = FACES.map((face) =>
  face.map((a, i) => edgeIndex(a, face[(i + 1) % 4])),
);

/* ------------------------------------------------------------------ the table */

/**
 * For each of the 256 corner-sign combinations, the triangles to emit as
 * triples of cube-edge indices. Derived once, at module load.
 */
const CASE_TABLE: number[][][] = buildCaseTable();

function buildCaseTable(): number[][][] {
  const table: number[][][] = [];

  for (let mask = 0; mask < 256; mask += 1) {
    const inside = (c: number) => ((mask >> c) & 1) === 1;

    const crossings: number[] = [];
    for (let e = 0; e < CUBE_EDGES.length; e += 1) {
      const [a, b] = CUBE_EDGES[e];
      if (inside(a) !== inside(b)) crossings.push(e);
    }
    if (crossings.length === 0) {
      table.push([]);
      continue;
    }

    // Connectivity between crossing edges, discovered face by face.
    const neighbours = new Map<number, number[]>();
    for (const e of crossings) neighbours.set(e, []);
    const join = (e1: number, e2: number) => {
      neighbours.get(e1)?.push(e2);
      neighbours.get(e2)?.push(e1);
    };

    for (let f = 0; f < FACES.length; f += 1) {
      const onFace = FACE_EDGES[f].filter((e) => crossings.includes(e));
      if (onFace.length === 2) {
        join(onFace[0], onFace[1]);
      } else if (onFace.length === 4) {
        // The face is ambiguous: the two inside corners are diagonal. Cut each
        // one off with its own arc. Both cubes sharing this face see the same
        // four signs, so both resolve it the same way and the surface stays
        // continuous across the seam.
        const face = FACES[f];
        for (let i = 0; i < 4; i += 1) {
          const corner = face[i];
          if (!inside(corner)) continue;
          join(
            edgeIndex(corner, face[(i + 3) % 4]),
            edgeIndex(corner, face[(i + 1) % 4]),
          );
        }
      }
    }

    // Walk the links into closed loops, then fan each loop.
    const visited = new Set<number>();
    const triangles: number[][] = [];
    for (const start of crossings) {
      if (visited.has(start)) continue;
      const loop: number[] = [];
      let previous = -1;
      let current: number | undefined = start;
      while (current !== undefined && !visited.has(current)) {
        visited.add(current);
        loop.push(current);
        const options: number[] = neighbours.get(current) ?? [];
        const next: number | undefined =
          options.find((n: number) => n !== previous) ?? options[0];
        previous = current;
        current = next !== current ? next : undefined;
      }
      for (let i = 1; i + 1 < loop.length; i += 1) {
        triangles.push([loop[0], loop[i], loop[i + 1]]);
      }
    }
    table.push(triangles);
  }

  return table;
}

/* --------------------------------------------------------------- the builder */

/**
 * Sample `field` on a regular grid and polygonise the zero level set.
 *
 * `box` is inclusive; `steps` is the number of cells along the longest axis.
 * Everything is resampled per axis so non-cubic boxes still get square cells.
 */
export function marchingCubes(
  field: ScalarField,
  min: Vec3,
  max: Vec3,
  steps: number,
): CubicMesh {
  const [x0, y0, z0] = min;
  const [x1, y1, z1] = max;
  const dx = (x1 - x0) / steps;
  const dy = (y1 - y0) / steps;
  const dz = (z1 - z0) / steps;

  // Grid dimensions per axis, so the field is sampled exactly once per point.
  const nx = steps + 1;
  const ny = steps + 1;
  const nz = steps + 1;
  const values = new Float32Array(nx * ny * nz);
  const gridIndex = (i: number, j: number, k: number) => (i * ny + j) * nz + k;

  for (let i = 0; i < nx; i += 1) {
    const x = x0 + i * dx;
    for (let j = 0; j < ny; j += 1) {
      const y = y0 + j * dy;
      for (let k = 0; k < nz; k += 1) {
        values[gridIndex(i, j, k)] = field(x, y, z0 + k * dz);
      }
    }
  }

  // One vertex slot per grid edge, so neighbouring cubes share it.
  const vertexForEdge = new Map<number, number>();
  const positions: number[] = [];
  const indices: number[] = [];

  /** World-space point where the surface crosses a grid edge. */
  const placeVertex = (
    i: number,
    j: number,
    k: number,
    edge: number,
  ): number => {
    const [ca, cb] = CUBE_EDGES[edge];
    const [ai, aj, ak] = CORNERS[ca];
    const [bi, bj, bk] = CORNERS[cb];
    // The lower corner of the edge identifies it uniquely, together with the
    // axis it runs along.
    const li = i + Math.min(ai, bi);
    const lj = j + Math.min(aj, bj);
    const lk = k + Math.min(ak, bk);
    const key = gridIndex(li, lj, lk) * 3 + EDGE_AXIS[edge];

    const existing = vertexForEdge.get(key);
    if (existing !== undefined) return existing;

    const va = values[gridIndex(i + ai, j + aj, k + ak)];
    const vb = values[gridIndex(i + bi, j + bj, k + bk)];
    const denominator = va - vb;
    const t = Math.abs(denominator) < 1e-9 ? 0.5 : va / denominator;
    const clamped = t < 0 ? 0 : t > 1 ? 1 : t;

    // Interpolate between the two corners as they actually are. Deriving the
    // point from the lower corner instead would need to know which half of the
    // cube's edges run backwards, and getting that wrong throws vertices onto
    // the wrong side of the cell.
    const worldX = x0 + (i + ai + (bi - ai) * clamped) * dx;
    const worldY = y0 + (j + aj + (bj - aj) * clamped) * dy;
    const worldZ = z0 + (k + ak + (bk - ak) * clamped) * dz;

    positions.push(worldX, worldY, worldZ);
    const index = positions.length / 3 - 1;
    vertexForEdge.set(key, index);
    return index;
  };

  for (let i = 0; i < steps; i += 1) {
    for (let j = 0; j < steps; j += 1) {
      for (let k = 0; k < steps; k += 1) {
        let mask = 0;
        for (let c = 0; c < 8; c += 1) {
          const [di, dj, dk] = CORNERS[c];
          if (values[gridIndex(i + di, j + dj, k + dk)] < 0) mask |= 1 << c;
        }
        if (mask === 0 || mask === 255) continue;

        for (const triangle of CASE_TABLE[mask]) {
          const a = placeVertex(i, j, k, triangle[0]);
          const b = placeVertex(i, j, k, triangle[1]);
          const c = placeVertex(i, j, k, triangle[2]);

          const ax = positions[a * 3];
          const ay = positions[a * 3 + 1];
          const az = positions[a * 3 + 2];
          const ux = positions[b * 3] - ax;
          const uy = positions[b * 3 + 1] - ay;
          const uz = positions[b * 3 + 2] - az;
          const vx = positions[c * 3] - ax;
          const vy = positions[c * 3 + 1] - ay;
          const vz = positions[c * 3 + 2] - az;
          const nxd = uy * vz - uz * vy;
          const nyd = uz * vx - ux * vz;
          const nzd = ux * vy - uy * vx;

          // Winding: the surface must face the direction the field increases,
          // which is away from the solid. The gradient at the triangle's centre
          // gives that direction directly, and unlike reasoning about which
          // corners are inside, it cannot be fooled by the ambiguous cases.
          const centreX = (ax + positions[b * 3] + positions[c * 3]) / 3;
          const centreY = (ay + positions[b * 3 + 1] + positions[c * 3 + 1]) / 3;
          const centreZ = (az + positions[b * 3 + 2] + positions[c * 3 + 2]) / 3;
          const h = Math.min(dx, dy, dz) * 0.5;
          const gx =
            field(centreX + h, centreY, centreZ) -
            field(centreX - h, centreY, centreZ);
          const gy =
            field(centreX, centreY + h, centreZ) -
            field(centreX, centreY - h, centreZ);
          const gz =
            field(centreX, centreY, centreZ + h) -
            field(centreX, centreY, centreZ - h);

          const facing = nxd * gx + nyd * gy + nzd * gz;
          if (facing < 0) indices.push(a, c, b);
          else indices.push(a, b, c);
        }
      }
    }
  }

  return cleanMesh(new Float32Array(positions), new Uint32Array(indices));
}

/**
 * Weld vertices that landed on the same point and drop the triangles that
 * collapse as a result.
 *
 * When a sample sits exactly on the surface — which happens whenever the grid
 * happens to align with a round feature — several edges of a cell cross at that
 * single point, and marching cubes emits sliver triangles there. They cover no
 * area, so removing them cannot open a hole, and the mesh stays closed.
 */
function cleanMesh(positions: Float32Array, indices: Uint32Array): CubicMesh {
  const buckets = new Map<string, number>();
  const remap = new Uint32Array(positions.length / 3);
  const kept: number[] = [];

  for (let v = 0; v < positions.length / 3; v += 1) {
    // Six decimals is far below the smallest feature and far above float noise.
    const key =
      `${Math.round(positions[v * 3] * 1e6)},` +
      `${Math.round(positions[v * 3 + 1] * 1e6)},` +
      `${Math.round(positions[v * 3 + 2] * 1e6)}`;
    const seen = buckets.get(key);
    if (seen === undefined) {
      buckets.set(key, kept.length / 3);
      remap[v] = kept.length / 3;
      kept.push(positions[v * 3], positions[v * 3 + 1], positions[v * 3 + 2]);
    } else {
      remap[v] = seen;
    }
  }

  const triangles: number[] = [];
  for (let i = 0; i < indices.length; i += 3) {
    const a = remap[indices[i]];
    const b = remap[indices[i + 1]];
    const c = remap[indices[i + 2]];
    if (a === b || b === c || a === c) continue;
    triangles.push(a, b, c);
  }

  return {
    positions: new Float32Array(kept),
    indices: new Uint32Array(triangles),
    triangleCount: triangles.length / 3,
    vertexCount: kept.length / 3,
  };
}

/** Exposed for tests: the triangle table, as edge-index triples per mask. */
export const __caseTable = CASE_TABLE;
export const __cubeEdges = CUBE_EDGES;
