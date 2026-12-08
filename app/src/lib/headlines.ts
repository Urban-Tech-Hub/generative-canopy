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
 * tree is a street tree (the "Street trees" strategy), say so and who plants them.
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
export function noTreesNote(s: Pick<Summary, "trees">): string | null {
  if (s.trees.new > 0) return null;
  return "This strategy finds no plantable sites here, so it adds no trees.";
}

/**
 * At most one extra line for the title card, from the summary's goal figures. "To the 30% goal":
 * how many of the new trees are on private land, or that public land alone reaches the goal, or
 * that the district falls short even with every site planted. The other two strategies: nothing,
 * unless they already reach the goal.
 */
export function goalLine(s: Pick<Summary, "strategy" | "goal" | "trees">): string | null {
  const g = s.goal;
  const goal = pct0(g.pct);
  if (s.strategy.id === "goal") {
    if (g.fallsShort) return `Short of the ${goal} goal even with every site planted.`;
    if (g.firstReachedBy === "today") return `The district already meets the ${goal} goal.`;
    if (g.publicAloneReaches) return `Streets and public land alone reach the ${goal} goal.`;
    const n = g.privateTreesNeeded ?? s.trees.byTier.private ?? 0;
    if (n <= 0) return null;
    return `Of these, ${int(n)} ${n === 1 ? "is" : "are"} on private land.`;
  }
  if (!g.reached) return null;
  if (g.firstReachedBy === "today") return `The district already meets the ${goal} goal.`;
  return s.strategy.id === "streets" ? `Street trees alone reach the ${goal} goal.` : `This alone reaches the ${goal} goal.`;
}

/** Which of the three priority headlines applies. */
export function priorityCase(anyOn: boolean, nearSidewalkM2: number): "none-on" | "none-near" | "near" {
  if (!anyOn) return "none-on";
  return nearSidewalkM2 > 0 ? "near" : "none-near";
}

/** Canopy after planting, rounded to whole percent unless that would show a goal not reached as met. */
export function canopyAfter(s: Pick<Summary, "canopy" | "goal">): string {
  const whole = pct0(s.canopy.afterPct);
  const x = s.canopy.afterPct;
  if (s.goal.reached || Math.round(x) < s.goal.pct) return whole;
  const tenth = Math.round(x * 10) / 10;
  return pct1(tenth >= s.goal.pct ? Math.floor(x * 10) / 10 : tenth);
}
