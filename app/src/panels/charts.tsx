// Small panel charts. Colors come from the landing page; identity never rests on color
// alone (each series has a legend entry and a direct label, each who-plants row its name).

import { useState } from "react";
import { C } from "../lib/colors";
import { formatHour, formatHourShort } from "../lib/sun";
import { pct } from "../lib/format";
import type { WhoPlantsRow } from "../lib/types";

const TODAY = "#6f746f";

/** Share of sidewalk in shade by hour, today and with the strategy. Click an hour to show it. */
export function ShadeByHour(props: {
  hours: number[];
  today: number[];
  after: number[] | null;
  current: number | "window";
  windowHours: [number, number];
  onPick?: (h: number) => void;
}) {
  const { hours, today, after, current, windowHours, onPick } = props;
  const [hover, setHover] = useState<number | null>(null);
  const W = 268, H = 112, L = 30, R = 64, T = 8, B = 20;
  const x = (i: number) => L + (i * (W - L - R)) / (hours.length - 1);
  const y = (v: number) => T + (1 - v) * (H - T - B);
  const line = (vs: number[]) => vs.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const wi0 = hours.indexOf(windowHours[0]), wi1 = hours.indexOf(windowHours[1]);
  const ci = current === "window" ? -1 : hours.indexOf(current);
  const hi = hover ?? ci;
  const last = hours.length - 1;
  const labelGap = after && Math.abs(y(after[last]) - y(today[last])) < 12;

  return (
    <figure className="chart">
      <svg viewBox={`0 0 ${W} ${H}`} width="100%" role="img" aria-label="Share of sidewalk in shade by hour, today and with the strategy">
        {wi0 >= 0 && wi1 >= 0 && (
          <rect x={x(wi0)} y={T} width={x(wi1) - x(wi0)} height={H - T - B} fill={C.sun} opacity={0.1} />
        )}
        {[0, 0.5, 1].map((v) => (
          <g key={v}>
            <line x1={L} x2={W - R} y1={y(v)} y2={y(v)} stroke="#14181624" strokeWidth={1} />
            <text x={L - 5} y={y(v) + 3.5} textAnchor="end" className="tick">{pct(v)}</text>
          </g>
        ))}
        {hours.map((h, i) =>
          h % 3 === 0 ? (
            <text key={h} x={x(i)} y={H - 5} textAnchor="middle" className="tick">{formatHourShort(h)}</text>
          ) : null,
        )}
        {after && <path d={`${line(after)}L${x(last)},${y(0)}L${x(0)},${y(0)}Z`} fill={C.shaded} opacity={0.1} />}
        <path d={line(today)} fill="none" stroke={TODAY} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />
        {after && <path d={line(after)} fill="none" stroke={C.shaded} strokeWidth={2} strokeLinejoin="round" strokeLinecap="round" />}
        <text x={x(last) + 6} y={y(today[last]) + (labelGap ? 9 : 3.5)} className="dlabel">Today</text>
        {after && <text x={x(last) + 6} y={y(after[last]) - (labelGap ? 3 : -3.5)} className="dlabel">Strategy</text>}
        {hi >= 0 && (
          <g>
            <line x1={x(hi)} x2={x(hi)} y1={T} y2={H - B} stroke="#14181666" strokeWidth={1} />
            <circle cx={x(hi)} cy={y(today[hi])} r={4} fill={TODAY} stroke="#fbfcfb" strokeWidth={2} />
            {after && <circle cx={x(hi)} cy={y(after[hi])} r={4} fill={C.shaded} stroke="#fbfcfb" strokeWidth={2} />}
          </g>
        )}
        {hours.map((h, i) => (
          <rect
            key={h}
            x={x(i) - (W - L - R) / (hours.length - 1) / 2}
            y={T}
            width={(W - L - R) / (hours.length - 1)}
            height={H - T - B}
            fill="transparent"
            style={{ cursor: onPick ? "pointer" : "default" }}
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
            onClick={() => onPick?.(h)}
          >
            <title>
              {`${formatHour(h)}: ${pct(today[i])} in shade today${after ? `, ${pct(after[i])} with the strategy` : ""}`}
            </title>
          </rect>
        ))}
      </svg>
      <figcaption className="chart__legend">
        <span><i style={{ background: TODAY }} />Today</span>
        {after && <span><i style={{ background: C.shaded }} />With the strategy</span>}
        <span><i style={{ background: C.sun, opacity: 0.35 }} />1–6 PM</span>
      </figcaption>
    </figure>
  );
}

/** Trees by who controls the land: one row each, name and count always shown. */
export function WhoPlantsBars({ rows, showOwners }: { rows: WhoPlantsRow[]; showOwners: boolean }) {
  const max = Math.max(...rows.map((r) => r.share), 0.0001);
  return (
    <ul className="who">
      {rows.filter((r) => r.trees > 0).map((r) => (
        <li key={r.id}>
          <div className="who__head">
            <i style={{ background: r.color }} />
            <b>{r.label}</b>
            <span className="who__n">{r.trees.toLocaleString("en-US")}</span>
          </div>
          <div className="who__bar" title={`${pct(r.share)} of new trees`}>
            <span style={{ width: `${(100 * r.share) / max}%`, background: r.color }} />
            <em>{pct(r.share)}</em>
          </div>
          <p className="who__ctl">
            {r.controller}
            {r.programs.length ? ` · Programs: ${r.programs.join(", ")}` : ""}
          </p>
          {showOwners && r.owners.length > 0 && (
            <p className="who__owners">Largest: {r.owners.slice(0, 3).map((o) => `${o.name} (${o.trees})`).join("; ")}</p>
          )}
        </li>
      ))}
    </ul>
  );
}

/** Before → after pair, used for single headline numbers. */
export function BeforeAfter({ label, today, after, fmt }: { label: string; today: number; after: number | null; fmt: (x: number) => string }) {
  return (
    <div className="ba-stat">
      <span className="label">{label}</span>
      <p>
        <span className="ba-stat__today">{fmt(today)}</span>
        {after !== null && (
          <>
            <span aria-hidden="true" className="ba-stat__arrow">→</span>
            <span className="ba-stat__after">{fmt(after)}</span>
          </>
        )}
      </p>
    </div>
  );
}
