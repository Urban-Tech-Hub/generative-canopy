// The choices (left-hand panel): the district and the switches. Each switch plants every site of
// one kind of land; any combination can be on, and every combination is a stored result, so a
// switch applies at once. There is no control for priorities: they are the same for everyone.
// "Jump to" flies the map to a place in the district; "Clear choices" starts a new scenario.

import type { JumpPlace } from "../lib/types";
import { useStore } from "../state/store";

const KINDS: { kind: JumpPlace["kind"]; label: string }[] = [
  { kind: "neighborhood", label: "Neighborhoods, least tree cover first" },
  { kind: "station", label: "Subway stations" },
  { kind: "plaza", label: "Plazas" },
  { kind: "park", label: "Parks" },
];

/** A menu of places in the district; picking one flies the map there. */
function JumpTo({ places }: { places: JumpPlace[] }) {
  if (!places.length) return null;
  const go = (v: string) => {
    if (v === "all") window.dispatchEvent(new CustomEvent("canopy:fit"));
    else if (places[+v]) window.dispatchEvent(new CustomEvent("canopy:fly", { detail: places[+v] }));
  };
  return (
    <label className="jump">
      <span className="label">Jump to</span>
      <select
        value=""
        onChange={(e) => {
          go(e.target.value);
          e.target.blur();
        }}
      >
        <option value="" disabled>
          A place in the district…
        </option>
        <option value="all">The whole district</option>
        {KINDS.map(({ kind, label }) => {
          const rows = places.map((p, i) => [p, i] as const).filter(([p]) => p.kind === kind);
          return rows.length ? (
            <optgroup key={kind} label={label}>
              {rows.map(([p, i]) => (
                <option key={i} value={i}>
                  {p.label}: {p.note}
                </option>
              ))}
            </optgroup>
          ) : null;
        })}
      </select>
    </label>
  );
}

export function ControlPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const chosen = useStore((s) => s.chosen);
  const { setDistrict, toggleStrategy, clearChoices } = useStore.getState();
  const anyOn = cfg.strategies.some((s) => (scenario.strategies[s.id] ?? 0) === 1);
  const anything = chosen || anyOn;

  return (
    <aside className="panel panel--pick" aria-label="Choose a district and where to plant">
      <h1>
        The Generative <span>Canopy</span>
      </h1>
      <p className="label">1. Choose a district</p>
      <div className="seg" role="radiogroup" aria-label="District">
        {cfg.districts.map((d) => (
          <button
            key={d.id}
            role="radio"
            aria-checked={chosen && d.id === scenario.district}
            className={chosen && d.id === scenario.district ? "on" : ""}
            onClick={() => setDistrict(d.id)}
            title={`${d.name}: ${d.neighborhoods}`}
          >
            {d.short}
          </button>
        ))}
      </div>
      {chosen && <JumpTo key={scenario.district} places={cfg.jumpTo?.[scenario.district] ?? []} />}

      <p className="label" id="switches-label">2. Plant trees on</p>
      <ul className="opts opts--check" role="group" aria-labelledby="switches-label" aria-describedby="switches-note">
        {cfg.strategies.map((s) => {
          const on = (scenario.strategies[s.id] ?? 0) === 1;
          return (
            <li key={s.id}>
              <button role="switch" aria-checked={on} className={on ? "on" : ""} onClick={() => toggleStrategy(s.id)} title={`Who would act: ${s.whoActs}`}>
                <b>{s.label}</b>
                <span>{s.blurb}</span>
              </button>
            </li>
          );
        })}
      </ul>
      <p className="pick__note" id="switches-note">
        Switch on any combination. Each plants every site of its kind, so a combination is its parts added together.
      </p>
      <button className="btn-clear" onClick={clearChoices} disabled={!anything} title="Turn every switch off and go back to the citywide map">
        Clear choices and start a new scenario
      </button>
    </aside>
  );
}
