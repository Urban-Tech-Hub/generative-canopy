// The view lives in the URL hash so any plan can be shared as a link, e.g.
//   #d=202&s=street.public&h=16&m=shade&cam=-73.8885,40.8124,16.2,-24,52
// s lists the switches that are on (street, public, private, paved), or "none"; cam is
// lon,lat,zoom,bearing,pitch. Bad values fall back to defaults; old links with one of the retired
// cumulative strategies (s=goal), slider positions (p) or a planting level (l) open on the defaults.
// Each view shows one picture (bestView), so the retired Today / Planted / Change parameter (c) is
// ignored. With no district in the hash the tool opens empty: the citywide map, no district chosen,
// no switches on (`chosen` false), and writes no hash until a district is picked.

import { defaultStrategies } from "../lib/scenario";
import type { AppConfig, ScenarioInput, View } from "../lib/types";

export type Mode = "canopy" | "priorities" | "shade" | "heat" | "who" | "cost";

/** True for the two topics whose map colors new trees by the kind of land they stand on. */
export const byLand = (mode: Mode | "base") => mode === "who" || mode === "cost";

export interface UrlState {
  chosen: boolean; // a district has been picked (from the hash, or on screen)
  scenario: ScenarioInput;
  hour: number;
  mode: Mode;
  camera: string | null;
}

/**
 * The picture each view exists for: Tree cover, Priorities and Who would plant show the planted
 * district (the trees alone, colored by where to start, or by who would plant); Shade and Heat show what changes.
 * Holding "see today" shows the district today in any view.
 */
export function bestView(mode: Mode, peekToday = false): View {
  if (peekToday) return "today";
  return mode === "shade" || mode === "heat" ? "change" : "planted";
}

const CAMERA = /^-?\d+(\.\d+)?(,-?\d+(\.\d+)?){4}$/;

const MODES: Mode[] = ["canopy", "priorities", "shade", "heat", "who", "cost"];

export function defaults(cfg: AppConfig, district?: string): UrlState {
  const d = cfg.districts.find((x) => x.id === district) ?? cfg.districts[0];
  return {
    chosen: cfg.districts.some((x) => x.id === district),
    scenario: {
      district: d.id,
      strategies: defaultStrategies(cfg),
    },
    hour: cfg.defaultHour,
    mode: "canopy",
    camera: null,
  };
}

export function encode(s: UrlState, cfg: AppConfig): string {
  if (!s.chosen) return "";
  const p = new URLSearchParams();
  p.set("d", s.scenario.district);
  p.set("s", cfg.strategies.filter((t) => s.scenario.strategies[t.id]).map((t) => t.id).join(".") || "none");
  p.set("h", String(s.hour));
  p.set("m", s.mode);
  if (s.camera) p.set("cam", s.camera);
  return "#" + p.toString();
}

export function decode(hash: string, cfg: AppConfig): UrlState {
  const p = new URLSearchParams(hash.replace(/^#/, ""));
  const out = defaults(cfg, p.get("d") ?? undefined);
  const sc = out.scenario;
  const on = p.get("s")?.split(".");
  const ids = cfg.strategies.map((x) => x.id);
  if (on && (p.get("s") === "none" || (on.every((id) => ids.includes(id)) && new Set(on).size === on.length))) {
    for (const id of ids) sc.strategies[id] = on.includes(id) ? 1 : 0;
  }
  const h = Number(p.get("h"));
  if (p.has("h") && cfg.hours.includes(h)) out.hour = h;
  const m = p.get("m") as Mode | null;
  if (m && MODES.includes(m)) out.mode = m;
  const cam = p.get("cam");
  if (cam && CAMERA.test(cam)) out.camera = cam;
  return out;
}
