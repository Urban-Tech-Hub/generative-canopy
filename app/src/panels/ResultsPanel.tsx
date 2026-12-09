// The title card and one headline for the step that is showing (mock-up steps 02-05).
// Everything else a reader may want is in About the data.

import type { ReactNode } from "react";
import { coolerPhrase, int, pct, pct0 } from "../lib/format";
import { allOfThem, canopyAfter, goalLine, noTreesNote, privateLine, whoWords } from "../lib/headlines";
import { switchedOn } from "../lib/scenario";
import { formatHour } from "../lib/sun";
import type { AppConfig, Summary } from "../lib/types";
import { useResultStatus, useStore } from "../state/store";
import type { Mode } from "../state/url";
import { ViewStats } from "./ViewStats";

/**
 * The yardstick: canopy today, what this combination adds, how far every switch together would
 * go, and the citywide goal as a mark on the same scale.
 */
function Yardstick({ s }: { s: Summary }) {
  const top = Math.max(40, Math.ceil((Math.max(s.canopy.allPct, s.goal.pct) + 2) / 5) * 5);
  const at = (p: number) => `${Math.min(100, (p / top) * 100)}%`;
  const label = `Canopy ${pct0(s.canopy.todayPct)} today, ${canopyAfter(s)} planted, ${pct0(s.canopy.allPct)} with ${allOfThem(Object.keys(s.parts.switches).length).toLowerCase()}; the citywide goal is ${pct0(s.goal.pct)}.`;
  return (
    <div className="yard" role="img" aria-label={label}>
      <div className="yard__bar">
        <i className="yard__all" style={{ width: at(s.canopy.allPct) }} />
        <i className="yard__after" style={{ width: at(s.canopy.afterPct) }} />
        <i className="yard__today" style={{ width: at(s.canopy.todayPct) }} />
        <i className="yard__goal" style={{ left: at(s.goal.pct) }} />
      </div>
      <div className="yard__scale" aria-hidden="true">
        <span>0</span>
        <span className="yard__goal-label" style={{ left: at(s.goal.pct) }}>{pct0(s.goal.pct)} goal</span>
      </div>
    </div>
  );
}

export function TitlePanel() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const status = useResultStatus();
  const d = cfg.districts.find((x) => x.id === scenario.district)!;
  const on = switchedOn(cfg.strategies, scenario.strategies);
  const s = status.kind === "ready" ? status.results.summary : null;
  const extra = s ? privateLine(s) : null;
  return (
    <header className="panel panel--title">
      <h1>
        Generative <span>Canopy</span>
      </h1>
      <p className="label">Planting on</p>
      <strong className="title__on">{on.length ? on.map((x) => x.label).join(" + ") : "Nothing: the district today"}</strong>
      <p className="title__district">
        {d.name}
        <br />
        <span>{d.neighborhoods}</span>
      </p>
      {s && (
        <div className="title__plan">
          <p>
            <b>{int(s.trees.new)}</b> new trees
            <br />
            Canopy {pct0(s.canopy.todayPct)} → <b className="canopy">{canopyAfter(s)}</b>
          </p>
          <Yardstick s={s} />
          <p className="title__goal">
            {goalLine(s)}
            {extra && (
              <>
                <br />
                {extra}
              </>
            )}
          </p>
        </div>
      )}
      {status.kind === "loading" && (
        <p className="title__plan muted" role="status">
          Loading…
        </p>
      )}
      {status.kind === "ready" && <ViewStats summary={status.results.summary} arrays={status.results.arrays} />}
    </header>
  );
}

interface Headline {
  label: string;
  value: ReactNode;
  note?: string;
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
    // The same priorities for everyone: sidewalk near any priority place, all of them together.
    const near = s.shade.nearAnyPriority;
    if (near.sidewalkM2 <= 0 || near.today === null || near.after === null) {
      return { label: "Priorities", value: "None nearby", note: "No sidewalk in this district is near a priority place." };
    }
    const label = `Sidewalk in shade near priority places, ${s.shade.window}`;
    if (noTrees) return { label, value: pct(near.today), note: noTrees };
    return { label, value: arrow(pct(near.today), pct(near.after)), note: "Homes, schools and care, bus stops and busy sidewalks." };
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
  const w = whoWords(s.whoGroups.publicShare, s.trees.byTier, s.trees.new);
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
    <section className="panel panel--headline" aria-label="What this planting changes" aria-live="polite">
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
