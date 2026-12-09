import { describe, expect, it } from "vitest";
import { inAbout } from "./format";
import { allOfThem, canopyAfter, goalLine, noTreesNote, points, privateLine, whoWords } from "./headlines";
import type { Summary } from "./types";

describe("who would plant wording", () => {
  it("says none and all plainly", () => {
    expect(whoWords(0)).toEqual({ value: "No new trees", note: "are on streets or public land. All need private owners." });
    expect(whoWords(1)).toEqual({ value: "All new trees", note: "are on streets and public land." });
    expect(whoWords(0.9995)).toEqual(whoWords(1));
  });

  it("says nearly all and almost none when the share rounds to 10 or 0 in 10", () => {
    expect(whoWords(0.97)).toEqual({ value: "Nearly all new trees", note: "are on streets and public land. The rest need private owners." });
    expect(whoWords(0.999).value).toBe("Nearly all new trees");
    expect(whoWords(0.03)).toEqual({ value: "Almost no new trees", note: "are on streets or public land. Nearly all need private owners." });
  });

  it("says n in 10 in between", () => {
    expect(whoWords(0.62)).toEqual({ value: "6 in 10 new trees", note: "are on streets and public land. The rest need private owners." });
    expect(whoWords(0.06).value).toBe("1 in 10 new trees");
  });
});

describe("settings that add no trees", () => {
  const on = (...ids: string[]) => ({ on: ids, labels: ids });
  it("says so plainly", () => {
    const none = { new: 0, byTier: {}, bySize: {} };
    expect(noTreesNote({ trees: none, strategies: on() })).toBe("Nothing is switched on, so this is the district today.");
    expect(noTreesNote({ trees: none, strategies: on("public") })).toBe("There are no plantable sites of this kind here, so no trees are added.");
    expect(noTreesNote({ trees: { new: 12, byTier: {}, bySize: {} }, strategies: on("street") })).toBeNull();
  });
});

describe("street trees only", () => {
  it("names the street-tree program when every new tree is on a street", () => {
    expect(whoWords(1, { street: 3910, public: 0, private: 0 }, 3910)).toEqual({ value: "Every new tree", note: "is a street tree, planted by NYC Parks." });
    expect(whoWords(1, { street: 3910, public: 7231, private: 0 }, 11141)).toEqual(whoWords(1));
  });
});

describe("the yardstick in words", () => {
  const parts = {
    goalPct: 30, todayPct: 15.3,
    switches: { street: { trees: 8294, canopyPts: 10.1 }, public: { trees: 743, canopyPts: 1 }, private: { trees: 3905, canopyPts: 4.6 } },
    all: { trees: 12942, canopyPct: 30.7, reached: true },
  };
  const s = (on: string[], goal: Partial<Summary["goal"]>, newTrees = 9037) => ({
    strategies: { on, labels: on },
    goal: { pct: 30, reached: false, shortByPts: 4.2, allReaches: true, ...goal },
    trees: { new: newTrees, byTier: {}, bySize: {} },
    parts,
  });

  it("says when a combination reaches the goal", () => {
    expect(goalLine(s(["street", "public", "private"], { reached: true, shortByPts: 0 }))).toBe("Reaches the citywide 30% goal.");
    expect(goalLine(s([], { reached: true, shortByPts: 0 }, 0))).toBe("The district already meets the citywide 30% goal.");
  });
  it("says how far short it is, and whether everything together would get there", () => {
    expect(goalLine(s(["street", "public"], {}))).toBe("4 points short of the citywide goal. All three together would reach it.");
    expect(goalLine(s(["street"], { shortByPts: 14.6, allReaches: false }))).toBe(
      "15 points short of the citywide goal. All three together would still fall short.",
    );
  });
  it("does not point at more switches when all three are on", () => {
    expect(goalLine(s(["street", "public", "private"], { shortByPts: 10.4, allReaches: false }))).toBe("10 points short of the citywide goal.");
  });
  it("names all the switches by their number", () => {
    const four = { ...parts, switches: { ...parts.switches, paved: { trees: 10, canopyPts: 0.1 } } };
    expect(goalLine({ ...s(["street"], {}), parts: four })).toBe("4 points short of the citywide goal. All four together would reach it.");
    expect(allOfThem(2)).toBe("Both");
    expect(allOfThem(3)).toBe("All three");
  });
  it("counts points in whole numbers, tenths below one", () => {
    expect(points(4.2)).toBe("4 points");
    expect(points(1.2)).toBe("1 point");
    expect(points(0.96)).toBe("1 point");
    expect(points(0.34)).toBe("0.3 points");
    expect(points(0.01)).toBe("0.1 points");
  });
});

describe("trees that depend on private owners", () => {
  const g = (trees: number, isPublic: boolean) => ({ id: "x", label: "x", color: "#000", public: isPublic, trees, share: 0 });
  const t = (n: number, priv: number) => ({
    trees: { new: n, byTier: {}, bySize: {} },
    whoGroups: { groups: [g(n - priv, true), g(priv, false)], publicShare: (n - priv) / Math.max(n, 1) },
  });
  it("says how many, when it is some but not all, by who controls the land", () => {
    expect(privateLine(t(11910, 2882))).toBe("Of these, 2,882 are on private land.");
    expect(privateLine(t(11910, 1))).toBe("Of these, 1 is on private land.");
    expect(privateLine(t(11910, 0))).toBeNull();
    expect(privateLine(t(2882, 2882))).toBeNull();
  });
});

describe("About the data text", () => {
  it("drops the pointer to itself", () => {
    expect(inAbout("Buildings as packaged (see About the data).")).toBe("Buildings as packaged.");
    expect(inAbout("No pointer here.")).toBe("No pointer here.");
  });
});

describe("canopy after planting", () => {
  const g = (reached: boolean) => ({ pct: 30, reached, shortByPts: reached ? 0 : 0.2, allReaches: true });
  const c = (afterPct: number) => ({ todayPct: 19, afterPct, addedM2: 0, allPct: 36 });
  it("never rounds a district short of the goal up to the goal", () => {
    expect(canopyAfter({ canopy: c(29.83), goal: g(false) })).toBe("29.8%");
    expect(canopyAfter({ canopy: c(29.999), goal: g(false) })).toBe("29.9%");
    expect(canopyAfter({ canopy: c(29.76), goal: g(false) })).toBe("29.8%");
    expect(canopyAfter({ canopy: c(30.0004), goal: g(true) })).toBe("30%");
    expect(canopyAfter({ canopy: c(15.17), goal: g(false) })).toBe("15%");
  });
});
