// District, canopy strategy, planting level and priorities (the mock-up's right-hand panel).
// Every control applies at once: each combination is a stored result.

import { useStore } from "../state/store";

export function ControlPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const { setDistrict, setStrategy, setLevel, setPriority } = useStore.getState();
  const positions = cfg.priorityPositions;

  return (
    <aside className="panel panel--pick" aria-label="Choose a district, strategy, planting level and priorities">
      <p className="label">District</p>
      <div className="seg" role="radiogroup" aria-label="District">
        {cfg.districts.map((d) => (
          <button
            key={d.id}
            role="radio"
            aria-checked={d.id === scenario.district}
            className={d.id === scenario.district ? "on" : ""}
            onClick={() => setDistrict(d.id)}
            title={`${d.name}: ${d.neighborhoods}`}
          >
            {d.short}
          </button>
        ))}
      </div>

      <p className="label">Canopy strategy</p>
      <ul className="opts" role="radiogroup" aria-label="Canopy strategy">
        {cfg.strategies.map((s) => (
          <li key={s.id}>
            <button
              role="radio"
              aria-checked={s.id === scenario.strategy}
              className={s.id === scenario.strategy ? "on" : ""}
              onClick={() => setStrategy(s.id)}
            >
              <b>{s.label}</b>
              <span>{s.blurb}</span>
            </button>
          </li>
        ))}
      </ul>

      <p className="label">Planting level</p>
      <div className="seg" role="radiogroup" aria-label="Planting level">
        {cfg.plantingLevels.map((l) => (
          <button
            key={l.id}
            role="radio"
            aria-checked={l.id === scenario.level}
            className={l.id === scenario.level ? "on" : ""}
            onClick={() => setLevel(l.id)}
            title={l.blurb}
          >
            {l.label}
          </button>
        ))}
      </div>

      <p className="label">Priorities</p>
      <div className="sliders">
        {cfg.priorities.map((p) => {
          const v = scenario.priorities[p.id] ?? 0;
          return (
            <label key={p.id} className="slide" title={p.blurb}>
              <span>{p.label}</span>
              <input
                type="range"
                min={0}
                max={positions.length - 1}
                step={1}
                value={v}
                className={v === 0 ? "is-off" : ""}
                onChange={(e) => setPriority(p.id, Number(e.target.value))}
                aria-valuetext={positions[v].long}
              />
              <b className={v === 0 ? "is-off" : ""}>{positions[v].label}</b>
            </label>
          );
        })}
      </div>
    </aside>
  );
}
