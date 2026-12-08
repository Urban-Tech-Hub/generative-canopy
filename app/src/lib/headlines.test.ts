import { describe, expect, it } from "vitest";
import { inAbout } from "./format";
import { canopyAfter, goalLine, noTreesNote, priorityCase, whoWords } from "./headlines";
import type { StrategyId, Summary } from "./types";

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
  it("says so plainly", () => {
    expect(noTreesNote({ trees: { new: 0, byTier: {}, bySize: {} } })).toBe("This strategy finds no plantable sites here, so it adds no trees.");
    expect(noTreesNote({ trees: { new: 12, byTier: {}, bySize: {} } })).toBeNull();
  });
});

describe("street trees only", () => {
  it("names the street-tree program when every new tree is on a street", () => {
    expect(whoWords(1, { street: 3910, public: 0, private: 0 }, 3910)).toEqual({ value: "Every new tree", note: "is a street tree, planted by NYC Parks." });
    expect(whoWords(1, { street: 3910, public: 7231, private: 0 }, 11141)).toEqual(whoWords(1));
  });
});

describe("the title card's goal line", () => {
  const goal = (over: Partial<Summary["goal"]> = {}): Summary["goal"] => ({
    pct: 30, reached: true, firstReachedBy: "goal", publicAloneReaches: false, fallsShort: false, privateTreesNeeded: 2882, ...over,
  });
  const trees = { new: 11910, byTier: { street: 8281, public: 747, private: 2882 }, bySize: {} };
  const s = (id: StrategyId, g: Summary["goal"]) => ({ strategy: { id, label: id, prioritiesApply: id === "goal" }, goal: g, trees });

  it("says how many trees need private land", () => {
    expect(goalLine(s("goal", goal()))).toBe("Of these, 2,882 are on private land.");
    expect(goalLine(s("goal", goal({ privateTreesNeeded: 1 })))).toBe("Of these, 1 is on private land.");
  });
  it("says when public land alone reaches the goal, or when even every site falls short", () => {
    expect(goalLine(s("goal", goal({ firstReachedBy: "public", publicAloneReaches: true, privateTreesNeeded: 0 })))).toBe(
      "Streets and public land alone reach the 30% goal.",
    );
    expect(goalLine(s("goal", goal({ reached: false, firstReachedBy: null, fallsShort: true, privateTreesNeeded: null })))).toBe(
      "Short of the 30% goal even with every site planted.",
    );
  });
  it("adds nothing to the other strategies unless they reach the goal", () => {
    expect(goalLine(s("streets", goal({ reached: false })))).toBeNull();
    expect(goalLine(s("public", goal({ reached: false })))).toBeNull();
    expect(goalLine(s("streets", goal({ firstReachedBy: "streets", publicAloneReaches: true })))).toBe("Street trees alone reach the 30% goal.");
    expect(goalLine(s("public", goal({ firstReachedBy: "public", publicAloneReaches: true })))).toBe("This alone reaches the 30% goal.");
  });
});

describe("priorities headline", () => {
  it("tells no slider on apart from nothing near", () => {
    expect(priorityCase(false, 0)).toBe("none-on");
    expect(priorityCase(true, 0)).toBe("none-near");
    expect(priorityCase(true, 120)).toBe("near");
  });
});

describe("About the data text", () => {
  it("drops the pointer to itself", () => {
    expect(inAbout("Buildings as packaged (see About the data).")).toBe("Buildings as packaged.");
    expect(inAbout("No pointer here.")).toBe("No pointer here.");
  });
});

describe("canopy after planting", () => {
  const g = (reached: boolean) => ({ pct: 30, reached, firstReachedBy: "goal" as const, publicAloneReaches: false, fallsShort: false, privateTreesNeeded: 1 });
  const c = (afterPct: number) => ({ todayPct: 19, afterPct, addedM2: 0, fullPct: 36 });
  it("never rounds a district short of the goal up to the goal", () => {
    expect(canopyAfter({ canopy: c(29.83), goal: g(false) })).toBe("29.8%");
    expect(canopyAfter({ canopy: c(29.999), goal: g(false) })).toBe("29.9%");
    expect(canopyAfter({ canopy: c(29.76), goal: g(false) })).toBe("29.8%");
    expect(canopyAfter({ canopy: c(30.0004), goal: g(true) })).toBe("30%");
    expect(canopyAfter({ canopy: c(15.17), goal: g(false) })).toBe("15%");
  });
});
