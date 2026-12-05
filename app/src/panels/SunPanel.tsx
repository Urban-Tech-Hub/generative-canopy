// Time of day on the design day: an hourly scrubber and the 1-6 PM summary (mock-up's sun panel).

import { useEffect } from "react";
import { formatHour } from "../lib/sun";
import { useStore } from "../state/store";

export function SunPanel() {
  const cfg = useStore((s) => s.cfg)!;
  const hour = useStore((s) => s.hour);
  const playing = useStore((s) => s.playing);
  const district = useStore((s) => s.district);
  const mode = useStore((s) => s.mode);
  const { setHour, setPlaying } = useStore.getState();
  const hours = cfg.hours;
  const win = cfg.heatWindow;

  useEffect(() => {
    if (!playing) return;
    const t = setInterval(() => {
      const h = useStore.getState().hour;
      const i = h === "window" ? -1 : hours.indexOf(h);
      setHour(hours[(i + 1) % hours.length]);
    }, 1100);
    return () => clearInterval(t);
  }, [playing, hours, setHour]);

  if (mode === "heat") {
    return (
      <section className="panel panel--sun" aria-label="Time">
        <p>
          <b>{formatHour(win.from).replace(":00", "")} to {formatHour(win.to).replace(":00", "")}</b>
          <em>{cfg.designDay.label}</em>
        </p>
        <p className="sun__note">Felt heat is averaged over the hot afternoon, so it has no hour slider.</p>
      </section>
    );
  }
  if (mode !== "shade") return null;

  const sun = district?.meta.sun;
  const i = hour === "window" ? -1 : hours.indexOf(hour);
  const elev = i >= 0 && sun ? sun[i].elevation : null;
  // arc: the sun's path from 9 AM to 7 PM, drawn like the mock-up
  const t = i >= 0 ? i / (hours.length - 1) : 0.5;
  const bx = (1 - t) ** 2 * 6 + 2 * (1 - t) * t * 125 + t ** 2 * 244;
  const by = (1 - t) ** 2 * 30 + 2 * (1 - t) * t * -18 + t ** 2 * 30;

  return (
    <section className="panel panel--sun" aria-label="Time of day">
      <p>
        <b>{hour === "window" ? `${formatHour(win.from).replace(":00", "")}–${formatHour(win.to).replace(":00", "")}` : formatHour(hour)}</b>
        <em>{cfg.designDay.label}</em>
        <small className="label">{elev !== null ? `Sun ${elev.toFixed(1)}°` : "Average"}</small>
      </p>
      <svg viewBox="0 0 250 34" fill="none" aria-hidden="true">
        <path d="M6 30 Q125 -18 244 30" stroke="#e8b54a" strokeWidth="1" />
        <path d="M6 30H244" stroke="#1418163d" strokeWidth="1" />
        {i >= 0 && <circle cx={bx} cy={by} r="5.5" fill="#e8b54a" stroke="#7a5209" />}
      </svg>
      <div className="sun__row">
        <button
          className="icon-btn"
          onClick={() => {
            if (hour === "window") setHour(hours[0]);
            setPlaying(!playing);
          }}
          aria-label={playing ? "Pause" : "Play the day"}
          title={playing ? "Pause" : "Play the day"}
        >
          {playing ? "❚❚" : "▶"}
        </button>
        <input
          type="range"
          min={0}
          max={hours.length - 1}
          step={1}
          value={i >= 0 ? i : hours.indexOf(cfg.defaultHour)}
          onChange={(e) => {
            setPlaying(false);
            setHour(hours[Number(e.target.value)]);
          }}
          aria-label="Hour of the day"
          aria-valuetext={i >= 0 ? formatHour(hours[i]) : "afternoon average"}
          className={hour === "window" ? "is-off" : ""}
        />
      </div>
      <label className="check">
        <input
          type="checkbox"
          checked={hour === "window"}
          onChange={(e) => {
            setPlaying(false);
            setHour(e.target.checked ? "window" : cfg.defaultHour);
          }}
        />
        Average over {formatHour(win.from).replace(":00", "")} to {formatHour(win.to).replace(":00", "")}
      </label>
    </section>
  );
}
