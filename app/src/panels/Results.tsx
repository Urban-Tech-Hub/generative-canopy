// The results panel (right): what the chosen planting adds, then the four topics. The topics are
// also the map views: choosing one opens it on the map and shows only its own figures, its legend
// and its controls (the hour, for shade). Exact figures are in Detailed outcomes; assumptions and
// sources in About the data.

import type { ReactNode } from "react";
import { C, COOLER_CSS_GRADIENT, HEAT_CSS_GRADIENT } from "../lib/colors";
import { about, coolerPhraseF, deltaF, int, pct, pct0 } from "../lib/format";
import { allOfThem, canopyAfter, listWords, noTreesNote, shareRise } from "../lib/headlines";
import { isZoomedIn, useInViewFigures, type InViewFigures } from "./InView";
import { formatHour } from "../lib/sun";
import type { AppConfig, Summary } from "../lib/types";
import { useLayersOn, useResultStatus, useStore, useView } from "../state/store";
import type { Mode } from "../state/url";
import { PlaceSymbol } from "./Chrome";
import { HourControl } from "./SunPanel";

const TOPICS: { id: Mode; label: string; accent: string }[] = [
  { id: "priorities", label: "Priority places", accent: C.priority },
  { id: "shade", label: "Shade", accent: C.shaded },
  { id: "heat", label: "Heat", accent: "#d55e00" },
  { id: "who", label: "Who would plant", accent: C.canopyText },
];

/**
 * The yardstick: tree cover today, what this combination adds, how far every switch together
 * would go, and the citywide goal as a mark on the same scale.
 */
function Yardstick({ s }: { s: Summary }) {
  const top = Math.max(40, Math.ceil((Math.max(s.canopy.allPct, s.goal.pct) + 2) / 5) * 5);
  const at = (p: number) => `${Math.min(100, (p / top) * 100)}%`;
  const label = `Tree cover ${pct0(s.canopy.todayPct)} today, ${canopyAfter(s)} planted, ${pct0(s.canopy.allPct)} with ${allOfThem(Object.keys(s.parts.switches).length).toLowerCase()}; the citywide goal is ${pct0(s.goal.pct)}.`;
  return (
    <div className="yard" role="img" aria-label={label}>
      <div className="yard__bar">
        <i className="yard__all" style={{ width: at(s.canopy.allPct) }} />
        <i className="yard__after" style={{ width: at(s.canopy.afterPct) }} />
        <i className="yard__today" style={{ width: at(s.canopy.todayPct) }} />
        <i className="yard__goal" style={{ left: at(s.goal.pct) }} />
      </div>
      <div className="yard__scale" aria-hidden="true">
        <span>0</span>
        <span className="yard__goal-label" style={{ left: at(s.goal.pct) }}>{pct0(s.goal.pct)} citywide goal</span>
      </div>
    </div>
  );
}

