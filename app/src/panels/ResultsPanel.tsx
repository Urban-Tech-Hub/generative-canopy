// What the strategy changes, for the view that is showing (mock-up steps 02-05).

import { useMemo } from "react";
import { acres, engineLabel, int, pct, pct1 } from "../lib/format";
import type { Summary } from "../lib/types";
import { useStore } from "../state/store";
import { BeforeAfter, ShadeByHour, WhoPlantsBars } from "./charts";

export function TitlePanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const d = cfg.districts.find((x) => x.id === scenario.district)!;
  const st = cfg.strategies.find((x) => x.id === scenario.strategy)!;
  return (
    <header className="panel panel--title">
      <h1>
        Generative <span>Canopy</span>
      </h1>
      <p className="label">Current strategy</p>
      <strong>{st.label}</strong>
      <p className="title__district">
        {d.name}
        <br />
        <span>{d.neighborhoods}</span>
      </p>
    </header>
  );
}

export function ResultsPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const summary = useStore((s) => s.summary);
  const mode = useStore((s) => s.mode);
  const compare = useStore((s) => s.compare);
  const run = useStore((s) => s.run);
  const district = useStore((s) => s.district);
  const scenario = useStore((s) => s.scenario)!;

  if (!summary || summary.district.id !== scenario.district) {
    return (
      <section className="panel panel--results" aria-busy="true">
        <p className="muted">{run.kind === "error" ? run.message : district ? "Placing trees…" : "Loading the district…"}</p>
      </section>
    );
  }
  const after = compare === "after";
  return (
    <section className="panel panel--results" aria-label="What the strategy changes">
      <Headline s={summary} />
      {mode === "priorities" && <Priorities />}
      {mode === "shade" && <Shade s={summary} after={after} />}
      {mode === "heat" && <Heat s={summary} after={after} />}
      {mode === "who" && <Who s={summary} />}
      <p className="engines">
        Shade: {engineLabel("shade", summary.engines.shade)}. Heat: {engineLabel("heat", summary.engines.heat)}
        {summary.engines.heatNote && summary.engines.heat !== "standin" ? ` (${summary.engines.heatNote})` : ""}.{" "}
        {cfg.synthetic && <b>Synthetic results.</b>}
      </p>
    </section>
  );
}

function Headline({ s }: { s: Summary }) {
  const c = s.canopy;
  return (
    <div className="headline">
      <p className="headline__trees">
        <b>{int(s.trees.new)}</b> new trees
      </p>
      <p className="headline__canopy">
        Canopy <b>{pct1(c.todayPct)}</b> → <b className="canopy">{pct1(c.afterPct)}</b> of the district
      </p>
      {c.reached ? (
        <p className="ok">Reaches the {pct1(c.targetPct)} target ({acres(c.addedM2)} of new canopy).</p>
      ) : (
        <p className="warn">
          Falls short of the {pct1(c.targetPct)} target: this strategy runs out of room at about {pct1(c.afterPct)}.
          Try a strategy that plants on more kinds of land.
        </p>
      )}
    </div>
  );
}

function Priorities() {
  const cfg = useStore((st) => st.cfg)!;
  const draft = useStore((st) => st.draft)!;
  const district = useStore((st) => st.district);
  const counts = useMemo(() => {
    const out = new Map<number, number>();
    for (const f of district?.places.features ?? []) out.set(f.t, (out.get(f.t) ?? 0) + 1);
    return out;
  }, [district]);
  return (
    <div className="block">
      <p className="label">Sidewalks near priority places</p>
      <p className="muted small">
        Pins mark priority places; pink sidewalks are within reach of the ones weighted above zero. Moving a slider
        changes this view at once; press <i>Place trees</i> to re-plan. Shade near each type is in the Shade view.
      </p>
      <table className="tbl">
        <thead>
          <tr>
            <th>Place</th>
            <th>Weight</th>
            <th>Sites</th>
          </tr>
        </thead>
        <tbody>
          {cfg.priorityTypes.map((p, i) => {
            const source = district?.meta.placeSources?.[p.id] ?? p.source ?? "";
            return (
              <tr key={p.id} className={(draft.weights[p.id] ?? 0) > 0 ? "" : "is-off"}>
                <td>
                  <i className="num" aria-hidden="true">{i + 1}</i>
                  {p.label}
                  {!source.startsWith("fetched") && <sup title={source}>*</sup>}
                </td>
                <td>{draft.weights[p.id] ?? 0}</td>
                <td>{counts.get(i) ?? 0}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted small">* Synthetic or approximate locations until the real layers are fetched (hover for the source).</p>
    </div>
  );
}

function Shade({ s, after }: { s: Summary; after: boolean }) {
  const cfg = useStore((st) => st.cfg)!;
  const hour = useStore((st) => st.hour);
  const setHour = useStore.getState().setHour;
  const sh = s.shade;
  const i = hour === "window" ? -1 : sh.hours.indexOf(hour);
  const today = i >= 0 ? sh.todayByHour[i] : sh.windowToday;
  const aft = i >= 0 ? sh.afterByHour[i] : sh.windowAfter;
  return (
    <div className="block">
      <BeforeAfter label={i >= 0 ? "Sidewalk in shade at this hour" : "Sidewalk in shade, 1–6 PM"} today={today} after={after ? aft : null} fmt={(x) => pct(x)} />
      <ShadeByHour
        hours={sh.hours}
        today={sh.todayByHour}
        after={after ? sh.afterByHour : null}
        current={hour}
        windowHours={[cfg.heatWindow.from, cfg.heatWindow.to]}
        onPick={(h) => setHour(h)}
      />
      {after && (
        <>
          <p className="label">Near priority places, 1–6 PM</p>
          <ul className="near">
            {sh.nearPriority.map((n) => (
              <li key={n.id}>
                <span>{n.label}</span>
                <span className="near__v">
                  {pct(n.today)} → <b>{pct(n.after)}</b>
                </span>
              </li>
            ))}
          </ul>
        </>
      )}
    </div>
  );
}

function Heat({ s, after }: { s: Summary; after: boolean }) {
  const h = s.heat;
  return (
    <div className="block">
      <BeforeAfter
        label="Area in today's hottest fifth"
        today={h.hottestFifthToday}
        after={after ? h.hottestFifthAfter : null}
        fmt={(x) => pct(x)}
      />
      {after && (
        <p className="muted small">
          {pct(h.shareCooler)} of the district's 10 m cells feel cooler, averaged {h.window}. Felt heat is shown on a
          relative scale, cooler to hotter, not as temperatures.
        </p>
      )}
    </div>
  );
}

function Who({ s }: { s: Summary }) {
  const cfg = useStore((st) => st.cfg)!;
  return (
    <div className="block">
      <p className="label">Who would plant</p>
      <WhoPlantsBars rows={s.whoPlants} showOwners={cfg.ownerNaming.enabled} />
      <p className="muted small">
        Owner types and large public or institutional owners only, never individual homeowners.
        {cfg.ownerNaming.enabled ? "" : " Owner names are hidden while results are synthetic."}
      </p>
    </div>
  );
}
