// Headline wording that depends only on numbers, kept apart from the panels so it can be tested.

import { inTen, pct0 } from "./format";
import type { Summary } from "./types";

export interface Words {
  value: string;
  note: string;
}

/** Shares this close to all count as all: 0.9995 rounds to 100.0%. */
const ALL = 0.9995;

/** "Who would plant": the share of new trees on streets and public land, in words. */
export function whoWords(publicShare: number): Words {
  if (publicShare <= 0) return { value: "No new trees", note: "are on streets or public land. All need private owners." };
  if (publicShare >= ALL) return { value: "All new trees", note: "are on streets and public land." };
  const n = Math.round(publicShare * 10);
  if (n <= 0) return { value: "Almost no new trees", note: "are on streets or public land. Nearly all need private owners." };
  if (n >= 10) return { value: "Nearly all new trees", note: "are on streets and public land. The rest need private owners." };
  return { value: `${inTen(publicShare)} new trees`, note: "are on streets and public land. The rest need private owners." };
}

/** Why a setting adds no trees, said plainly. Null when it adds some. */
export function noTreesNote(s: Pick<Summary, "trees" | "level" | "canopy">): string | null {
  if (s.trees.new > 0) return null;
  if (s.level.goalReached || s.canopy.todayPct >= s.level.goalPct) {
    return `The district already meets the ${pct0(s.level.goalPct)} canopy goal, so this planting level adds no trees.`;
  }
  return "This planting level adds no trees here.";
}

/** Which of the three priority headlines applies. */
export function priorityCase(anyOn: boolean, nearSidewalkM2: number): "none-on" | "none-near" | "near" {
  if (!anyOn) return "none-on";
  return nearSidewalkM2 > 0 ? "near" : "none-near";
}