/** Two sentences: what is planted and how many trees, then tree cover before and after. */
function Headline({ s }: { s: Summary }) {
  const none = noTreesNote(s);
  if (none) {
    return (
      <p className="lead">
        {none} Tree cover is <b>{pct0(s.canopy.todayPct)}</b>.
      </p>
    );
  }
  const n = s.trees.new;
  return (
    <p className="lead">
      Planting {listWords(s.strategies.labels)} adds about <b>{about(n)}</b> {n === 1 ? "tree" : "trees"}. Tree cover goes
      from {pct0(s.canopy.todayPct)} to <b className="canopy">{canopyAfter(s)}</b>.
    </p>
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
 * A rise in a share as a percent increase, "+9%", with the sentence that says of what and the two
 * shares: "more shade on sidewalks than today, 1 to 5 p.m. (33% → 36%)".
 */
function riseFigure(today: number, after: number, what: string, when: string, noTrees: boolean): { value: ReactNode; line: string } {
  if (noTrees) return { value: pct(today), line: `${what}, ${when}, today.`.replace("..", ".") };
  const r = shareRise(today, after);
  const lead = r.relative === null ? `${what} compared with today` : r.relative === 0 ? `${what}` : `more ${what} than today`;
  return { value: r.words, line: `${lead}, ${when} (${pct(today)} → ${pct(after)}).` };
}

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

/** Today's canopy and the new trees, in the colors the current view draws them in. */
function TreeKeys({ mode, planted }: { mode: Mode; planted: boolean }) {
  const highlight = planted && (mode === "shade" || mode === "heat");
  return (
    <>
      <LegendRow swatch={dot(highlight || mode === "who" ? C.todayCanopyGhost : C.canopyText)}>Today’s trees</LegendRow>
      {planted && mode !== "who" && <LegendRow swatch={dot(C.canopy)}>New trees at mature size</LegendRow>}
    </>
  );
}

/** Said under a figure that is for the whole district while "In view" is chosen. */
const DISTRICT_ONLY = "For the whole district: not worked out for part of it.";

function PrioritiesBody({ cfg, s, planted, inView }: { cfg: AppConfig; s: Summary; planted: boolean; inView: boolean }) {
  const near = s.shade.nearAnyPriority;
  const noTrees = noTreesNote(s) !== null;
  const isPriority = (component: string) => cfg.priorities.some((p) => p.components.includes(component));
  const fig =
    near.sidewalkM2 > 0 && near.today !== null && near.after !== null
      ? riseFigure(near.today, near.after, "shade on sidewalks near homes, schools and bus stops", s.shade.window, noTrees)
      : { value: "None nearby", line: "No sidewalk in this district is near a priority place." };
  return (
    <>
      <Figure value={fig.value} line={fig.line} extra={inView ? DISTRICT_ONLY : undefined} />
      <ul className="legend legend--panel">
        {cfg.placeLayers.filter((l) => l.component && isPriority(l.component)).map((l) => (
          <LegendRow key={l.id} swatch={<PlaceSymbol id={l.id} />}>{l.label}</LegendRow>
        ))}
        <LegendRow swatch={box(C.priority)}>Sidewalk near a priority place</LegendRow>
        <TreeKeys mode="priorities" planted={planted} />
      </ul>
    </>
  );
}

function ShadeBody({ s, hour, planted, inv }: { s: Summary; hour: number; planted: boolean; inv: InViewFigures | null }) {
  const noTrees = noTreesNote(s) !== null;
  const i = Math.max(0, s.shade.hours.indexOf(hour));
  const at = `at ${formatHour(s.shade.hours[i])}`;
  const today = inv ? inv.hourToday : s.shade.todayByHour[i];
  const after = inv ? inv.hourAfter : s.shade.afterByHour[i];
  const fig =
    today === null || after === null
      ? { value: "No sidewalk", line: "No sidewalk of the district is in view." }
      : riseFigure(today, after, "sidewalk in shade", at, noTrees || (inv !== null && inv.v.trees === 0));
  return (
    <>
      <Figure value={fig.value} line={fig.line} />
      <details className="more-hour">
        <summary>Change the hour</summary>
        <HourControl />
      </details>
      <ul className="legend legend--panel">
        <LegendRow swatch={box(C.sun)}>Sidewalk in sun</LegendRow>
        <LegendRow swatch={box(C.shaded)}>Sidewalk in shade</LegendRow>
        {planted && <LegendRow swatch={box(C.newShade)}>Newly shaded by the new trees</LegendRow>}
        <TreeKeys mode="shade" planted={planted} />
      </ul>
    </>
  );
}

function HeatBody({ cfg, s, planted, inv }: { cfg: AppConfig; s: Summary; planted: boolean; inv: InViewFigures | null }) {
  const noTrees = noTreesNote(s) !== null;
  const same = cfg.heatDisplay.aboutTheSameC;
  const fig = inv
    ? {
        value: inv.v.heatChangeC === null || noTrees ? "No change" : coolerPhraseF(inv.v.heatChangeC, same),
        line: "on average over all the ground in view, on a hot July afternoon.",
      }
    : {
        value: noTrees ? "No change" : coolerPhraseF(s.heat.newShadeChangeC, same),
        line: "where new shade falls, on a hot July afternoon.",
        extra: noTrees ? undefined : `District average: ${coolerPhraseF(s.heat.meanChangeC, same).toLowerCase()}.`,
      };
  return (
    <>
      <Figure value={fig.value} line={fig.line} extra={"extra" in fig ? fig.extra : undefined} />
      {planted ? (
        <>
          <div className="heatscale heatscale--panel heatscale--cooler" aria-label="How much cooler the street feels with the new trees">
            <span>Same</span>
            <i aria-hidden="true" style={{ background: COOLER_CSS_GRADIENT }} />
            <span>{Math.round(deltaF(cfg.heatDisplay.changeScaleC))} °F cooler</span>
          </div>
          <p className="fig__extra">Blue is where the street feels cooler with the new trees; deeper blue, cooler. Hold to see today for how hot it feels now.</p>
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
        <TreeKeys mode="heat" planted={planted} />
      </ul>
    </>
  );
}

function WhoBody({ cfg, s, inv }: { cfg: AppConfig; s: Summary; inv: InViewFigures | null }) {
  // new trees per who-would-plant group: the district's, or those in view
  const groups = inv
    ? cfg.whoGroups.map((g, i) => ({ id: g.id, label: g.label, color: g.color, trees: inv.v.treesByGroup[i] ?? 0 }))
    : s.whoGroups.groups.map((g) => ({ id: g.id, label: g.label, color: g.color, trees: g.trees }));
  const total = groups.reduce((n, g) => n + g.trees, 0);
  if (total === 0) return <Figure value="No new trees" line={inv ? "None of the new trees is in view." : "Nothing to plant in this setting."} />;
  // who would plant: groups that share an actor (streets and parks: NYC Parks) count together
  const whoOf = new Map(cfg.whoGroups.map((g) => [g.id, g.who]));
  const byWho = new Map<string, number>();
  for (const g of groups) {
    const w = whoOf.get(g.id) ?? g.label;
    byWho.set(w, (byWho.get(w) ?? 0) + g.trees);
  }
  const [topWho, topTrees] = [...byWho.entries()].sort((a, b) => b[1] - a[1])[0];
  const rows = groups.filter((g) => g.trees > 0).sort((a, b) => b.trees - a.trees);
  const all = topTrees === total;
  return (
    <>
      <Figure
        value={topWho}
        line={all ? `would plant every new tree${inv ? " in view" : ""}.` : `would plant the most new trees${inv ? " in view" : ""}: ${pct(topTrees / total)}, about ${about(topTrees)} of ${about(total)}.`}
      />
      <ul className="whobars" aria-label="New trees by who would plant them, and on what land">
        {rows.map((g) => (
          <li key={g.id}>
            <i className="whobars__sw" style={{ background: g.color }} />
            <span className="whobars__label">
              {whoOf.get(g.id) ?? g.label}
              <small>{g.label}</small>
            </span>
            <span className="whobars__bar" aria-hidden="true">
              <b style={{ width: `${Math.max(1, (g.trees / total) * 100)}%`, background: g.color }} />
            </span>
            <span className="whobars__n">{pct(g.trees / total)}</span>
          </li>
        ))}
      </ul>
      <p className="fig__extra">New trees are colored by who controls the land. {int(total)} in all{inv ? " in view" : ""}.</p>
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
  const district = chosen ? cfg.districts.find((d) => d.id === id) : undefined;
  return (
    <div className="start" aria-live="polite">
      <ol className="start__steps">
        <li className={district ? "done" : "now"}>
          <b>Choose a district</b>
          <span>{district ? `${district.name}: ${district.neighborhoods}.` : "On the left, or click one of the three on the map."}</span>
        </li>
        <li className={district ? "now" : ""}>
          <b>Choose where to plant</b>
          <span>Switch on one or more kinds of land: street trees, public land, backyards and businesses, paved ground.</span>
        </li>
      </ol>
      {district && s && s.district.id === district.id && (
        <p className="start__today">
          Tree cover today: <b>{pct0(s.canopy.todayPct)}</b>.
        </p>
      )}
      <p className="start__then">
        The results show here: how many trees, tree cover against the 30% citywide goal, and what changes for priority places,
        shade, heat and who would plant.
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
  const { setMode, setDetailOpen, setAboutOpen } = useStore.getState();
  const s = status.kind === "ready" ? status.results.summary : null;
  const planted = view !== "today" && s !== null && s.trees.new > 0;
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
                {inv.v.districtShare < 0.01 ? "less than 1%" : pct(inv.v.districtShare)} of the district. Tree cover, for the
                whole district, goes from {pct0(s.canopy.todayPct)} to <b className="canopy">{canopyAfter(s)}</b>.
              </p>
            ) : (
              <>
                <Headline s={s} />
                <Yardstick s={s} />
              </>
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
                    {t.label}
                    <span aria-hidden="true">{on ? "▾" : "▸"}</span>
                  </button>
                  {on && (
                    <div className="topic__body" role="tabpanel" id={`topic-${t.id}-body`} aria-labelledby={`topic-${t.id}`} aria-live="polite">
                      {t.id === "priorities" && <PrioritiesBody cfg={cfg} s={s} planted={planted} inView={inv !== null} />}
                      {t.id === "shade" && <ShadeBody s={s} hour={hour} planted={planted} inv={inv} />}
                      {t.id === "heat" && <HeatBody cfg={cfg} s={s} planted={planted} inv={inv} />}
                      {t.id === "who" && <WhoBody cfg={cfg} s={s} inv={inv} />}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
          <button type="button" className="btn-detail" onClick={() => setDetailOpen(true)}>
            Detailed outcomes
          </button>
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
