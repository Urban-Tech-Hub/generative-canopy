// The priority-place symbol, the synthetic-results banner and About the data (assumptions and
// sources). The view selector, legends and figures are in the results panel (Results.tsx); the
// exact figures in DetailPanel.

import { useEffect, useRef } from "react";
import { C } from "../lib/colors";
import { inAbout } from "../lib/format";
import { placeGlyph } from "../map/icons";
import { useStore } from "../state/store";

/** A priority place's map symbol, for the legend. */
export function PlaceSymbol({ id }: { id: string }) {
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
        apart on public land and in yards, 35 feet on other lots and paved ground, and 10 feet from buildings. Each
        new tree is drawn at the size it would reach by 2040, a crown 10 to 18 feet across. How fast it grows and
        how likely it is to live come from published studies of city trees, not from this site or its species.
        Each switch plants every site of its kind, in any combination. The
        citywide 30% canopy goal is a yardstick, not a stopping point. The priorities are the same for everyone: they
        define the sidewalks the Priorities step reports on and count a little toward the order it suggests starting in.
        The tool models no budget limit and no planting schedule, so that order is not a schedule. What it would cost
        is an estimate of what planting, replacing and caring for every tree of a setting would take through 2040, in
        a low-to-high range from published prices; no money is committed for it. Trees are placed and counted only
        inside the district line; the 300 m around it is drawn pale because its buildings and trees shade the district’s
        sidewalks. Every setting is worked out ahead of time, so nothing is computed when a control moves.
      </p>
      <p>
        <a href="methodology.html" target="_blank" rel="noopener">
          Methods and assumptions
        </a>
        : each method, each assumption and each source, in full.
      </p>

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
