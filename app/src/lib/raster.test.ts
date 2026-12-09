import { describe, expect, it } from "vitest";
import { SHADE_LUT } from "./colors";
import { coolerValues, fringePairs, paint, paintGain, pixelOffsets, sidewalkShade, spread } from "./raster";

describe("raster textures", () => {
  it("flips grid rows (row 0 = south) into image rows (row 0 = top)", () => {
    const g = { x0: 0, y0: 0, cell: 2, nx: 3, ny: 2 };
    // cell 0 is the south-west corner: bottom-left pixel of the image
    expect(Array.from(pixelOffsets(new Uint32Array([0, 5]), g))).toEqual([(1 * 3 + 0) * 4, (0 * 3 + 2) * 4]);
  });

  it("overwrites only the cells the new trees change", () => {
    const nSw = 4;
    const base = new Uint8Array([10, 20, 30, 40, /* hour 1 */ 50, 60, 70, 80]);
    const after = { pos: new Uint32Array([1, 3]), values: new Uint8Array([200, 210, /* hour 1 */ 220, 230]) };
    expect(Array.from(sidewalkShade(base, nSw, 0, [0, 1]))).toEqual([10, 20, 30, 40]);
    expect(Array.from(sidewalkShade(base, nSw, 1, [0, 1], after))).toEqual([50, 220, 70, 230]);
    // window average of hours 0 and 1, with the new trees
    expect(Array.from(sidewalkShade(base, nSw, "window", [0, 1], after))).toEqual([30, 210, 50, 220]);
  });

  it("carries a cell's color to the empty pixels around it, nearest cell first", () => {
    const g = { x0: 0, y0: 0, cell: 2, nx: 5, ny: 1 };
    // one row of five pixels, values in the first and the last
    const offsets = new Uint32Array([0, 16]);
    const pairs = fringePairs(offsets, g, 2);
    // pixel 1 from 0, pixel 3 from 4, then pixel 2 from whichever reached it first; none twice
    expect(pairs.length).toBe(6);
    const rgba = new Uint8ClampedArray(20);
    rgba.set([10, 0, 0, 255], 0);
    rgba.set([90, 0, 0, 255], 16);
    spread(rgba, pairs);
    expect([rgba[4], rgba[12]]).toEqual([10, 90]);
    expect([10, 90]).toContain(rgba[8]);
    expect(Array.from(fringePairs(offsets, g, 1)).filter((_, k) => k % 2 === 0)).toEqual([4, 12]);
  });

  it("paints through the lookup table", () => {
    const rgba = new Uint8ClampedArray(8);
    paint(rgba, new Uint32Array([4]), new Uint8Array([255]), SHADE_LUT);
    expect(Array.from(rgba.slice(4))).toEqual([0, 114, 178, 255]); // full shade is the landing page's blue
    expect(Array.from(rgba.slice(0, 4))).toEqual([0, 0, 0, 0]);
  });

  it("marks sidewalk that gains shade, and scales how much cooler a cell gets", () => {
    const rgba = new Uint8ClampedArray(8);
    paintGain(rgba, new Uint32Array([0, 4]), new Uint8Array([10, 10]), new Uint8Array([200, 40]));
    expect(Array.from(rgba.slice(0, 4))).toEqual([0, 114, 178, 255]); // newly shaded
    expect(rgba[4]).not.toBe(0); // the rest is drawn too, in gray
    expect(Array.from(rgba.slice(4, 7))).not.toEqual([0, 114, 178]);
    // 70 byte units is the full scale: 35 cooler is half way, warmer or equal is zero
    expect(Array.from(coolerValues(new Uint8Array([100, 100, 100, 200]), new Uint8Array([65, 100, 120, 100]), 70))).toEqual([128, 0, 0, 255]);
  });

  it("leaves changes smaller than the about-the-same threshold out of the cooler map", () => {
    // threshold 6 byte units: 5 cooler is no change, 6 is drawn (at least 1)
    expect(Array.from(coolerValues(new Uint8Array([100, 100, 100]), new Uint8Array([95, 94, 30]), 70, 6))).toEqual([0, 22, 255]);
  });
});
