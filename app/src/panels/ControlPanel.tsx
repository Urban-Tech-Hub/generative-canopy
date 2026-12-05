// District, strategy, priority places and canopy target (the mock-up's right-hand panel).

import { pct1 } from "../lib/format";
import { draftDirty, useStore } from "../state/store";

export function ControlPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const draft = useStore((s) => s.draft)!;
  const district = useStore((s) => s.district);
  const run = useStore((s) => s.run);
  const { setDistrict, setStrategy, setWeight, setTarget, applyDraft, resetDraft } = useStore.getState();

  const dirty = draftDirty(cfg, scenario, draft);
  const meta = district?.meta.id === scenario.district ? district.meta : null;
  const today = meta?.stats.canopyPct ?? null;
  const max = meta?.stats.maxPctByStrategy[scenario.strategy] ?? null;
  const dcfg = cfg.districts.find((d) => d.id === scenario.district)!;
  const lo = 0, hi = 50;
  const at = (v: number) => `${((v - lo) / (hi - lo)) * 100}%`;
  const working = run.kind === "working";

  return (
    <aside className="panel panel--pick" aria-label="Choose a district, strategy and priorities">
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

      <p className="label">Planting strategy</p>
      <ul className="opts" role="radiogroup" aria-label="Planting strategy">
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

      <p className="label">Priority places</p>
      <div className="sliders">
        {cfg.priorityTypes.map((p, i) => (
          <label key={p.id} className="slide">
            <span>
              <i className="num" aria-hidden="true">{i + 1}</i>
              {p.label}
            </span>
            <input
              type="range"
              min={0}
              max={100}
              step={cfg.weightStep}
              value={draft.weights[p.id] ?? 0}
              onChange={(e) => setWeight(p.id, Number(e.target.value))}
              aria-valuetext={`${draft.weights[p.id] ?? 0} of 100`}
            />
          </label>
        ))}
      </div>

      <p className="label label--row">
        <span>Canopy target</span>
        <b>{pct1(draft.target)}</b>
      </p>
      <div className="target">
        <input
          type="range"
          min={lo}
          max={hi}
          step={cfg.targetStepPct}
          value={draft.target}
          onChange={(e) => setTarget(Number(e.target.value))}
          aria-label="Canopy target, percent of district land"
        />
        <div className="target__ticks" aria-hidden="true">
          {today !== null && <span className="tick--today" style={{ left: at(today) }} title={`Today: ${pct1(today)}`} />}
          {max !== null && <span className="tick--max" style={{ left: at(Math.min(hi, max)) }} title={`Most this strategy can reach: ${pct1(max)}`} />}
        </div>
        <p className="target__note">
          {today !== null && <>Today {pct1(today)}. </>}
          {max !== null && <>This strategy can reach about {pct1(max)}. </>}
          <span title={dcfg.target.note}>Default {dcfg.target.pct}%: {dcfg.target.source}{dcfg.target.districtSpecific ? "" : " (citywide)"}.</span>
        </p>
      </div>

      <div className="apply">
        <button className="btn btn--solid" disabled={!dirty || working} onClick={applyDraft}>
          {working ? "Placing trees…" : "Place trees"}
        </button>
        {dirty && !working && (
          <button className="btn btn--quiet" onClick={resetDraft}>
            Undo changes
          </button>
        )}
      </div>
      <RunStatus />
    </aside>
  );
}

function RunStatus() {
  const run = useStore((s) => s.run);
  if (run.kind === "working") {
    const p = run.progress;
    const text =
      p.state === "checking"
        ? "Looking for saved results…"
        : p.state === "loading"
          ? "Loading results…"
          : p.state === "queued"
            ? "New scenario: queued"
            : `New scenario: computing ${p.step ?? ""}…`;
    return <p className="status" role="status">{text}</p>;
  }
  if (run.kind === "error") return <p className="status status--error" role="alert">{run.message}</p>;
  return null;
}
