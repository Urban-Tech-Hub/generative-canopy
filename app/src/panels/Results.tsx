// The results panel (right): what the chosen planting adds, then the four topics. The topics are
// also the map views: choosing one opens it on the map and shows only its own figures, its legend
// and its controls (the hour, for shade). Exact figures are in Detailed outcomes; assumptions and
// sources in About the data.

import { useState, type ReactNode } from "react";
import { C, COOLER_CSS_GRADIENT, HEAT_CSS_GRADIENT } from "../lib/colors";
import { about, coolerPhraseF, coolerShortF, deltaF, dollarRange, int, pct, pct0 } from "../lib/format";
import { canopyAfter, goalLine, listWords, noTreesNote, planterRows, sameAsToday, sharePoints, todaysTreesShade } from "../lib/headlines";
import { isZoomedIn, useInViewFigures, type InViewFigures } from "./InView";
import { formatHour } from "../lib/sun";
import type { AppConfig, Summary } from "../lib/types";
import { useLayersOn, useResultStatus, useStore, useView } from "../state/store";
import type { Mode } from "../state/url";
import { PlaceSymbol } from "./Chrome";
import { HourControl } from "./SunPanel";

/** Each topic and its color: the heading, the rule beside it and the tint behind it. */
const TOPICS: { id: Mode; label: string; accent: string }[] = [
  { id: "canopy", label: "Tree cover", accent: C.canopy },
  { id: "shade", label: "Shade", accent: C.shaded },
  { id: "priorities", label: "Priority places", accent: C.priority },
  { id: "heat", label: "Heat", accent: "#d55e00" },
  { id: "who", label: "Who would plant", accent: "#6b5ba8" },
  { id: "cost", label: "What it would cost", accent: "#8a6d1c" },
];

type YardPart = "today" | "then" | "after" | "goal";

/**
 * The yardstick: tree cover today, what today's trees come to on their own (with the model for
 * them on), what this combination adds, and the citywide goal as a mark on the same scale. Only
 * the setting on screen: never what other switches would add. Each part has its own row in the
 * key under the bar; pointing at a part of the bar (or a row) picks out the two together.
 */
function Yardstick({ s, noTrees }: { s: Summary; noTrees: boolean }) {
  const [hot, setHot] = useState<YardPart | null>(null);
  const top = Math.max(40, Math.ceil((Math.max(s.canopy.afterPct, s.goal.pct) + 2) / 5) * 5);
  const at = (p: number) => `${Math.min(100, (p / top) * 100)}%`;
  const b = s.baseline;
  const showAfter = !noTrees && s.trees.new > 0;
  const added = listWords(s.strategies.labels);
  const words: Record<YardPart, string> = {
    today: `Today: ${pct0(s.canopy.todayPct)}`,
    then: b ? `Today’s trees by ${b.year}: ${pct0(b.pct)}` : "",
    after: `With ${added}: ${canopyAfter(s)}`,
    goal: `Citywide goal: ${pct0(s.goal.pct)} by 2040`,
  };
  const label = b
    ? `Tree cover ${pct0(s.canopy.todayPct)} today; today’s trees ${pct0(b.pct)} by ${b.year}${showAfter ? `, ${canopyAfter(s)} with the new trees` : ""}; the citywide goal is ${pct0(s.goal.pct)}.`
    : `Tree cover ${pct0(s.canopy.todayPct)} today, ${canopyAfter(s)} planted; the citywide goal is ${pct0(s.goal.pct)}.`;
  const part = (k: YardPart) => ({
    title: words[k],
    onMouseEnter: () => setHot(k),
    onMouseLeave: () => setHot(null),
    className: `yard__${k}${hot === k ? " hot" : ""}`,
  });
  const keyRow = (k: YardPart, swatch: ReactNode) => (
    <li key={k} className={hot && hot !== k ? "dim" : hot === k ? "hot" : ""} onMouseEnter={() => setHot(k)} onMouseLeave={() => setHot(null)}>
      {swatch}
      {words[k]}
    </li>
  );
  return (
    <div className={`yard${hot ? " yard--hot" : ""}`}>
      <div className="yard__bar" role="img" aria-label={label}>
        {showAfter && <i {...part("after")} style={{ width: at(s.canopy.afterPct) }} />}
        {b && <i {...part("then")} style={{ width: at(b.pct) }} />}
        <i {...part("today")} style={{ width: at(s.canopy.todayPct) }} />
        <i {...part("goal")} style={{ left: at(s.goal.pct) }} />
      </div>
      <div className="yard__scale" aria-hidden="true">
        <span>0</span>
        <span className="yard__goal-label" style={{ left: at(s.goal.pct) }}>{pct0(s.goal.pct)} goal</span>
      </div>
      <ul className="legend legend--panel yard__key" aria-label="What the bar shows">
        {keyRow("today", <i className="yard__sw yard__sw--today" />)}
        {b && keyRow("then", <i className="yard__sw yard__sw--then" />)}
        {showAfter && keyRow("after", <i className="yard__sw yard__sw--after" />)}
        {keyRow("goal", <i className="yard__sw yard__sw--goal" />)}
      </ul>
    </div>
  );
}

