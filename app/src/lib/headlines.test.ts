import { describe, expect, it } from "vitest";
import { inAbout } from "./format";
import { noTreesNote, priorityCase, whoWords } from "./headlines";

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
  const s = (n: number, goalReached: boolean) => ({
    trees: { new: n, bySize: {} },
    level: { id: "goal", label: "Goal", fullTrees: 100, goalPct: 30, goalReached },
    canopy: { todayPct: goalReached ? 34 : 20, afterPct: goalReached ? 34 : 20, addedM2: 0, fullPct: 40 },
  });
  it("says the district already meets the goal", () => {
    expect(noTreesNote(s(0, true))).toBe("The district already meets the 30% canopy goal, so this planting level adds no trees.");
    expect(noTreesNote(s(0, false))).toBe("This planting level adds no trees here.");
    expect(noTreesNote(s(12, true))).toBeNull();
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
