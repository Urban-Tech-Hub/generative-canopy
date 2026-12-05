// Mode bar, legends, the synthetic-results banner and the data sources dialog.

import { useEffect, useRef } from "react";
import { C, HEAT_CSS_GRADIENT } from "../lib/colors";
import { useStore } from "../state/store";
import type { Mode } from "../state/url";

const MODES: { id: Mode; label: string }[] = [
  { id: "priorities", label: "Priorities" },
  { id: "shade", label: "Shade" },
  { id: "heat", label: "Heat" },
  { id: "who", label: "Who plants" },
];

export function ModeBar() {
  const mode = useStore((s) => s.mode);
  const compare = useStore((s) => s.compare);
  const view = useStore((s) => s.view);
  const { setMode, setCompare, setView } = useStore.getState();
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
      <div className="seg seg--small" role="radiogroup" aria-label="Compare">
        <button role="radio" aria-checked={compare === "today"} className={compare === "today" ? "on" : ""} onClick={() => setCompare("today")}>
          Today
        </button>
        <button role="radio" aria-checked={compare === "after"} className={compare === "after" ? "on" : ""} onClick={() => setCompare("after")}>
          Strategy, at maturity
        </button>
      </div>
      <div className="seg seg--small" role="radiogroup" aria-label="Perspective">
        <button role="radio" aria-checked={view === "3d"} className={view === "3d" ? "on" : ""} onClick={() => setView("3d")}>
          3D
        </button>
        <button role="radio" aria-checked={view === "plan"} className={view === "plan" ? "on" : ""} onClick={() => setView("plan")}>
          Plan
        </button>
      </div>
    </nav>
  );
}

export function Legend() {
  const cfg = useStore((s) => s.cfg)!;
  const mode = useStore((s) => s.mode);
  const compare = useStore((s) => s.compare);
  const after = compare === "after";
  return (
    <div className="panel panel--legend" aria-label="Legend">
      {mode === "priorities" && (
        <ul className="legend">
          <li><i className="num">1</i>…<i className="num">7</i>Priority places</li>
          <li><i style={{ background: C.priority }} />Sidewalks near priority places</li>
          <li><i className="dot" style={{ background: C.canopyText }} />Today’s canopy</li>
          {after && <li><i className="dot" style={{ background: C.canopy }} />New canopy</li>}
        </ul>
      )}
      {mode === "shade" && (
        <ul className="legend">
          <li><i style={{ background: C.sun }} />Sidewalk in sun</li>
          <li><i style={{ background: C.shaded }} />Sidewalk in shade</li>
          <li><i className="dot" style={{ background: C.canopyText }} />Today’s canopy</li>
          {after && <li><i className="dot" style={{ background: C.canopy }} />New canopy at mature size</li>}
        </ul>
      )}
      {mode === "heat" && (
        <div className="heatscale">
          <span>Cooler</span>
          <i aria-hidden="true" style={{ background: HEAT_CSS_GRADIENT }} />
          <span>Hotter</span>
        </div>
      )}
      {mode === "who" && (
        <ul className="legend">
          {cfg.whoPlants.map((w) => (
            <li key={w.id}><i style={{ background: w.color }} />{w.label}</li>
          ))}
          <li><i className="dot" style={{ background: C.todayCanopyMuted }} />Today’s canopy</li>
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
      <span>Placeholder placements, shade and heat. Not planting proposals.</span>
      <button className="linkish" onClick={() => setAboutOpen(true)}>
        About the data
      </button>
    </div>
  );
}

const STATUS_LABEL: Record<string, string> = {
  packaged: "Real, packaged",
  derived: "Derived",
  approximate: "Approximate",
  synthetic: "Synthetic",
  planned: "Planned",
  candidate: "Candidate",
};

export function AboutData() {
  const cfg = useStore((s) => s.cfg)!;
  const open = useStore((s) => s.aboutOpen);
  const setAboutOpen = useStore.getState().setAboutOpen;
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  return (
    <dialog ref={ref} className="about" onClose={() => setAboutOpen(false)} aria-labelledby="about-title">
      <header>
        <h2 id="about-title">About the data</h2>
        <button className="icon-btn" onClick={() => setAboutOpen(false)} aria-label="Close">
          ✕
        </button>
      </header>
      <p className="about__notice">{cfg.syntheticNotice}</p>
      <p className="muted small">
        Data version {cfg.dataVersion}, results version {cfg.resultsVersion}. Design day {cfg.designDay.label},{" "}
        {cfg.hours[0]}:00 to {cfg.hours[cfg.hours.length - 1]}:00; felt heat averaged {cfg.heatWindow.from}:00 to{" "}
        {cfg.heatWindow.to}:00.
      </p>
      <table className="tbl tbl--data">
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
              <td>{d.usedFor.join("; ")}</td>
              <td className="muted">{d.caveats}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </dialog>
  );
}
