// Figures for the part of the district that is on screen, worked out in the browser from the same
// arrays the map draws: new tree sites, afternoon sidewalk shade and felt heat. The whole-district
// column next to them comes from the stored summary, the figures of record.
//
// Everything here is pure (no map, no DOM) so it can be tested.

import type { GridDef, MultiPolygonDm } from "./types";

/** The four corners of the map view on the ground, in meters from the district origin, in order. */
export type Quad = [number, number][];

/**
 * 1 for each grid cell whose center is inside the multipolygon (even-odd, so holes are out).
 * Rings are flat [x0, y0, x1, y1, ...] in decimeters; row 0 of the grid is the south edge.
 */
export function rasterMask(mp: MultiPolygonDm, g: GridDef): Uint8Array {
  const out = new Uint8Array(g.nx * g.ny);
  const xs: number[] = [];
  for (let row = 0; row < g.ny; row++) {
    const y = g.y0 + (row + 0.5) * g.cell;
    xs.length = 0;
    for (const part of mp) {
      for (const ring of part) {
        const n = ring.length / 2;
        for (let i = 0, j = n - 1; i < n; j = i++) {
          const yi = ring[2 * i + 1] / 10, yj = ring[2 * j + 1] / 10;
          if (yi > y === yj > y) continue;
          const xi = ring[2 * i] / 10, xj = ring[2 * j] / 10;
          xs.push(xi + ((y - yi) / (yj - yi)) * (xj - xi));
        }
      }
    }
    xs.sort((a, b) => a - b);
    for (let k = 0; k + 1 < xs.length; k += 2) {
      // cells whose center x lies in [xs[k], xs[k + 1])
      const c0 = Math.max(0, Math.ceil((xs[k] - g.x0) / g.cell - 0.5));
      const c1 = Math.min(g.nx - 1, Math.ceil((xs[k + 1] - g.x0) / g.cell - 0.5) - 1);
      for (let c = c0; c <= c1; c++) out[row * g.nx + c] = 1;
    }
  }
  return out;
}

/** A point-in-view test for a convex quad given in either winding order. */
export function inQuad(q: Quad): (x: number, y: number) => boolean {
  // edge i from P0 to P1: s * ((x1 - x0) * (y - y0) - (y1 - y0) * (x - x0)) >= 0 on the inside,
  // stored as a * x + b * y + c; s is +1 for a counter-clockwise quad and -1 for a clockwise one
  const e = new Float64Array(12);
  let area = 0;
  for (let i = 0; i < 4; i++) {
    const [x0, y0] = q[i], [x1, y1] = q[(i + 1) % 4];
    area += x0 * y1 - x1 * y0;
  }
  const s = area >= 0 ? 1 : -1;
  for (let i = 0; i < 4; i++) {
    const [x0, y0] = q[i], [x1, y1] = q[(i + 1) % 4];
    e[3 * i] = -s * (y1 - y0);
    e[3 * i + 1] = s * (x1 - x0);
    e[3 * i + 2] = s * ((y1 - y0) * x0 - (x1 - x0) * y0);
  }
  return (x, y) =>
    e[0] * x + e[1] * y + e[2] >= 0 &&
    e[3] * x + e[4] * y + e[5] >= 0 &&
    e[6] * x + e[7] * y + e[8] >= 0 &&
    e[9] * x + e[10] * y + e[11] >= 0;
}

/** Per-district lookups, built once: where each listed cell is and whether it is in the district. */
export interface ViewIndex {
  grid10: GridDef;
  inside10: Uint8Array; // the district on the 10 m grid
  insideCells: number;
  swX: Float32Array;
  swY: Float32Array;
  swInside: Uint8Array;
  heatX: Float32Array;
  heatY: Float32Array;
  heatInside: Uint8Array;
}

function cellCenters(cells: Uint32Array, g: GridDef): [Float32Array, Float32Array] {
  const x = new Float32Array(cells.length), y = new Float32Array(cells.length);
  for (let i = 0; i < cells.length; i++) {
    const row = Math.floor(cells[i] / g.nx);
    x[i] = g.x0 + (cells[i] - row * g.nx + 0.5) * g.cell;
    y[i] = g.y0 + (row + 0.5) * g.cell;
  }
  return [x, y];
}

