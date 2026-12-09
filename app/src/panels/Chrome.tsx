// Step tabs, the Today / Planted / Change switch, legends, the synthetic-results banner and
// About the data, which holds the detail the main screen leaves out.

import { useEffect, useRef } from "react";
import { C, COOLER_CSS_GRADIENT, HEAT_CSS_GRADIENT, START_COLORS } from "../lib/colors";
import { engineLabel, inAbout, int, pct, pct0, pct1 } from "../lib/format";
import { allOfThem } from "../lib/headlines";
import { placeGlyph } from "../map/icons";
import { isChangeHighlight } from "../map/layers";
import type { Summary, View } from "../lib/types";
import { useResultStatus, useStore } from "../state/store";
import type { Mode } from "../state/url";

const MODES: { id: Mode; label: string }[] = [
  { id: "priorities", label: "Priorities" },
  { id: "shade", label: "Shade" },
  { id: "heat", label: "Heat" },
  { id: "who", label: "Who would plant" },
];

const VIEWS: { id: View; label: string }[] = [
  { id: "today", label: "Today" },
  { id: "planted", label: "Planted" },
  { id: "change", label: "Change" },
];

export function ModeBar() {
  const mode = useStore((s) => s.mode);
  const view = useStore((s) => s.view);
  const { setMode, setView } = useStore.getState();
  return (
    <nav className="modebar" aria-label="Map view">
      <div className="tabs" role="tablist">
        {MODES.map((m, i) => (
          <button key={m.id} role="tab" aria-selected={mode === m.id} className={mode === m.id ? "on" : ""} onClick={() => setMode(m.id)}>
            <span className="tabs__n">{String(i + 2).padStart(2, "0")}</span>
            {m.label}
          </button>
        ))}
      </div>
      <div className="seg seg--small" role="radiogroup" aria-label="Show the district today, planted, or what changes">
        {VIEWS.map((v) => (
          <button key={v.id} role="radio" aria-checked={view === v.id} className={view === v.id ? "on" : ""} onClick={() => setView(v.id)}>
            {v.label}
          </button>
        ))}
      </div>
    </nav>
  );
}

/** A priority place's map symbol, for the legend. */
function PlaceSymbol({ id }: { id: string }) {
  const g = placeGlyph(id);
  return (
    <svg className="sym" viewBox="0 0 24 24" aria-hidden="true">
      <circle cx="12" cy="12" r="12" fill={C.text} />
      <g transform="translate(12 12) scale(0.86) translate(-12 -12)" fill="#fff" stroke="none">
        {g.fill && <path d={g.fill} fillRule="evenodd" />}
        {g.stroke && <path d={g.stroke} fill="none" stroke="#fff" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />}
      </g>
    </svg>
  );
}