/** What is planted and how many trees. Tree cover has its own topic. */
function Headline({ s }: { s: Summary }) {
  const none = noTreesNote(s);
  if (none) return <p className="lead">{none}</p>;
  const n = s.trees.new;
  return (
    <p className="lead">
      Planting {listWords(s.strategies.labels)} adds about <b>{about(n)}</b> {n === 1 ? "tree" : "trees"}.
    </p>
  );
}

/** Tree cover today and planted, as a short figure for the topic's own heading. */
function canopyShort(s: Summary): string {
  const a = pct0(s.canopy.todayPct);
  const b = canopyAfter(s);
  return sameAsToday(s) || a === b ? b : `${a} → ${b}`;
}

function CanopyBody({ s, planted, inView }: { s: Summary; planted: boolean; inView: boolean }) {
  const noTrees = sameAsToday(s);
  const value = canopyShort(s);
  const line = noTrees
    ? "Share of the district’s land under tree crowns, today."
    : `Share of the district’s land under tree crowns: ${sharePoints(s.canopy.todayPct / 100, s.canopy.afterPct / 100).change}.`;
  return (
    <>
      <Figure value={value} line={line} extra={inView ? DISTRICT_ONLY : goalLine(s)} />
      <Yardstick s={s} noTrees={noTrees} />
      <p className="legend__head">On the map</p>
      <ul className="legend legend--panel legend--under-head">
        <TreeKeys mode="canopy" planted={planted} grown={grownIn(s)} />
      </ul>
    </>
  );
}

/** A big figure with the sentence that says what it is, and an optional quieter line under it. */
function Figure({ value, line, extra }: { value: ReactNode; line: ReactNode; extra?: ReactNode }) {
  return (
    <div className="fig">
      <p className="fig__value">{value}</p>
      <p className="fig__line">{line}</p>
      {extra && <p className="fig__extra">{extra}</p>}
    </div>
  );
}

/**
 * A share today and planted, given the way tree cover is: the two shares as the figure
 * ("33% → 36%") and the change in points in the sentence under it ("Sidewalk in shade, 1 to
 * 5 p.m.: 3 points more than today."). Never a percent increase, which reads like points.
 */
function shareFigure(today: number, after: number, what: string, when: string, noTrees: boolean): { value: ReactNode; line: string } {
  if (noTrees) return { value: pct(today), line: `${what}, ${when}, today.`.replace("..", ".") };
  const p = sharePoints(today, after);
  return { value: p.value, line: `${what}, ${when}: ${p.change}.` };
}

const lowerFirst = (t: string) => t.charAt(0).toLowerCase() + t.slice(1);

function LegendRow({ swatch, children }: { swatch: ReactNode; children: ReactNode }) {
  return (
    <li>
      {swatch}
      {children}
    </li>
  );
}
const box = (c: string) => <i style={{ background: c }} />;
const dot = (c: string) => <i className="dot" style={{ background: c }} />;

/** The year today's trees are drawn at once new trees are on the map, with the model for them on; null with it off. */
const grownIn = (s: Summary): number | null => s.baseline?.year ?? null;

