// Headline wording that depends only on numbers, kept apart from the panels so it can be tested.

import { int, inTen, pct0, pct1 } from "./format";
import type { Sites, Summary } from "./types";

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

/**
 * Whether the results are simply today's: no new trees, and today's trees held as they are. With
 * the model for today's trees on (summary.baseline) a setting with no new trees still differs
 * from today, so its figures are given as a change like any other.
 */
export function sameAsToday(s: Pick<Summary, "trees" | "baseline">): boolean {
  return s.trees.new <= 0 && !s.baseline;
}

/**
 * With the model for today's trees on: what they come to on their own, and where that comes
 * from, as sentences that follow the tree-cover figures. Empty with the model off.
 */
export function todaysTreesLine(s: Pick<Summary, "baseline">): string {
  const b = s.baseline;
  if (!b) return "";
  const moved = Math.abs(b.changePts) < 0.05 ? "stay at" : b.changePts > 0 ? "grow to" : "fall to";
  return (
    ` With no new trees, today’s trees ${moved} ${pct1(b.pct)} by ${b.year}: their canopy is carried forward by the gain and loss ` +
    `measured between the ${b.measured.fromYear} and ${b.measured.toYear} lidar flights on each kind of land` +
    (b.planted === "measured" ? `, leaving out trees that first appeared between the flights.` : `.`) +
    publishedRange(b)
  );
}

/**
 * The comparison beside the figure for today's trees: what growth and death rates published
 * for city trees would give instead. Empty for results stored before the comparison was.
 */
function publishedRange(b: NonNullable<Summary["baseline"]>): string {
  const cases = b.published?.cases ?? [];
  if (cases.length < 2) return "";
  const most = cases.reduce((a, c) => (c.deathsPerYear > a.deathsPerYear ? c : a));
  const least = cases.reduce((a, c) => (c.deathsPerYear < a.deathsPerYear ? c : a));
  const inHundred = (v: number) => String(Math.round(v * 100));
  return (
    ` Growth and death rates published for street trees in other cities would put them between ${pct1(most.pct)} and ` +
    `${pct1(least.pct)} instead (with ${inHundred(most.deathsPerYear)} trees in 100 dying each year, or ${inHundred(least.deathsPerYear)} in 100). ` +
    `The tool goes by the change measured in New York; Methods and assumptions, under About the data, sets out both.`
  );
}

/** With the model for today's trees on: sidewalk shade with today's trees alone, for the line under the shade figure. Null with it off. */
export function todaysTreesShade(s: Pick<Summary, "baseline" | "shade">): string | null {
  const v = s.shade.windowTodaysTrees;
  if (!s.baseline || v === undefined) return null;
  return `With today’s trees alone: ${pct0(v * 100)} by ${s.baseline.year}.`;
}

/** Points of canopy, the way the title card says them: whole points, tenths below one. */
export function points(pts: number): string {
  if (pts < 0.95) return `${Math.max(0.1, pts).toFixed(1)} points`;
  const n = Math.round(pts);
  return `${n} ${n === 1 ? "point" : "points"}`;
}

/**
 * The yardstick in words: whether this combination reaches the citywide goal, or how far short it
 * is. Only the setting on screen: it never says what other switches would do, which is the
 * reader's choice to try.
 */
