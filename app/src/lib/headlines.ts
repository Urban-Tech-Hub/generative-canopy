// Headline wording that depends only on numbers, kept apart from the panels so it can be tested.

import { int, inTen, pct0, pct1 } from "./format";
import type { Summary } from "./types";

export interface Words {
  value: string;
  note: string;
}

/** Shares this close to all count as all: 0.9995 rounds to 100.0%. */
const ALL = 0.9995;

/**
 * "Who would plant": the share of new trees on streets and public land, in words. When every new
 * tree is a street tree (only the street-tree switch is on), say so and who plants them.
 */
export function whoWords(publicShare: number, byTier?: Record<string, number>, newTrees?: number): Words {
  if (byTier && newTrees && newTrees > 0 && (byTier.street ?? 0) === newTrees) {
    return { value: "Every new tree", note: "is a street tree, planted by NYC Parks." };
  }
  if (publicShare <= 0) return { value: "No new trees", note: "are on streets or public land. All need private owners." };
  if (publicShare >= ALL) return { value: "All new trees", note: "are on streets and public land." };
  const n = Math.round(publicShare * 10);
  if (n <= 0) return { value: "Almost no new trees", note: "are on streets or public land. Nearly all need private owners." };
  if (n >= 10) return { value: "Nearly all new trees", note: "are on streets and public land. The rest need private owners." };
  return { value: `${inTen(publicShare)} new trees`, note: "are on streets and public land. The rest need private owners." };
}

/** Why a setting adds no trees, said plainly. Null when it adds some. */
export function noTreesNote(s: Pick<Summary, "trees" | "strategies">): string | null {
  if (s.trees.new > 0) return null;
  if (s.strategies.on.length === 0) return "Nothing is switched on, so this is the district today.";
  return "There are no plantable sites of this kind here, so no trees are added.";
}

/** Points of canopy, the way the title card says them: whole points, tenths below one. */
export function points(pts: number): string {
  if (pts < 0.95) return `${Math.max(0.1, pts).toFixed(1)} points`;
  const n = Math.round(pts);
  return `${n} ${n === 1 ? "point" : "points"}`;
}

/**
 * The yardstick in words, for the title card: whether this combination reaches the citywide goal,
 * how far short it is, and whether switching everything on would get there.
 */
export function goalLine(s: Pick<Summary, "goal" | "trees" | "strategies" | "parts">): string {
  const g = s.goal;
  const goal = pct0(g.pct);
  if (g.reached) return s.trees.new === 0 ? `The district already meets the citywide ${goal} goal.` : `Reaches the citywide ${goal} goal.`;
  const short = `${points(g.shortByPts)} short of the citywide goal.`;
  const allOn = s.strategies.on.length === Object.keys(s.parts.switches).length;
  if (allOn) return short;
  const every = allOfThem(Object.keys(s.parts.switches).length);
  return `${short} ${every} together would ${g.allReaches ? "reach it." : "still fall short."}`;
}

/** "All four", for however many switches the config has. */
export function allOfThem(n: number): string {
  return n === 2 ? "Both" : `All ${["zero", "one", "two", "three", "four", "five", "six"][n] ?? n}`;
}

/** How many of the new trees depend on private owners. Null when none do. */
export function privateLine(s: Pick<Summary, "trees" | "whoGroups">): string | null {
  // by who controls the land, not by switch: paved ground can be public or private
  const n = s.whoGroups.groups.reduce((sum, g) => sum + (g.public ? 0 : g.trees), 0);
  if (n <= 0 || n === s.trees.new) return null;
  return `Of these, ${int(n)} ${n === 1 ? "is" : "are"} on private land.`;
}

/** Canopy after planting, rounded to whole percent unless that would show a goal not reached as met. */
export function canopyAfter(s: Pick<Summary, "canopy" | "goal">): string {
  const whole = pct0(s.canopy.afterPct);
  const x = s.canopy.afterPct;
  if (s.goal.reached || Math.round(x) < s.goal.pct) return whole;
  const tenth = Math.round(x * 10) / 10;
  return pct1(tenth >= s.goal.pct ? Math.floor(x * 10) / 10 : tenth);
}