/** Today's canopy and the new trees, in the colors the current view draws them in. */
function TreeKeys({ mode, planted, grown }: { mode: Mode; planted: boolean; grown: number | null }) {
  // gray in every view once new trees are on the map, so the new ones stand out; green otherwise
  const gray = planted || mode === "who";
  return (
    <>
      <LegendRow swatch={dot(gray ? C.todayCanopyKey : C.canopyText)}>
        {planted && grown ? `Today’s trees at a simulated ${grown} size` : "Today’s trees"}
      </LegendRow>
      {planted && mode !== "who" && <LegendRow swatch={dot(C.canopy)}>New trees at their 2040 size</LegendRow>}
    </>
  );
}

/** Said under a figure that is for the whole district while "In view" is chosen. */
const DISTRICT_ONLY = "For the whole district: not worked out for part of it.";

/** Priority places: shade on sidewalk near them, for the whole district (not worked out in view). */
function priorityFig(s: Summary): { value: ReactNode; line: string } {
  const near = s.shade.nearAnyPriority;
  const noTrees = sameAsToday(s);
  return near.sidewalkM2 > 0 && near.today !== null && near.after !== null
    ? shareFigure(near.today, near.after, "Sidewalk in shade near homes, schools and bus stops", s.shade.window, noTrees)
    : { value: "None nearby", line: "No sidewalk in this district is near a priority place." };
}

function PrioritiesBody({ cfg, s, planted, inView }: { cfg: AppConfig; s: Summary; planted: boolean; inView: boolean }) {
  const isPriority = (component: string) => cfg.priorities.some((p) => p.components.includes(component));
  const fig = priorityFig(s);
  return (
    <>
      <Figure value={fig.value} line={fig.line} extra={inView ? DISTRICT_ONLY : undefined} />
      <ul className="legend legend--panel">
        {cfg.placeLayers.filter((l) => l.component && isPriority(l.component)).map((l) => (
          <LegendRow key={l.id} swatch={<PlaceSymbol id={l.id} />}>{l.label}</LegendRow>
        ))}
        <LegendRow swatch={box(C.priority)}>Sidewalk near a priority place</LegendRow>
        <TreeKeys mode="priorities" planted={planted} grown={grownIn(s)} />
      </ul>
    </>
  );
}

/** Shade: the afternoon average, as in Priority places, Heat and Detailed outcomes; in view when chosen. */
function shadeFig(s: Summary, inv: InViewFigures | null): { value: ReactNode; line: string } {
  const noTrees = sameAsToday(s) || (inv !== null && inv.v.trees === 0 && !s.baseline);
  const today = inv ? inv.v.shadeToday : s.shade.windowToday;
  const after = inv ? inv.v.shadeAfter : s.shade.windowAfter;
  return today === null || after === null
    ? { value: "No sidewalk", line: "No sidewalk of the district is in view." }
    : shareFigure(today, after, "Sidewalk in shade", s.shade.window, noTrees);
}

function ShadeBody({ s, hour, planted, inv }: { s: Summary; hour: number; planted: boolean; inv: InViewFigures | null }) {
  const noTrees = sameAsToday(s) || (inv !== null && inv.v.trees === 0 && !s.baseline);
  // The map shows one hour, so that hour's figure sits with the slider that sets it.
  const fig = shadeFig(s, inv);
  const i = Math.max(0, s.shade.hours.indexOf(hour));
  const at = formatHour(s.shade.hours[i]);
  const hToday = inv ? inv.hourToday : s.shade.todayByHour[i];
  const hAfter = inv ? inv.hourAfter : s.shade.afterByHour[i];
  const atHour = hToday === null || hAfter === null ? null : noTrees ? pct(hToday) : sharePoints(hToday, hAfter).value;
  return (
    <>
      <Figure value={fig.value} line={fig.line} extra={inv ? undefined : (todaysTreesShade(s) ?? undefined)} />
      <details className="more-hour">
        <summary>The map shows {at}. Change the hour</summary>
        <HourControl />
        {atHour && (
          <p className="more-hour__fig">
            At {at}: <b>{atHour}</b> of sidewalk in shade{inv ? " in view" : ""}.
          </p>
        )}
      </details>
      <ul className="legend legend--panel">
        <LegendRow swatch={box(C.sun)}>Sidewalk in sun</LegendRow>
        <LegendRow swatch={box(C.shaded)}>Sidewalk in shade</LegendRow>
        {planted && (
          <LegendRow swatch={box(C.newShade)}>{s.baseline ? `Newly shaded by ${s.baseline.year}` : "Newly shaded by the new trees"}</LegendRow>
        )}
        <TreeKeys mode="shade" planted={planted} grown={grownIn(s)} />
      </ul>
    </>
  );
}

