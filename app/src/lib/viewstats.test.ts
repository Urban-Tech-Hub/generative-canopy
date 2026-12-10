import { describe, expect, it } from "vitest";
import { buildViewIndex, inQuad, rasterMask, viewStats, type Quad } from "./viewstats";

const g10 = { x0: 0, y0: 0, cell: 10, nx: 4, ny: 4 };
const g2 = { x0: 0, y0: 0, cell: 2, nx: 20, ny: 20 };
// a 30 m square district with its south-west corner at the origin (decimeters)
const square = [[[0, 0, 300, 0, 300, 300, 0, 300]]];

describe("in-view figures", () => {
  it("marks the grid cells whose centers are inside the district, holes left out", () => {
    expect(Array.from(rasterMask(square, g10))).toEqual([1, 1, 1, 0, 1, 1, 1, 0, 1, 1, 1, 0, 0, 0, 0, 0]);
    const withHole = [[[0, 0, 400, 0, 400, 400, 0, 400], [100, 100, 300, 100, 300, 300, 100, 300]]];
    expect(Array.from(rasterMask(withHole, g10))).toEqual([1, 1, 1, 1, 1, 0, 0, 1, 1, 0, 0, 1, 1, 1, 1, 1]);
  });

  it("tests points against a view given in either winding order", () => {
    const ccw: Quad = [[0, 0], [10, 0], [14, 8], [-4, 8]]; // wider at the far edge, like a tilted view
    const cw = [...ccw].reverse() as Quad;
    for (const q of [ccw, cw]) {
      const hit = inQuad(q);
      expect(hit(5, 4)).toBe(true);
      expect(hit(-3, 7.5)).toBe(true);
      expect(hit(-3, 1)).toBe(false);
      expect(hit(5, 9)).toBe(false);
    }
  });

  it("counts only what is both in view and in the district", () => {
    // sidewalk cells on the 2 m grid: (1,1) m and (21,1) m inside the district, (35,1) m outside it
    const sidewalk = new Uint32Array([0, 10, 17]);
    // heat cells on the 10 m grid: 0 and 2 inside, 3 outside
    const heatCells = new Uint32Array([0, 2, 3]);
    const index = buildViewIndex(square, g2, g10, sidewalk, heatCells);
    expect(index.insideCells).toBe(9);
    expect(Array.from(index.swInside)).toEqual([1, 1, 0]);
    expect(Array.from(index.heatInside)).toEqual([1, 1, 0]);

    const inputs = {
      index,
      sites: { x: [50, 250, 250], y: [50, 50, 250] }, // decimeters
      shadeToday: new Uint8Array([0, 255, 255]),
      shadeAfter: new Uint8Array([255, 255, 255]),
      heatToday: new Uint8Array([255, 255, 255]),
      heatAfter: new Uint8Array([0, 255, 0]),
      rangeC: [20, 30] as [number, number],
    };
    // the whole grid in view
    const all = viewStats({ ...inputs, quad: [[-5, -5], [45, -5], [45, 45], [-5, 45]] });
    expect(all.districtShare).toBe(1);
    expect(all.areaM2).toBe(900);
    expect(all.trees).toBe(3);
    expect(all.shadeToday).toBe(0.5);
    expect(all.shadeAfter).toBe(1);
    expect(all.heatChangeC).toBe(-5); // one of two district cells cools by the full 10 degree range

    // the west third only: one tree, the first sidewalk cell, the first heat cell
    const west = viewStats({ ...inputs, quad: [[-5, -5], [10, -5], [10, 45], [-5, 45]] });
    expect(west.districtShare).toBeCloseTo(3 / 9);
    expect(west.trees).toBe(1);
    expect(west.shadeToday).toBe(0);
    expect(west.shadeAfter).toBe(1);
    expect(west.heatChangeC).toBe(-10);

    // looking away from the district
    const away = viewStats({ ...inputs, quad: [[100, 100], [140, 100], [140, 140], [100, 140]] });
    expect(away.districtShare).toBe(0);
    expect(away.shadeToday).toBeNull();
    expect(away.heatChangeC).toBeNull();
  });
});
