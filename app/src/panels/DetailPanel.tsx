// Detailed outcomes: every figure behind the outcome cards, for readers who want the numbers.
// It opens beside the results panel from "Detailed outcomes" or the in-view chip, and holds what
// the main screen used to: in view against the district, what each switch adds, shade near each
// kind of place, heat in °F with °C beside it, and who controls the land.

import { useEffect, useRef } from "react";
import { changeFC, degF, engineLabel, int, pct, pct0, pct1 } from "../lib/format";
import { allOfThem } from "../lib/headlines";
import type { Summary } from "../lib/types";
import { useResultStatus, useStore } from "../state/store";
import { ViewTable } from "./InView";

function Figures({ s }: { s: Summary }) {
  const cfg = useStore((st) => st.cfg)!;
  const hd = cfg.heatDisplay;
  return (
    <>
      <p>
        {s.strategies.labels.length ? s.strategies.labels.join(" + ") : "Nothing switched on"}, {s.district.name}:{" "}
        <b>{int(s.trees.new)}</b> new trees. Tree cover {pct1(s.canopy.todayPct)} today, {pct1(s.canopy.afterPct)} planted.
        The citywide goal is {pct0(s.goal.pct)} by 2040; the Urban Forest Plan sets no figure for a single district, so
        the tool uses it as a yardstick.
      </p>

      <h4>On screen and in the whole district</h4>
      <InViewSection s={s} />

      <h4>What each switch adds in this district</h4>
      <table className="tbl tbl--data tbl--ladder">
        <thead>
          <tr><th>Switch</th><th>New trees</th><th>Tree cover added</th></tr>
        </thead>
        <tbody>
          {cfg.strategies.map((st) => {
            const r = s.parts.switches[st.id];
            if (!r) return null;
            const on = s.strategies.on.includes(st.id);
            return (
              <tr key={st.id} className={on ? "is-current" : ""}>
                <td>{st.label}{on ? " (on)" : ""}</td>
                <td>{int(r.trees)}</td>
                <td>+{r.canopyPts.toFixed(1)} points</td>
              </tr>
            );
          })}
          <tr>
            <td>{allOfThem(cfg.strategies.length)} together</td>
            <td>{int(s.parts.all.trees)}</td>
            <td>{pct1(s.canopy.allPct)} tree cover</td>
          </tr>
        </tbody>
      </table>
      <p className="muted small">
        Each switch plants every site of its kind, and a tree stands in the same place whichever other switches are on,
        so a combination is its switches added together. Crowns on different kinds of land can overlap a little, so the
        points can add up to slightly more than the tree cover of the combination.{" "}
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
          <tr><td>Where new shade falls on sidewalks</td><td>{changeFC(s.heat.newShadeChangeC)}</td></tr>
          {s.heat.nearPriority.map((n) => (
            <tr key={n.id}><td>Near: {n.label.toLowerCase()}</td><td>{changeFC(n.changeC)}</td></tr>
          ))}
          <tr><td>District average</td><td>{changeFC(s.heat.meanChangeC)}</td></tr>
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
                {b.fromC !== null && b.toC !== null
                  ? ` (${degF(b.fromC)} to ${degF(b.toC)})`
                  : b.toC !== null
                    ? ` (below ${degF(b.toC)})`
                    : b.fromC !== null
                      ? ` (above ${degF(b.fromC)})`
                      : ""}
              </td>
              <td>{pct(s.heat.bandsToday[b.id] ?? 0)}</td>
              <td>{pct(s.heat.bandsAfter[b.id] ?? 0)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted small">
        A change smaller than {hd.aboutTheSameC} °C ({(hd.aboutTheSameC * 1.8).toFixed(1)} °F) reads “about the same”.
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

/** The in-view table needs the arrays as well as the summary; read them from the store. */
function InViewSection({ s }: { s: Summary }) {
  const st = useResultStatus();
  if (st.kind !== "ready" || st.results.summary !== s) return null;
  return <ViewTable summary={s} arrays={st.results.arrays} />;
}

export function DetailPanel() {
  const open = useStore((s) => s.detailOpen);
  const setDetailOpen = useStore.getState().setDetailOpen;
  const setAboutOpen = useStore.getState().setAboutOpen;
  const status = useResultStatus();
  const ref = useRef<HTMLElement>(null);

  useEffect(() => {
    if (!open) return;
    ref.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDetailOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, setDetailOpen]);

  if (!open) return null;
  return (
    <aside ref={ref} className="panel detail" aria-labelledby="detail-title" tabIndex={-1}>
      <header>
        <h2 id="detail-title">Detailed outcomes</h2>
        <button className="icon-btn" onClick={() => setDetailOpen(false)} aria-label="Close detailed outcomes">
          ✕
        </button>
      </header>
      {status.kind === "ready" ? <Figures s={status.results.summary} /> : <p className="muted">Loading…</p>}
      <p className="small">
        <button className="linkish" onClick={() => setAboutOpen(true)}>
          How we worked this out: assumptions and sources
        </button>
      </p>
    </aside>
  );
}