export function Legend() {
  const cfg = useStore((s) => s.cfg)!;
  const mode = useStore((s) => s.mode);
  const view = useStore((s) => s.view);
  const planted = view !== "today";
  const highlight = isChangeHighlight(mode, view);
  const status = useResultStatus();
  const anyNew = status.kind === "ready" && status.results.summary.trees.new > 0;
  const isPriority = (component: string) => cfg.priorities.some((p) => p.components.includes(component));
  const canopy = (
    <>
      <li><i className="dot" style={{ background: highlight ? C.todayCanopyMuted : C.canopyText }} />Today’s canopy</li>
      {planted && <li><i className="dot" style={{ background: highlight ? C.change : C.canopy }} />{highlight ? "New trees at mature size" : "New canopy at mature size"}</li>}
    </>
  );
  return (
    <div className="panel panel--legend" aria-label="Legend">
      {mode === "priorities" && (
        <ul className="legend">
          {cfg.placeLayers.filter((l) => l.component && isPriority(l.component)).map((l) => (
            <li key={l.id}><PlaceSymbol id={l.id} />{l.label}</li>
          ))}
          <li>
            <i style={{ background: C.priority }} />
            Sidewalk near a priority place
          </li>
        </ul>
      )}
      {mode === "priorities" && planted && anyNew && (
        <div className="startscale" aria-label="Where to start: new trees in the order the tool suggests planting them">
          <span>Where to start: plant first</span>
          {START_COLORS.slice(0, cfg.startOrder.bands.length).map((c, i) => (
            <i key={c} style={{ background: c }} title={cfg.startOrder.bands[i]} />
          ))}
          <span>last</span>
        </div>
      )}
      {mode === "shade" && view !== "change" && (
        <ul className="legend">
          <li><i style={{ background: C.sun }} />Sidewalk in sun</li>
          <li><i style={{ background: C.shaded }} />Sidewalk in shade</li>
          {canopy}
        </ul>
      )}
      {mode === "shade" && view === "change" && (
        <ul className="legend">
          <li><i style={{ background: C.gain }} />Sidewalk that gains shade at this hour</li>
          {canopy}
        </ul>
      )}
      {mode === "heat" && view !== "change" && (
        <div className="heatscale">
          <span>Cooler</span>
          <i aria-hidden="true" style={{ background: HEAT_CSS_GRADIENT }} />
          <span>Hotter</span>
        </div>
      )}
      {mode === "heat" && view === "change" && (
        <>
          <div className="heatscale heatscale--cooler">
            <span>No change</span>
            <i aria-hidden="true" style={{ background: COOLER_CSS_GRADIENT }} />
            <span>Cooler</span>
          </div>
          <ul className="legend legend--under">{canopy}</ul>
        </>
      )}
      {mode === "who" && (
        <ul className="legend">
          {cfg.whoGroups.map((w) => (
            <li key={w.id}><i style={{ background: w.color }} />{w.label}</li>
          ))}
        </ul>
      )}
    </div>
  );
}

export function Banner() {
  const cfg = useStore((s) => s.cfg)!;
  const setAboutOpen = useStore.getState().setAboutOpen;
  if (!cfg.synthetic) return null;
  return (
    <div className="banner" role="note">
      <b>Synthetic results</b>
      <span>Real planting ground; placeholder shade and heat. Not planting proposals.</span>
      <button className="linkish" onClick={() => setAboutOpen(true)}>
        About the data
      </button>
    </div>
  );
}

const STATUS_LABEL: Record<string, string> = {
  packaged: "Real, packaged",
  fetched: "Real, fetched",
  derived: "Derived",
  approximate: "Approximate",
  synthetic: "Synthetic",
  planned: "Planned",
  candidate: "Candidate",
};

