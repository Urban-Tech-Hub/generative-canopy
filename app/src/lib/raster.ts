// Map textures built in the browser from the compact arrays the pipeline serves.
// The 2 m sidewalk shade and the 10 m heat grid each become one RGBA image per view, drawn
// by a BitmapLayer stretched over the grid's bounds. Grid row 0 is the south edge; image row
// 0 is the top, so rows are flipped once when the pixel offsets are built.

import { C, hex, type Lut } from "./colors";
import type { GridDef } from "./types";

/** RGBA byte offset of each listed grid cell in a north-up image of the grid. */
export function pixelOffsets(cells: Uint32Array, g: GridDef): Uint32Array {
  const out = new Uint32Array(cells.length);
  for (let i = 0; i < cells.length; i++) {
    const c = cells[i];
    const row = Math.floor(c / g.nx);
    const col = c - row * g.nx;
    out[i] = ((g.ny - 1 - row) * g.nx + col) * 4;
  }
  return out;
}

/**
 * The pixels within `steps` cells of a listed cell that are not listed themselves, each paired
 * with the nearest listed pixel: [to, from, to, from, ...] as RGBA byte offsets. Copying color
 * across these pairs (spread) carries each cell's value a little past the cell, so a polygon
 * drawn from the image has a value right up to its edge.
 */
export function fringePairs(offsets: Uint32Array, g: GridDef, steps = 2): Uint32Array {
  const owner = new Int32Array(g.nx * g.ny).fill(-1);
  let frontier: number[] = [];
  for (let i = 0; i < offsets.length; i++) {
    const px = offsets[i] >> 2;
    owner[px] = px;
    frontier.push(px);
  }
  const pairs: number[] = [];
  for (let s = 0; s < steps; s++) {
    const next: number[] = [];
    for (const px of frontier) {
      const row = Math.floor(px / g.nx), col = px - row * g.nx;
      for (let dr = -1; dr <= 1; dr++) {
        const r = row + dr;
        if (r < 0 || r >= g.ny) continue;
        for (let dc = -1; dc <= 1; dc++) {
          const c = col + dc;
          if (c < 0 || c >= g.nx) continue;
          const nb = r * g.nx + c;
          if (owner[nb] !== -1) continue;
          owner[nb] = owner[px];
          pairs.push(nb * 4, owner[px] * 4);
          next.push(nb);
        }
      }
    }
    frontier = next;
  }
  return Uint32Array.from(pairs);
}

/** Copy color across the pairs from fringePairs, after the listed cells have been painted. */
export function spread(rgba: Uint8ClampedArray, pairs: Uint32Array): Uint8ClampedArray {
  for (let k = 0; k < pairs.length; k += 2) {
    const to = pairs[k], from = pairs[k + 1];
    rgba[to] = rgba[from];
    rgba[to + 1] = rgba[from + 1];
    rgba[to + 2] = rgba[from + 2];
    rgba[to + 3] = rgba[from + 3];
  }
  return rgba;
}

export type ShadeHour = number | "window"; // an hour index, or the heat-window average

/**
 * Shade per sidewalk cell (0..255) for one hour or the window average, today or with a
 * scenario's trees. `after` overwrites only the cells the new trees change.
 */
export function sidewalkShade(
  base: Uint8Array,
  nSw: number,
  hours: ShadeHour,
  windowIdx: number[],
  after?: { pos: Uint32Array; values: Uint8Array },
  out = new Uint8Array(nSw),
): Uint8Array {
  const his = hours === "window" ? windowIdx : [hours];
  if (his.length === 1) {
    const hi = his[0];
    out.set(base.subarray(hi * nSw, (hi + 1) * nSw));
    if (after) {
      const np = after.pos.length;
      const row = after.values.subarray(hi * np, (hi + 1) * np);
      for (let k = 0; k < np; k++) out[after.pos[k]] = row[k];
    }
    return out;
  }
  const acc = new Float32Array(nSw);
  for (const hi of his) {
    const b = base.subarray(hi * nSw, (hi + 1) * nSw);
    for (let i = 0; i < nSw; i++) acc[i] += b[i];
    if (after) {
      const np = after.pos.length;
      const row = after.values.subarray(hi * np, (hi + 1) * np);
      for (let k = 0; k < np; k++) {
        const p = after.pos[k];
        acc[p] += row[k] - b[p];
      }
    }
  }
  for (let i = 0; i < nSw; i++) out[i] = Math.round(acc[i] / his.length);
  return out;
}

/** Paint values through a lookup table into an RGBA buffer (other pixels stay as they are). */
export function paint(rgba: Uint8ClampedArray, offsets: Uint32Array, values: Uint8Array, lut: Lut): Uint8ClampedArray {
  for (let i = 0; i < offsets.length; i++) {
    const o = offsets[i];
    const l = values[i] * 4;
    rgba[o] = lut[l];
    rgba[o + 1] = lut[l + 1];
    rgba[o + 2] = lut[l + 2];
    rgba[o + 3] = lut[l + 3];
  }
  return rgba;
}

/** Sidewalks near a priority place in pink, the rest in a quiet gray. */
export function paintPriority(rgba: Uint8ClampedArray, offsets: Uint32Array, near: Uint8Array, mask: number): Uint8ClampedArray {
  const on = hex(C.priority);
  const off = hex(C.sidewalk);
  for (let i = 0; i < offsets.length; i++) {
    const c = near[i] & mask ? on : off;
    rgba.set(c, offsets[i]);
  }
  return rgba;
}

/** The change view for shade: sidewalk that gains shade at this hour in blue, the rest in gray. */
export function paintGain(
  rgba: Uint8ClampedArray,
  offsets: Uint32Array,
  today: Uint8Array,
  planted: Uint8Array,
  minGain = 64, // a quarter of a cell newly shaded
): Uint8ClampedArray {
  const on = hex(C.gain);
  const off = hex(C.sidewalk);
  for (let i = 0; i < offsets.length; i++) rgba.set(planted[i] - today[i] >= minGain ? on : off, offsets[i]);
  return rgba;
}

/**
 * The Shade view: sidewalk in sun and shade with the new trees (on the sun-to-shade scale), and
 * the sidewalk they newly shade at this hour in its own color, so the change reads against the
 * whole layer rather than on an empty map.
 */
export function paintShadeWithGain(
  rgba: Uint8ClampedArray,
  offsets: Uint32Array,
  today: Uint8Array,
  planted: Uint8Array,
  lut: Lut,
  minGain = 64, // a quarter of a cell newly shaded
): Uint8ClampedArray {
  paint(rgba, offsets, planted, lut);
  const on = hex(C.newShade);
  for (let i = 0; i < offsets.length; i++) if (planted[i] - today[i] >= minGain) rgba.set(on, offsets[i]);
  return rgba;
}

/**
 * How much cooler each heat cell gets, 0..255 over `fullScale` byte units. 0 (drawn as no change)
 * where it is not cooler, or cooler by less than `minCooler` byte units.
 */
export function coolerValues(
  today: Uint8Array,
  planted: Uint8Array,
  fullScale: number,
  minCooler = 0,
  out = new Uint8Array(today.length),
): Uint8Array {
  for (let i = 0; i < today.length; i++) {
    const d = today[i] - planted[i];
    out[i] = d <= 0 || d < minCooler ? 0 : Math.max(1, Math.min(255, Math.round((d / fullScale) * 255)));
  }
  return out;
}
