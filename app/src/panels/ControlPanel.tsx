// District and the switches (the right-hand panel). Each switch plants every site of one
// kind of land; any combination can be on, and every combination is a stored result, so a switch
// applies at once. There is no control for priorities: they are the same for everyone.

import { useStore } from "../state/store";

export function ControlPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const { setDistrict, toggleStrategy } = useStore.getState();

  return (
    <aside className="panel panel--pick" aria-label="Choose a district and where to plant">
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

      <p className="label" id="switches-label">Plant trees on</p>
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
    </aside>
  );
}
