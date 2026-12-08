// The title card and one headline for the step that is showing (mock-up steps 02-05).
// Everything else a reader may want is in About the data.

import type { ReactNode } from "react";
import { coolerPhrase, int, pct, pct0 } from "../lib/format";
import { noTreesNote, priorityCase, whoWords } from "../lib/headlines";
import { formatHour } from "../lib/sun";
import type { AppConfig, Summary } from "../lib/types";
import { useResultStatus, useStore } from "../state/store";
import type { Mode } from "../state/url";

export function TitlePanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const status = useResultStatus();
  const d = cfg.districts.find((x) => x.id === scenario.district)!;
  const st = cfg.strategies.find((x) => x.id === scenario.strategy)!;
  const s = status.kind === "ready" ? status.results.summary : null;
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
      {status.kind === "loading" && (
        <p className="title__plan muted" role="status">
          Loading…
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
function nearPriorities(s: Summary, on: Set<string>): { area: number; today: number; after: number } {
  let area = 0, today = 0, after = 0;
  for (const n of s.shade.nearPriority) {
    if (!on.has(n.id) || n.today === null || n.after === null) continue;
    area += n.sidewalkM2;
    today += n.today * n.sidewalkM2;
    after += n.after * n.sidewalkM2;
  }
  return area > 0 ? { area, today: today / area, after: after / area } : { area: 0, today: 0, after: 0 };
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
  const noTrees = noTreesNote(s);
  if (mode === "priorities") {
    const on = new Set(Object.entries(s.scenario.priorities).filter(([, v]) => v > 0).map(([k]) => k));
    const near = nearPriorities(s, on);
    const which = priorityCase(on.size > 0, near.area);
    if (which === "none-on") return { label: "Priorities", value: "None switched on", note: "Trees go where they add the most sidewalk shade." };
    if (which === "none-near") {
      return { label: "Priorities", value: "None nearby", note: "No sidewalk in this district is near the priorities switched on." };
    }
    const label = `Sidewalk in shade near your priorities, ${s.shade.window}`;
    if (noTrees) return { label, value: pct(near.today), note: noTrees };
    return { label, value: arrow(pct(near.today), pct(near.after)) };
  }
  if (mode === "shade") {
    const i = Math.max(0, s.shade.hours.indexOf(hour));
    const label = `Sidewalk in shade at ${formatHour(s.shade.hours[i])}`;
    if (noTrees) return { label, value: pct(s.shade.todayByHour[i]), note: noTrees };
    return { label, value: arrow(pct(s.shade.todayByHour[i]), pct(s.shade.afterByHour[i])) };
  }
  if (mode === "heat") {
    const label = "Felt temperature on a hot July afternoon";
    if (noTrees) return { label, value: "No new trees", note: noTrees };
    return {
      label,
      value: coolerPhrase(s.heat.newShadeChangeC, cfg.heatDisplay.aboutTheSameC),
      note: "Where new shade falls on sidewalks.",
    };
  }
  if (noTrees) return { label: "Who would plant", value: "No new trees", note: noTrees };
  const w = whoWords(s.whoGroups.publicShare);
  return { label: "Who would plant", value: w.value, note: w.note };
}

export function HeadlinePanel() {
  const cfg = useStore((s) => s.cfg)!;
  const mode = useStore((s) => s.mode);
  const hour = useStore((s) => s.hour);
  const status = useResultStatus();
  const setAboutOpen = useStore.getState().setAboutOpen;

  if (status.kind !== "ready") {
    const error = status.kind === "error";
    return (
      <section className="panel panel--headline" aria-busy={!error}>
        <p className={error ? "status status--error" : "muted"} role={error ? "alert" : "status"}>
          {error ? status.message : "Loading…"}
        </p>
      </section>
    );
  }
  const h = headline(cfg, status.results.summary, mode, hour);
  return (
    <section className="panel panel--headline" aria-label="What the strategy changes" aria-live="polite">
      <p className="label">{h.label}</p>
      <p className="hl">{h.value}</p>
      {h.note && <p className="hl__note">{h.note}</p>}
      <p className="assume">
        {cfg.assumptions.short}{" "}
        <button className="linkish" onClick={() => setAboutOpen(true)}>
          Details and sources
        </button>
      </p>
    </section>
  );
}
