// District, canopy strategy and priorities (the mock-up's right-hand panel). Every control
// applies at once: each combination is a stored result. The sliders only steer "To the 30% goal";
// in the other strategies every site of their land gets a tree, so the sliders are shown switched
// off with the strategy's one-line reason, and the positions set before come back with "goal".

import { useStore } from "../state/store";

export function ControlPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const { setDistrict, setStrategy, setPriority } = useStore.getState();
  const positions = cfg.priorityPositions;
  const strategy = cfg.strategies.find((s) => s.id === scenario.strategy);
  const applies = strategy?.prioritiesApply ?? false;

  return (
    <aside className="panel panel--pick" aria-label="Choose a district, canopy strategy and priorities">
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

      <p className="label" id="priorities-label">Priorities</p>
      {strategy && (
        <p className={applies ? "pick__note" : "pick__note pick__note--off"} id="priorities-note">
          {strategy.prioritiesNote}
        </p>
      )}
      <div
        className={applies ? "sliders" : "sliders is-disabled"}
        role="group"
        aria-labelledby="priorities-label"
        aria-describedby="priorities-note"
        aria-disabled={!applies || undefined}
      >
        {cfg.priorities.map((p) => {
          const v = applies ? (scenario.priorities[p.id] ?? 0) : 0;
          const off = v === 0 ? "is-off" : "";
          return (
            <label key={p.id} className="slide" title={applies ? p.blurb : undefined}>
              <span>{p.label}</span>
              <input
                type="range"
                min={0}
                max={positions.length - 1}
                step={1}
                value={v}
                disabled={!applies}
                tabIndex={applies ? undefined : -1}
                className={off}
                onChange={(e) => setPriority(p.id, Number(e.target.value))}
                aria-valuetext={applies ? positions[v].long : "Does not apply to this strategy"}
              />
              <b className={off}>{applies ? positions[v].label : "–"}</b>
            </label>
          );
        })}
      </div>
    </aside>
  );
}
