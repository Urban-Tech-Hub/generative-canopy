import { describe, expect, it } from "vitest";
import { inAbout } from "./format";
import {
  canopyAfter,
  goalLine,
  growthLine,
  newTreeLines,
  noTreesNote,
  points,
  privateLine,
  sameAsToday,
  todaysTreesLine,
  todaysTreesShade,
  whoWords,
} from "./headlines";
import type { SiteGrowth, Summary } from "./types";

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
  it("says how far short it is, and never what other switches would do", () => {
    expect(goalLine(s(["street", "public"], {}))).toBe("4 points short of the citywide 30% goal.");
    expect(goalLine(s(["street"], { shortByPts: 14.6, allReaches: false }))).toBe("15 points short of the citywide 30% goal.");
    expect(goalLine(s(["street", "public", "private"], { shortByPts: 10.4, allReaches: false }))).toBe("10 points short of the citywide 30% goal.");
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

describe("the growth model in words", () => {
  const settings = {
    model: "growth-2040-v1",
    year: 2040,
    curve: "observed",
    survivalCase: "central",
    planting: { firstYear: 2027, lastYear: 2034 },
    replacement: "next_year" as const,
  };
  const trees = { new: 17120, byTier: {}, bySize: {} };
  const growth = { ...settings, treesPlanted: 17120, expectedAlive: 10825.9, expectedStanding: 16468.6, expectedReplantings: 7311.6, meanCrownDiameterM: 4.1 };

  it("says nothing with the model off or with no trees", () => {
    expect(growthLine({ trees })).toBe("");
    expect(growthLine({ trees: { ...trees, new: 0 }, growth })).toBe("");
    expect(newTreeLines({}, 0)).toBeNull();
  });

  it("says when trees are planted, how many replacements that takes and how many sites hold one", () => {
    expect(growthLine({ trees, growth })).toBe(
      " Planting is spread over 2027 to 2034. A tree that dies is replaced the next year, which takes about 7,312 replacement plantings by 2040. About 16,469 of the sites hold a living tree in 2040.",
    );
    expect(growthLine({ trees, growth: { ...growth, replacement: "none", planting: { firstYear: 2030, lastYear: 2030 } } })).toBe(
      " Every tree is planted in 2030. About 10,826 of the trees are expected to be alive in 2040. A tree that dies is not replaced.",
    );
  });

  it("describes one tree by its planting year, 2040 crown and chance of living", () => {
    const g: SiteGrowth = {
      ...settings,
      classes: ["large_fast", "medium"],
      classLabels: ["Large, fast", "Medium"],
      siteTypes: ["street"],
      cls: [1, 0],
      siteType: [0, 0],
      plantYear: [2031, 2027],
      crownDm: [39, 54],
      heightDm: [61, 67],
      alivePct: [70, 66],
    };
    expect(newTreeLines({ growth: g }, 0)).toBe(
      "New tree, planted 2031\nCrown about 3.9 m across in 2040 (size class: medium)\n70% chance it is alive in 2040. Replaced the next year if it dies.",
    );
    expect(newTreeLines({ growth: { ...g, replacement: "none" } }, 1)).toContain("Not replaced if it dies.");
  });
});

describe("today's trees in the model's year", () => {
  const trees = { new: 0, byTier: {}, bySize: {} };
  const baseline: NonNullable<Summary["baseline"]> = {
    model: "trend-2040-v1",
    year: 2040,
    method: "trend",
    measured: { fromYear: 2017, toYear: 2021 },
    plantedShare: 0.12,
    todayPct: 9.974,
    pct: 13.254,
    changePts: 3.28,
    newTreesKept: 0.964,
    byClass: [],
  };
  const shade = { windowTodaysTrees: 0.391 } as Summary["shade"];

  it("counts a setting with no new trees as today only while today's trees are held", () => {
    expect(sameAsToday({ trees })).toBe(true);
    expect(sameAsToday({ trees, baseline })).toBe(false);
    expect(sameAsToday({ trees: { ...trees, new: 5 } })).toBe(false);
  });

  it("says what today's trees come to and where that comes from", () => {
    expect(todaysTreesLine({})).toBe("");
    expect(todaysTreesLine({ baseline })).toBe(
      " With no new trees, today’s trees grow to 13.3% by 2040: their canopy is carried forward by the gain and loss measured between the 2017 and 2021 lidar flights on each kind of land.",
    );
    const measured = todaysTreesLine({ baseline: { ...baseline, planted: "measured" } });
    expect(measured).toMatch(/on each kind of land, leaving out trees that first appeared between the flights\.$/);
    const published = { trunkCmPerYear: 0.7, cases: [{ deathsPerYear: 0.01, pct: 12.71 }, { deathsPerYear: 0.02, pct: 10.9 }, { deathsPerYear: 0.03, pct: 9.38 }] };
    expect(todaysTreesLine({ baseline: { ...baseline, planted: "measured", published } })).toBe(
      measured +
        " Growth and death rates published for street trees in other cities would put them between 9.4% and 12.7% instead (with 3 trees in 100 dying each year, or 1 in 100). " +
        "The tool goes by the change measured in New York; Methods and assumptions, under About the data, sets out both.",
    );
    expect(todaysTreesLine({ baseline: { ...baseline, published: { ...published, cases: [] } } })).not.toContain("published");
    expect(todaysTreesLine({ baseline: { ...baseline, pct: 9.1, changePts: -0.874 } })).toContain("today’s trees fall to 9.1% by 2040");
    expect(todaysTreesLine({ baseline: { ...baseline, pct: 9.974, changePts: 0 } })).toContain("today’s trees stay at 10.0% by 2040");
  });

  it("gives sidewalk shade with today's trees alone", () => {
    expect(todaysTreesShade({ baseline, shade })).toBe("With today’s trees alone: 39% by 2040.");
    expect(todaysTreesShade({ shade })).toBeNull();
    expect(todaysTreesShade({ baseline, shade: {} as Summary["shade"] })).toBeNull();
  });
});