export function goalLine(s: Pick<Summary, "goal" | "trees">): string {
  const g = s.goal;
  const goal = pct0(g.pct);
  if (g.reached) return s.trees.new === 0 ? `The district already meets the citywide ${goal} goal.` : `Reaches the citywide ${goal} goal.`;
  return `${points(g.shortByPts)} short of the citywide ${goal} goal.`;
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

/** Below this change (5 points) the words show one figure, so rounding never makes a jump. */
const SHARE_STEP = 0.05;

/**
 * A share before and after, in the "4 in 10" words a board member would say aloud. When both
 * round to the same words, or the change is under 5 points (33% to 36% would otherwise read
 * "3 in 10 → 4 in 10"), the after figure stands alone and `more` says whether it still rose.
 */
export function shareChange(today: number, after: number): { today: string; after: string; same: boolean; more: boolean } {
  const a = inTen(today);
  const b = inTen(after);
  return { today: a, after: b, same: a === b || Math.abs(after - today) < SHARE_STEP, more: after - today >= 0.005 };
}

/** The switches that are on, as words in a sentence: "street-tree sites and public land". */
export function listWords(labels: string[]): string {
  const w = labels.map((l) => l.charAt(0).toLowerCase() + l.slice(1));
  if (w.length <= 1) return w.join("");
  return `${w.slice(0, -1).join(", ")} and ${w[w.length - 1]}`;
}

/**
 * A share before and after, the way tree cover is given: the two shares ("33% → 36%") and the
 * change in points ("3 points more than today"). The points are the difference of the two rounded
 * shares, so they agree with what the reader sees. When both round to the same percent the after
 * share stands alone and the words say whether it still moved.
 */
export function sharePoints(today: number, after: number): { value: string; change: string } {
  const a = Math.round(today * 100);
  const b = Math.round(after * 100);
  const d = after - today;
  if (a === b) {
    const change = Math.abs(d) < 0.0005 ? "no change from today" : `less than 1 point ${d > 0 ? "more" : "less"} than today`;
    return { value: `${b}%`, change };
  }
  const n = Math.abs(b - a);
  return { value: `${a}% → ${b}%`, change: `${n} ${n === 1 ? "point" : "points"} ${b > a ? "more" : "less"} than today` };
}

/**
 * Who would plant, one row per planter: groups that share a planter (streets and parks are both
 * NYC Parks) are added together, largest first. `parts` keeps each group's own count, largest
 * first, for the split shown under the planter's name. Groups with no trees are left out.
 */
export interface PlanterRow {
  who: string;
  trees: number;
  parts: { id: string; label: string; color: string; trees: number }[];
}

export function planterRows(groups: { id: string; label: string; color: string; who: string; trees: number }[]): PlanterRow[] {
  const rows = new Map<string, PlanterRow>();
  for (const g of groups) {
    if (g.trees <= 0) continue;
    const row = rows.get(g.who) ?? { who: g.who, trees: 0, parts: [] };
    row.trees += g.trees;
    row.parts.push({ id: g.id, label: g.label, color: g.color, trees: g.trees });
    rows.set(g.who, row);
  }
  const out = [...rows.values()].sort((x, y) => y.trees - x.trees);
  for (const r of out) r.parts.sort((x, y) => y.trees - x.trees);
  return out;
}

/**
 * With the growth model on: when the trees are planted, how many replacement plantings that takes and
 * how many sites hold a living tree in the model's year, as sentences that follow the tree-cover figures. Empty with the model off or no trees.
 */
export function growthLine(s: Pick<Summary, "trees" | "growth">): string {
  const g = s.growth;
  if (!g || s.trees.new <= 0) return "";
  const { firstYear, lastYear } = g.planting;
  const when = firstYear === lastYear ? `Every tree is planted in ${firstYear}.` : `Planting is spread over ${firstYear} to ${lastYear}.`;
  const then =
    g.replacement === "next_year"
      ? `A tree that dies is replaced the next year, which takes about ${int(g.expectedReplantings)} replacement plantings by ${g.year}. ` +
        `About ${int(g.expectedStanding)} of the sites hold a living tree in ${g.year}.`
      : `About ${int(g.expectedAlive)} of the trees are expected to be alive in ${g.year}. A tree that dies is not replaced.`;
  return ` ${when} ${then}`;
}

/** What the growth model says about one new tree, for the hover text on the map. Null with the model off. */
export function newTreeLines(s: Pick<Sites, "growth">, index: number): string | null {
  const g = s.growth;
  if (!g) return null;
  const crown = (g.crownDm[index] / 10).toFixed(1);
  const kind = g.classLabels[g.cls[index]];
  const fate = g.replacement === "next_year" ? "Replaced the next year if it dies." : "Not replaced if it dies.";
  return (
    `New tree, planted ${g.plantYear[index]}\n` +
    `Crown about ${crown} m across in ${g.year}${kind ? ` (size class: ${kind.toLowerCase()})` : ""}\n` +
    `${g.alivePct[index]}% chance it is alive in ${g.year}. ${fate}`
  );
}
