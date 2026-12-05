import { describe, expect, it } from "vitest";
import { SHADE_LUT } from "./colors";
import { paint, pixelOffsets, sidewalkShade } from "./raster";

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

  it("paints through the lookup table", () => {
    const rgba = new Uint8ClampedArray(8);
    paint(rgba, new Uint32Array([4]), new Uint8Array([255]), SHADE_LUT);
    expect(Array.from(rgba.slice(4))).toEqual([0, 114, 178, 255]); // full shade is the landing page's blue
    expect(Array.from(rgba.slice(0, 4))).toEqual([0, 0, 0, 0]);
  });
});
