// Time of day on the design day (the mock-up's sun panel). Shown with the shade step only:
// felt heat is one afternoon figure and has no hour.

import { formatHour } from "../lib/sun";
import { useStore } from "../state/store";

export function SunPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const hour = useStore((s) => s.hour);
  const district = useStore((s) => s.district);
  const mode = useStore((s) => s.mode);
  const setHour = useStore.getState().setHour;
  const hours = cfg.hours;
  if (mode !== "shade") return null;

  const i = Math.max(0, hours.indexOf(hour));
  const elev = district?.meta.sun[i]?.elevation ?? null;
  // the sun's path over the hours shown, drawn like the mock-up
  const t = i / (hours.length - 1);
  const bx = (1 - t) ** 2 * 6 + 2 * (1 - t) * t * 125 + t ** 2 * 244;
  const by = (1 - t) ** 2 * 30 + 2 * (1 - t) * t * -18 + t ** 2 * 30;

  return (
    <section className="panel panel--sun" aria-label="Time of day">
      <p>
        <b>{formatHour(hours[i])}</b>
        <em>{cfg.designDay.label}</em>
        {elev !== null && <small className="label">Sun {elev.toFixed(1)}°</small>}
      </p>
      <svg viewBox="0 0 250 34" fill="none" aria-hidden="true">
        <path d="M6 30 Q125 -18 244 30" stroke="#e8b54a" strokeWidth="1" />
        <path d="M6 30H244" stroke="#1418163d" strokeWidth="1" />
        <circle cx={bx} cy={by} r="5.5" fill="#e8b54a" stroke="#7a5209" />
      </svg>
      <input
        type="range"
        min={0}
        max={hours.length - 1}
        step={1}
        value={i}
        onChange={(e) => setHour(hours[Number(e.target.value)])}
        aria-label="Hour of the day"
        aria-valuetext={formatHour(hours[i])}
      />
      <div className="sun__ends" aria-hidden="true">
        <span>{formatHour(hours[0]).replace(":00", "")}</span>
        <span>{formatHour(hours[hours.length - 1]).replace(":00", "")}</span>
      </div>
    </section>
  );
}
