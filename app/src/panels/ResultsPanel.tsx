// The title card and one headline for the step that is showing (mock-up steps 02-05).
// Everything else a reader may want is in About the data.

import type { ReactNode } from "react";
import { coolerPhrase, int, inTen, pct, pct0 } from "../lib/format";
import { formatHour } from "../lib/sun";
import type { AppConfig, Summary } from "../lib/types";
import { useStore } from "../state/store";
import type { Mode } from "../state/url";

export function TitlePanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const summary = useStore((s) => s.summary);
  const d = cfg.districts.find((x) => x.id === scenario.district)!;
  const st = cfg.strategies.find((x) => x.id === scenario.strategy)!;
  const s = summary && summary.district.id === scenario.district ? summary : null;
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
      {s && (
        <p className="title__plan">
          <b>{int(s.trees.new)}</b> new trees
          <br />
          Canopy {pct0(s.canopy.todayPct)} → <b className="canopy">{pct0(s.canopy.afterPct)}</b>
          {s.level.id !== "full" && !s.level.goalReached && <span> (short of the {pct0(s.level.goalPct)} goal)</span>}
        </p>
      )}
    </header>
  );
}

interface Headline {
  label: string;
  value: ReactNode;
  note?: string;
}

/** Average shade over the afternoon near the priorities switched on, weighted by sidewalk area. */
function nearPriorities(s: Summary, on: Set<string>): { today: number; after: number } | null {
  let area = 0, today = 0, after = 0;
  for (const n of s.shade.nearPriority) {
    if (!on.has(n.id) || n.today === null || n.after === null) continue;
    area += n.sidewalkM2;
    today += n.today * n.sidewalkM2;
    after += n.after * n.sidewalkM2;
  }
  return area > 0 ? { today: today / area, after: after / area } : null;
}

function headline(cfg: AppConfig, s: Summary, mode: Mode, hour: number): Headline {
  const arrow = (a: string, b: string) =>
    a === b ? (
      <>
        <span>{b}</span>
        <span className="hl__today">no change</span>
      </>
    ) : (
      <>
        <span className="hl__today">{a}</span>
        <span className="hl__arrow" aria-hidden="true">→</span>
        <span>{b}</span>
      </>
    );
  if (mode === "priorities") {
    const on = new Set(Object.entries(s.scenario.priorities).filter(([, v]) => v > 0).map(([k]) => k));
    const near = nearPriorities(s, on);
    if (!near) return { label: "Priorities", value: "None switched on", note: "Trees go where they add the most sidewalk shade." };
    return { label: `Sidewalk in shade near your priorities, ${s.shade.window}`, value: arrow(pct(near.today), pct(near.after)) };
  }
  if (mode === "shade") {
    const i = Math.max(0, s.shade.hours.indexOf(hour));
    return { label: `Sidewalk in shade at ${formatHour(s.shade.hours[i])}`, value: arrow(pct(s.shade.todayByHour[i]), pct(s.shade.afterByHour[i])) };
  }
  if (mode === "heat") {
    return {
      label: "Felt temperature on a hot July afternoon",
      value: coolerPhrase(s.heat.newShadeChangeC, cfg.heatDisplay.aboutTheSameC),
      note: "Where new shade falls on sidewalks.",
    };
  }
  const share = s.whoGroups.publicShare;
  const some = inTen(share);
  return {
    label: "Who would plant",
    value: share <= 0 ? "No new trees" : `${some} new trees`,
    note:
      share <= 0
        ? "are on streets or public land. All need private owners."
        : share >= 1
          ? "are on streets and public land."
          : "are on streets and public land. The rest need private owners.",
  };
}

export function HeadlinePanel() {
  const cfg = useStore((s) => s.cfg)!;
  const summary = useStore((s) => s.summary);
  const mode = useStore((s) => s.mode);
  const hour = useStore((s) => s.hour);
  const run = useStore((s) => s.run);
  const scenario = useStore((s) => s.scenario)!;
  const setAboutOpen = useStore.getState().setAboutOpen;

  if (!summary || summary.district.id !== scenario.district) {
    return (
      <section className="panel panel--headline" aria-busy={run.kind === "loading"}>
        <p className={run.kind === "error" ? "status status--error" : "muted"} role={run.kind === "error" ? "alert" : "status"}>
          {run.kind === "error" ? run.message : "Loading…"}
        </p>
      </section>
    );
  }
  const h = headline(cfg, summary, mode, hour);
  return (
    <section className="panel panel--headline" aria-label="What the strategy changes" aria-live="polite">
      <p className="label">{h.label}</p>
      <p className="hl">{h.value}</p>
      {h.note && <p className="hl__note">{h.note}</p>}
      {run.kind === "error" && <p className="status status--error" role="alert">{run.message}</p>}
      <p className="assume">
        {cfg.assumptions.short}{" "}
        <button className="linkish" onClick={() => setAboutOpen(true)}>
          Details and sources
        </button>
      </p>
    </section>
  );
}