function HeatBody({ cfg, s, planted, inv }: { cfg: AppConfig; s: Summary; planted: boolean; inv: InViewFigures | null }) {
  const noTrees = sameAsToday(s);
  // what the cooler map compares today with
  const withWhat = s.baseline ? `in ${s.baseline.year}, with today’s trees grown and the new trees` : "with the new trees";
  const same = cfg.heatDisplay.aboutTheSameC;
  const fig = inv
    ? {
        value: noTrees ? "No change" : coolerPhraseF(inv.v.heatChangeC, same),
        line: "on average over all the ground in view, on a hot July afternoon.",
      }
    : {
        value: noTrees ? "No change" : coolerPhraseF(s.heat.newShadeChangeC, same),
        line: "where new shade falls, on a hot July afternoon.",
        extra: noTrees ? undefined : `District average: ${lowerFirst(coolerShortF(s.heat.meanChangeC, same))}.`,
      };
  return (
    <>
      <Figure value={fig.value} line={fig.line} extra={"extra" in fig ? fig.extra : undefined} />
      {planted ? (
        <>
          <div className="heatscale heatscale--panel heatscale--cooler" aria-label={`How much cooler the street feels ${withWhat}`}>
            <span>Same</span>
            <i aria-hidden="true" style={{ background: COOLER_CSS_GRADIENT }} />
            <span>
              {Math.round(deltaF(cfg.heatDisplay.changeScaleC))} °F cooler <small>(coolest spots)</small>
            </span>
          </div>
          <p className="fig__extra">
            Blue is where the street feels cooler {withWhat}; deeper blue, cooler. The scale is for single spots, so it
            runs well past the averages above. Hold to see today for how hot it feels now.
          </p>
        </>
      ) : (
        <>
          <div className="heatscale heatscale--panel" aria-label="Felt heat today, cooler to hotter">
            <span>Cooler</span>
            <i aria-hidden="true" style={{ background: HEAT_CSS_GRADIENT }} />
            <span>Hotter</span>
          </div>
          <p className="fig__extra">How hot the street feels today, on a hot July afternoon.</p>
        </>
      )}
      <ul className="legend legend--panel">
        <TreeKeys mode="heat" planted={planted} grown={grownIn(s)} />
      </ul>
    </>
  );
}

/** New trees per planter: the district's, or those in view. Names and colors come from the config,
 *  so a renamed group needs no rebuilt results. */
function whoRows(cfg: AppConfig, s: Summary, inv: InViewFigures | null) {
  return planterRows(
    cfg.whoGroups.map((g, i) => ({
      id: g.id,
      label: g.label,
      color: g.color,
      who: g.who,
      trees: inv ? (inv.v.treesByGroup[i] ?? 0) : (s.whoGroups.groups.find((r) => r.id === g.id)?.trees ?? 0),
    })),
  );
}

/**
 * The finding each topic's heading shows while the topic is closed: the same figure the topic
 * opens on, short enough for one line.
 */
function topicPreview(id: Mode, cfg: AppConfig, s: Summary, inv: InViewFigures | null): string {
  const noTrees = sameAsToday(s);
  switch (id) {
    case "canopy":
      return canopyShort(s);
    case "priorities": {
      const v = priorityFig(s).value;
      return typeof v === "string" ? v : "";
    }
    case "shade": {
      const v = shadeFig(s, inv).value;
      return typeof v === "string" ? v : "";
    }
    case "heat":
      return noTrees ? "No change" : coolerShortF(inv ? inv.v.heatChangeC : s.heat.newShadeChangeC, cfg.heatDisplay.aboutTheSameC);
    case "who": {
      const rows = whoRows(cfg, s, inv);
      const total = rows.reduce((n, r) => n + r.trees, 0);
      return total === 0 ? "No new trees" : `${pct(rows[0].trees / total)} ${rows[0].who}`;
    }
    case "cost":
      return s.cost ? dollarRange(s.cost.total.low, s.cost.total.high) : s.trees.new > 0 ? "Not worked out" : "No new trees";
  }
}