/** The numbers behind the headlines, for the setting on screen. */
function PlanDetail({ s }: { s: Summary }) {
  const cfg = useStore((st) => st.cfg)!;
  const hd = cfg.heatDisplay;
  const c1 = (v: number | null) => (v === null ? "–" : `${v > 0 ? "+" : ""}${v.toFixed(1)} °C`);
  return (
    <>
      <h3>This plan in detail</h3>
      <p>
        {s.strategies.labels.length ? s.strategies.labels.join(" + ") : "Nothing switched on"}, {s.district.name}:{" "}
        <b>{int(s.trees.new)}</b> new trees. Canopy {pct1(s.canopy.todayPct)} today, {pct1(s.canopy.afterPct)} planted. The
        citywide goal is {pct0(s.goal.pct)} by 2040; the Urban Forest Plan sets no figure for a single district, so the
        tool uses it as a yardstick.
      </p>

      <h4>What each switch adds in this district</h4>
      <table className="tbl tbl--data tbl--ladder">
        <thead>
          <tr><th>Switch</th><th>New trees</th><th>Canopy added</th></tr>
        </thead>
        <tbody>
          {cfg.strategies.map((st) => {
            const r = s.parts.switches[st.id];
            if (!r) return null;
            return (
              <tr key={st.id} className={s.strategies.on.includes(st.id) ? "is-current" : ""}>
                <td>{st.label}{s.strategies.on.includes(st.id) ? " (on)" : ""}</td>
                <td>{int(r.trees)}</td>
                <td>+{r.canopyPts.toFixed(1)} points</td>
              </tr>
            );
          })}
          <tr>
            <td>{allOfThem(cfg.strategies.length)} together</td>
            <td>{int(s.parts.all.trees)}</td>
            <td>{pct1(s.canopy.allPct)} canopy</td>
          </tr>
        </tbody>
      </table>
      <p className="muted small">
        Each switch plants every site of its kind, and a tree stands in the same place whichever other switches are on,
        so a combination is its switches added together. Crowns on different kinds of land can overlap a little, so the
        points can add up to slightly more than the canopy of the combination.{" "}
        {s.goal.allReaches
          ? `${allOfThem(cfg.strategies.length)} together reach the ${pct0(s.goal.pct)} goal.`
          : `Even ${allOfThem(cfg.strategies.length).toLowerCase()} together stop ${(s.goal.pct - s.canopy.allPct).toFixed(1)} points short of the ${pct0(s.goal.pct)} goal.`}
      </p>

      <h4>Shade</h4>
      <table className="tbl tbl--data">
        <thead>
          <tr><th>Sidewalk in shade, {s.shade.window}</th><th>Today</th><th>Planted</th></tr>
        </thead>
        <tbody>
          <tr><td>All sidewalks</td><td>{pct(s.shade.windowToday)}</td><td>{pct(s.shade.windowAfter)}</td></tr>
          {s.shade.nearPriority.map((n) => (
            <tr key={n.id}>
              <td>Near: {n.label.toLowerCase()}</td>
              <td>{n.today === null ? "–" : pct(n.today)}</td>
              <td>{n.after === null ? "–" : pct(n.after)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        These are the tool’s own figures: the share of sidewalk area in shade. On streets and sidewalks the measures of
        record are the Shade Index and the Shade Availability Index of the {cfg.shadeIndices.credit}
        {cfg.shadeIndices.connected ? "." : "; they are not connected to this prototype yet."} {cfg.shadeIndices.limit}
      </p>

      <h4>Heat</h4>
      <p>
        {hd.label}. Averaged {s.heat.window}
        {s.heat.window.endsWith(".") ? "" : "."}
      </p>
      <table className="tbl tbl--data">
        <thead>
          <tr><th>Change in felt temperature</th><th>Planted, compared with today</th></tr>
        </thead>
        <tbody>
          <tr><td>Where new shade falls on sidewalks</td><td>{c1(s.heat.newShadeChangeC)}</td></tr>
          {s.heat.nearPriority.map((n) => (
            <tr key={n.id}><td>Near: {n.label.toLowerCase()}</td><td>{c1(n.changeC)}</td></tr>
          ))}
          <tr><td>District average</td><td>{c1(s.heat.meanChangeC)}</td></tr>
        </tbody>
      </table>
      <table className="tbl tbl--data">
        <thead>
          <tr><th>Share of the district by heat stress</th><th>Today</th><th>Planted</th></tr>
        </thead>
        <tbody>
          {hd.bands.map((b) => (
            <tr key={b.id}>
              <td>
                {b.label}
                {b.fromC !== null && b.toC !== null ? ` (${b.fromC}–${b.toC} °C)` : b.toC !== null ? ` (below ${b.toC} °C)` : ""}
              </td>
              <td>{pct(s.heat.bandsToday[b.id] ?? 0)}</td>
              <td>{pct(s.heat.bandsAfter[b.id] ?? 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        A change smaller than {hd.aboutTheSameC} °C reads “about the same”.
        {s.heat.scale === "standin" ? " The heat figures come from a stand-in engine, on a made-up temperature scale, until Infrared.city results arrive." : ""}
      </p>

      <h4>Who would plant</h4>
      <table className="tbl tbl--data tbl--stack">
        <thead>
          <tr><th>Land</th><th>New trees</th><th>Who controls it</th><th>Who would plant</th><th>Urban Forest Plan actions</th></tr>
        </thead>
        <tbody>
          {s.whoPlants.map((r) => (
            <tr key={r.id} className={r.trees ? "" : "is-off"}>
              <td><i className="sw" style={{ background: r.color }} />{r.label}</td>
              <td data-label="New trees">{int(r.trees)}</td>
              <td data-label="Who controls it">{r.controller}</td>
              <td data-label="Who would plant">{r.whoWouldPlant}</td>
              <td data-label="Urban Forest Plan actions">{r.ufpActions.join(", ")}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        Owner types and large public or institutional owners only, never individual homeowners.
        {cfg.ownerNaming.enabled ? "" : " Owner names are hidden while results are synthetic."}
      </p>
      <p className="muted small">
        Engines: shade, {engineLabel("shade", s.engines.shade)}; heat, {engineLabel("heat", s.engines.heat)}.
      </p>
    </>
  );
}

export function AboutData() {
  const cfg = useStore((s) => s.cfg)!;
  const open = useStore((s) => s.aboutOpen);
  const status = useResultStatus();
  const summary = status.kind === "ready" ? status.results.summary : null;
  const setAboutOpen = useStore.getState().setAboutOpen;
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  const hours = cfg.hours;
  return (
    <dialog ref={ref} className="about" onClose={() => setAboutOpen(false)} aria-labelledby="about-title">
      <header>
        <h2 id="about-title">About the data</h2>
        <button className="icon-btn" onClick={() => setAboutOpen(false)} aria-label="Close">
          ✕
        </button>
      </header>
      {cfg.synthetic && <p className="about__notice">{inAbout(cfg.syntheticNotice)}</p>}

      <h3>What every result assumes</h3>
      <p>
        {cfg.assumptions.short} {inAbout(cfg.assumptions.dataYears)} Shade is shown for {cfg.designDay.label}, {hours[0]}:00 to{" "}
        {hours[hours.length - 1]}:00. No one places or moves trees by hand. Four switches set which land gets trees: street-tree
        sites, public land, backyards and businesses, and paved ground. Street trees go in the empty street spaces NYC
        Parks records. The next two plant the open ground The Nature Conservancy maps as plantable (Practical Canopy,
        2026), by who controls it. Paved ground is parking lots and paved yards on any lot, public or private, that would
        have to be opened up first; the tool counts pavement at least 14 feet wide. Off the street, trees stand 30 feet
        apart on public land and in yards, 35 feet on other lots and paved ground, and 10 feet from buildings, each
        drawn with a 27-foot crown. Each switch plants every site of its kind, in any combination. The
        citywide 30% canopy goal is a yardstick, not a stopping point. The priorities are the same for everyone: they
        define the sidewalks the Priorities step reports on and count a little toward the order it suggests starting in.
        The tool models no budget and no years, so that order is not a schedule. Trees are placed and counted only
        inside the district line; the 300 m around it is drawn pale because its buildings and trees shade the district’s
        sidewalks. Every setting is worked out ahead of time, so nothing is computed when a control moves.
      </p>

      {open && summary && <PlanDetail s={summary} />}

      <h3>Sources</h3>
      <p className="muted small">Data version {cfg.dataVersion}, results version {cfg.resultsVersion}.</p>
      <table className="tbl tbl--data tbl--stack">
        <thead>
          <tr>
            <th>Dataset</th>
            <th>Status</th>
            <th>Used for</th>
            <th>Caveats</th>
          </tr>
        </thead>
        <tbody>
          {cfg.datasets.map((d) => (
            <tr key={d.id}>
              <td>
                <b>{d.name}</b>
                <br />
                <span className="muted">
                  {d.provider}
                  {d.vintage ? `, ${d.vintage}` : ""}
                </span>
              </td>
              <td>
                <span className={`chip chip--${d.status}`}>{STATUS_LABEL[d.status] ?? d.status}</span>
              </td>
              <td data-label="Used for">{d.usedFor.join("; ")}</td>
              <td data-label="Caveats" className="muted">{d.caveats}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </dialog>
  );
}
