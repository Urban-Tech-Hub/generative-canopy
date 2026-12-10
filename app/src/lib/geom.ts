// Decoding district geometry for deck.gl. Files hold integer decimeters east/north of the
// district origin; layers use COORDINATE_SYSTEM.METER_OFFSETS around that origin, so the
// only work is dividing by ten and flattening polygon parts.

import type { GridDef, MultiPolygonDm } from "./types";

/** One polygon part in deck.gl's flat form: XY positions in meters, holes as start offsets. */
export interface FlatPolygon {
  positions: Float32Array;
  holeIndices?: number[];
}

export interface PolyRecord<P = Record<string, unknown>> {
  polygon: FlatPolygon;
  props: P;
}

function partToFlat(rings: number[][]): FlatPolygon {
  const n = rings.reduce((a, r) => a + r.length, 0);
  const positions = new Float32Array(n);
  const holeIndices: number[] = [];
  let o = 0;
  rings.forEach((ring, i) => {
    if (i > 0) holeIndices.push(o);
    for (let k = 0; k < ring.length; k++) positions[o + k] = ring[k] / 10;
    o += ring.length;
  });
  return holeIndices.length ? { positions, holeIndices } : { positions };
}

/** Explode features (each a multipolygon) into one record per part, keeping each feature's props. */
export function polygons<P>(features: MultiPolygonDm[], props: (i: number) => P): PolyRecord<P>[] {
  const out: PolyRecord<P>[] = [];
  features.forEach((mp, i) => {
    const pr = props(i);
    for (const part of mp) if (part.length && part[0].length >= 6) out.push({ polygon: partToFlat(part), props: pr });
  });
  return out;
}

/** Outer rings of a multipolygon as closed paths ([x, y] meters), for outlines. */
export function outlinePaths(mp: MultiPolygonDm): [number, number][][] {
  return mp.map((part) => {
    const r = part[0];
    const path: [number, number][] = [];
    for (let k = 0; k < r.length; k += 2) path.push([r[k] / 10, r[k + 1] / 10]);
    return path;
  });
}

export function linePath(flat: number[]): [number, number][] {
  const path: [number, number][] = [];
  for (let k = 0; k < flat.length; k += 2) path.push([flat[k] / 10, flat[k + 1] / 10]);
  return path;
}

/** Bounding box [minX, minY, maxX, maxY] in meters of a multipolygon. */
export function bbox(mp: MultiPolygonDm): [number, number, number, number] {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const part of mp) {
    const r = part[0];
    for (let k = 0; k < r.length; k += 2) {
      x0 = Math.min(x0, r[k]); x1 = Math.max(x1, r[k]);
      y0 = Math.min(y0, r[k + 1]); y1 = Math.max(y1, r[k + 1]);
    }
  }
  return [x0 / 10, y0 / 10, x1 / 10, y1 / 10];
}

/** Bounds of a grid as BitmapLayer wants them: [left, bottom, right, top] in meters. */
export function gridBounds(g: GridDef): [number, number, number, number] {
  return [g.x0, g.y0, g.x0 + g.nx * g.cell, g.y0 + g.ny * g.cell];
}

/** Longitude/latitude to meter offsets east/north of an origin: the inverse of offsetToLngLat. */
export function lngLatToOffset(origin: { lon: number; lat: number }, lng: number, lat: number): [number, number] {
  const R = 6378137;
  const y = ((lat - origin.lat) * Math.PI) / 180 * R;
  const x = ((lng - origin.lon) * Math.PI) / 180 * R * Math.cos((origin.lat * Math.PI) / 180);
  return [x, y];
}

/** Meter offsets east/north of an origin to longitude/latitude (local tangent plane). */
export function offsetToLngLat(origin: { lon: number; lat: number }, x: number, y: number): [number, number] {
  const R = 6378137;
  const lat = origin.lat + (y / R) * (180 / Math.PI);
  const lon = origin.lon + (x / (R * Math.cos((origin.lat * Math.PI) / 180))) * (180 / Math.PI);
  return [lon, lat];
}