/**
 * What it would cost and who would pay: the low-to-high range for the whole district, then the
 * middle figure split by who would pay, in the rows and colors of Who would plant. Only the
 * setting on screen. Not worked out for part of the district.
 */
function CostBody({ cfg, s, inView }: { cfg: AppConfig; s: Summary; inView: boolean }) {
  const c = s.cost;
  if (!c) {
    return s.trees.new > 0 ? (
      <Figure value="Not worked out" line="These results were built without the cost model." />
    ) : (
      <Figure value="No new trees" line="Nothing to plant in this setting, so nothing to pay for." />
    );
  }
  const rows = planterRows(
    cfg.whoGroups.map((g) => ({ id: g.id, label: g.label, color: g.color, who: g.who, trees: c.byGroup.find((r) => r.id === g.id)?.mid ?? 0 })),
  );
  const covers = [
    "plant these trees",
    ...(c.covers.replacing ? ["replace the ones that die"] : []),
    ...(c.covers.care ? ["care for them"] : []),
  ];
  const when = c.covers.replacing || c.covers.care ? `from ${c.fromYear} through ${c.toYear}` : `from ${c.fromYear}`;
  const money = c.ratePerYear > 0 ? `in the dollars of the year spent, with prices rising ${+(c.ratePerYear * 100).toFixed(1)}% a year` : "in today’s dollars";
  const pub = Math.round(c.publicShare * 100);
  return (
    <>
      <Figure
        value={dollarRange(c.total.low, c.total.high)}
        line={`to ${listWords(covers)} ${when}, ${money}.`}
        extra={inView ? DISTRICT_ONLY : undefined}
      />
      <p className="fig__line">
        {pub >= 100
          ? "All of it would fall on public budgets."
          : pub <= 0
            ? "All of it would fall on private owners."
            : `About ${pub}% would fall on public budgets and ${100 - pub}% on private owners.`}{" "}
        No money is committed for it.
      </p>
      <ul className="whobars" aria-label="Cost by who would pay, and on what land">
        {rows.map((r) => (
          <li key={r.who}>
            <i className="whobars__sw" style={{ background: r.parts[0].color }} />
            <span className="whobars__label">
              {r.who}
              <small>{r.parts.map((p, i) => (i === 0 ? p.label : lowerFirst(p.label))).join(", ")}</small>
            </span>
            <span className="whobars__bar" aria-hidden="true">
              {r.parts.map((p) => (
                <b key={p.id} style={{ width: `${Math.max(1, (p.trees / c.total.mid) * 100)}%`, background: p.color }} />
              ))}
            </span>
            <span className="whobars__n">{pct(r.trees / c.total.mid)}</span>
          </li>
        ))}
      </ul>
      <p className="fig__extra">
        Shares are of the middle of the range.
        {c.pavedTrees > 0 && c.pavementPlaceholder
          ? ` ${int(c.pavedTrees)} of these trees stand on paved ground. What it costs to open the pavement is a placeholder (${dollarRange(c.parts.pavement.low, c.parts.pavement.high)} of the total): no New York figure exists yet.`
          : ""}
      </p>
    </>
  );
}

/** Opens Detailed outcomes at the part for this topic. */
function DetailLink({ id }: { id: Mode }) {
  return (
    <button type="button" className="linkish topic__more" onClick={() => useStore.getState().setDetailOpen(true, id)}>
      Detailed outcomes ›
    </button>
  );
}