export function buildViewIndex(
  boundary: MultiPolygonDm,
  grid2: GridDef,
  grid10: GridDef,
  sidewalk: Uint32Array,
  heatCells: Uint32Array,
): ViewIndex {
  const inside10 = rasterMask(boundary, grid10);
  let insideCells = 0;
  for (let i = 0; i < inside10.length; i++) insideCells += inside10[i];
  const at = (x: number, y: number) => {
    const c = Math.floor((x - grid10.x0) / grid10.cell), r = Math.floor((y - grid10.y0) / grid10.cell);
    return c >= 0 && r >= 0 && c < grid10.nx && r < grid10.ny ? inside10[r * grid10.nx + c] : 0;
  };
  const [swX, swY] = cellCenters(sidewalk, grid2);
  const swInside = new Uint8Array(sidewalk.length);
  for (let i = 0; i < sidewalk.length; i++) swInside[i] = at(swX[i], swY[i]);
  const [heatX, heatY] = cellCenters(heatCells, grid10);
  const heatInside = new Uint8Array(heatCells.length);
  for (let i = 0; i < heatCells.length; i++) heatInside[i] = inside10[heatCells[i]] ?? 0;
  return { grid10, inside10, insideCells, swX, swY, swInside, heatX, heatY, heatInside };
}

export interface ViewInputs {
  index: ViewIndex;
  quad: Quad;
  /** New tree sites, decimeters from the district origin. */
  sites: { x: number[]; y: number[] };
  /** Optional: each site's who-would-plant group (index, -1 for none) and how many groups. */
  siteGroup?: ArrayLike<number>;
  groups?: number;
  /** Afternoon-window shade per sidewalk cell, 0..255, today and with the new trees. */
  shadeToday: Uint8Array;
  shadeAfter: Uint8Array;
  /** Felt heat per heat cell, 0..255 over `rangeC`, today and with the new trees. */
  heatToday: Uint8Array;
  heatAfter: Uint8Array;
  rangeC: [number, number];
}

export interface ViewStats {
  /** Share of the district's land that is in view, 0..1. */
  districtShare: number;
  areaM2: number;
  trees: number;
  /** New trees in view per who-would-plant group, when siteGroup was given. */
  treesByGroup: number[];
  /** Share of sidewalk in shade, 0..1, or null when no sidewalk is in view. */
  shadeToday: number | null;
  shadeAfter: number | null;
  /** Mean change in felt heat over all ground in view, in degrees (negative is cooler), or null. */
  heatChangeC: number | null;
}

export function viewStats(v: ViewInputs): ViewStats {
  const { index: ix, quad } = v;
  const hit = inQuad(quad);
  const g = ix.grid10;

  // district land in view: 10 m cells inside the district, within the view's bounding box
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of quad) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x);
    y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  const c0 = Math.max(0, Math.floor((x0 - g.x0) / g.cell)), c1 = Math.min(g.nx - 1, Math.floor((x1 - g.x0) / g.cell));
  const r0 = Math.max(0, Math.floor((y0 - g.y0) / g.cell)), r1 = Math.min(g.ny - 1, Math.floor((y1 - g.y0) / g.cell));
  let cells = 0;
  for (let r = r0; r <= r1; r++) {
    const y = g.y0 + (r + 0.5) * g.cell;
    for (let c = c0; c <= c1; c++) {
      if (ix.inside10[r * g.nx + c] && hit(g.x0 + (c + 0.5) * g.cell, y)) cells++;
    }
  }

  let trees = 0;
  const treesByGroup = new Array<number>(v.groups ?? 0).fill(0);
  for (let i = 0; i < v.sites.x.length; i++) {
    if (!hit(v.sites.x[i] / 10, v.sites.y[i] / 10)) continue;
    trees++;
    const gi = v.siteGroup?.[i] ?? -1;
    if (gi >= 0 && gi < treesByGroup.length) treesByGroup[gi]++;
  }

  let sw = 0, today = 0, after = 0;
  for (let i = 0; i < ix.swX.length; i++) {
    if (!ix.swInside[i] || !hit(ix.swX[i], ix.swY[i])) continue;
    sw++;
    today += v.shadeToday[i];
    after += v.shadeAfter[i];
  }

  let hc = 0, dHeat = 0;
  for (let i = 0; i < ix.heatX.length; i++) {
    if (!ix.heatInside[i] || !hit(ix.heatX[i], ix.heatY[i])) continue;
    hc++;
    dHeat += v.heatAfter[i] - v.heatToday[i];
  }

  return {
    districtShare: ix.insideCells > 0 ? cells / ix.insideCells : 0,
    areaM2: cells * g.cell * g.cell,
    trees,
    treesByGroup,
    shadeToday: sw > 0 ? today / sw / 255 : null,
    shadeAfter: sw > 0 ? after / sw / 255 : null,
    heatChangeC: hc > 0 ? (dHeat / hc / 255) * (v.rangeC[1] - v.rangeC[0]) : null,
  };
}