function WhoBody({ cfg, s, inv }: { cfg: AppConfig; s: Summary; inv: InViewFigures | null }) {
  const rows = whoRows(cfg, s, inv);
  const total = rows.reduce((n, r) => n + r.trees, 0);
  if (total === 0) return <Figure value="No new trees" line={inv ? "None of the new trees is in view." : "Nothing to plant in this setting."} />;
  // one row per planter: streets and parks are both NYC Parks, and count together
  const top = rows[0];
  const all = top.trees === total;
  // a planter with more than one kind of land shows the split, in the colors the map uses
  const swatch = (parts: { color: string }[]) =>
    parts.length === 1
      ? parts[0].color
      : `linear-gradient(90deg, ${parts.map((p, i) => `${p.color} ${(i / parts.length) * 100}% ${((i + 1) / parts.length) * 100}%`).join(", ")})`;
  return (
    <>
      <Figure
        value={top.who}
        line={all ? `would plant every new tree${inv ? " in view" : ""}.` : `would plant the most new trees${inv ? " in view" : ""}: ${pct(top.trees / total)}, about ${about(top.trees)} of ${about(total)}.`}
      />
      <ul className="whobars" aria-label="New trees by who would plant them, and on what land">
        {rows.map((r) => (
          <li key={r.who}>
            <i className="whobars__sw" style={{ background: swatch(r.parts) }} />
            <span className="whobars__label">
              {r.who}
              <small>
                {r.parts.length === 1
                  ? r.parts[0].label
                  : r.parts.map((p, i) => `${i === 0 ? p.label : lowerFirst(p.label)} ${pct(p.trees / total)}`).join(", ")}
              </small>
            </span>
            <span className="whobars__bar" aria-hidden="true">
              {r.parts.map((p) => (
                <b key={p.id} style={{ width: `${Math.max(1, (p.trees / total) * 100)}%`, background: p.color }} />
              ))}
            </span>
            <span className="whobars__n">{pct(r.trees / total)}</span>
          </li>
        ))}
      </ul>
      <p className="fig__extra">On the map, new trees are colored by the kind of land they stand on. {int(total)} in all{inv ? " in view" : ""}.</p>
    </>
  );
}

/** The figures' scope: the whole district, or the part of it on the map. */
function ScopeSwitch({ canView, scope }: { canView: boolean; scope: "district" | "view" }) {
  const setScope = useStore.getState().setScope;
  return (
    <div className="seg seg--scope" role="radiogroup" aria-label="Figures for">
      <button role="radio" aria-checked={scope === "district"} className={scope === "district" ? "on" : ""} onClick={() => setScope("district")}>
        Whole district
      </button>
      <button
        role="radio"
        aria-checked={scope === "view"}
        className={scope === "view" ? "on" : ""}
        disabled={!canView}
        title={canView ? "Figures for the part of the district on the map" : "Zoom in to see figures for part of the district"}
        onClick={() => setScope("view")}
      >
        In view
      </button>
    </div>
  );
}

/** Before anything is chosen: what to do first, with each step ticked once it is done. */
function GetStarted({ cfg, s }: { cfg: AppConfig; s: Summary | null }) {
  const chosen = useStore((st) => st.chosen);
  const id = useStore((st) => st.scenario?.district);
  const switches = useStore((st) => st.scenario?.strategies);
  const district = chosen ? cfg.districts.find((d) => d.id === id) : undefined;
  // the two steps can be done in either order: a switch turned on first carries over to the district
  const on = cfg.strategies.filter((t) => switches?.[t.id] === 1).map((t) => t.label);
  const picked = listWords(on);
  return (
    <div className="start" aria-live="polite">
      <ol className="start__steps">
        <li className={district ? "done" : "now"}>
          <b>Choose a district</b>
          <span>{district ? `${district.name}: ${district.neighborhoods}.` : "In the list of districts, or click one of the three on the map."}</span>
        </li>
        <li className={on.length ? "done" : district ? "now" : ""}>
          <b>Choose where to plant</b>
          <span>
            {on.length
              ? `${picked.charAt(0).toUpperCase() + picked.slice(1)}: chosen. Now choose a district to see what ${on.length === 1 ? "it changes" : "they change"}.`
              : "Switch on one or more kinds of land: street trees, public land, backyards and businesses, paved ground."}
          </span>
        </li>
      </ol>
      {district && s && s.district.id === district.id && (
        <p className="start__today">
          Tree cover today: <b>{pct0(s.canopy.todayPct)}</b>.
          {s.baseline && (
            <>
              {" "}With no new trees, today’s trees come to <b>{pct0(s.baseline.pct)}</b> by {s.baseline.year}.
            </>
          )}
        </p>
      )}
      <p className="start__then">
        The results show here: how many trees, tree cover against the 30% citywide goal, and what changes for priority places,
        shade, heat, who would plant and what it would cost.
      </p>
    </div>
  );
}

export function ResultsPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const mode = useStore((s) => s.mode);
  const hour = useStore((s) => s.hour);
  const view = useView();
  const status = useResultStatus();
  const { setMode, setAboutOpen } = useStore.getState();
  const s = status.kind === "ready" ? status.results.summary : null;
  const planted = view !== "today" && s !== null && (s.trees.new > 0 || !!s.baseline);
  const arrays = status.kind === "ready" ? status.results.arrays : null;
  const scopeAsked = useStore((st) => st.scope);
  const figures = useInViewFigures(s, arrays, hour);
  const canView = isZoomedIn(figures?.v ?? null);
  const inv = scopeAsked === "view" && canView ? figures : null;
  const layersOn = useLayersOn();

  return (
    <section className="panel panel--results" aria-label="What this planting changes">
      <p className="label">What it changes</p>
      {!layersOn && <GetStarted cfg={cfg} s={s} />}
      {layersOn && status.kind === "loading" && (
        <p className="muted" role="status">
          Loading…
        </p>
      )}
      {layersOn && status.kind === "error" && (
        <p className="status status--error" role="alert">
          {status.message}
        </p>
      )}
      {layersOn && s && (
        <>
          <ScopeSwitch canView={canView} scope={inv ? "view" : "district"} />
          {scopeAsked === "view" && !canView && <p className="scope__note">Zoom in to see figures for part of the district.</p>}
          <div aria-live="polite">
            {inv ? (
              <p className="lead">
                In view: about <b>{about(inv.v.trees)}</b> new {inv.v.trees === 1 ? "tree" : "trees"}, on{" "}
                {inv.v.districtShare < 0.01 ? "less than 1%" : pct(inv.v.districtShare)} of the district.
              </p>
            ) : (
              <Headline s={s} />
            )}
          </div>
          <div className="topics" role="tablist" aria-label="Map view">
            {TOPICS.map((t) => {
              const on = mode === t.id;
              return (
                <div key={t.id} className={`topic${on ? " on" : ""}`} style={{ ["--accent" as string]: t.accent }}>
                  <button
                    type="button"
                    role="tab"
                    id={`topic-${t.id}`}
                    aria-selected={on}
                    aria-controls={`topic-${t.id}-body`}
                    className="topic__head"
                    onClick={() => setMode(t.id)}
                  >
                    <span className="topic__label">{t.label}</span>
                    {!on && (() => {
                      const f = topicPreview(t.id, cfg, s, inv);
                      return <em className="topic__fig" title={f}>{f}</em>;
                    })()}
                    <span className="topic__arrow" aria-hidden="true">{on ? "▾" : "▸"}</span>
                  </button>
                  {on && (
                    <div className="topic__body" role="tabpanel" id={`topic-${t.id}-body`} aria-labelledby={`topic-${t.id}`} aria-live="polite">
                      {t.id === "canopy" && <CanopyBody s={s} planted={planted} inView={inv !== null} />}
                      {t.id === "priorities" && <PrioritiesBody cfg={cfg} s={s} planted={planted} inView={inv !== null} />}
                      {t.id === "shade" && <ShadeBody s={s} hour={hour} planted={planted} inv={inv} />}
                      {t.id === "heat" && <HeatBody cfg={cfg} s={s} planted={planted} inv={inv} />}
                      {t.id === "who" && <WhoBody cfg={cfg} s={s} inv={inv} />}
                      {t.id === "cost" && <CostBody cfg={cfg} s={s} inView={inv !== null} />}
                      <DetailLink id={t.id} />
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </>
      )}
      <p className="assume">
        {cfg.assumptions.short}{" "}
        <button className="linkish" onClick={() => setAboutOpen(true)}>
          About the data
        </button>
      </p>
    </section>
  );
}
