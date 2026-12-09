// The view lives in the URL hash so any plan can be shared as a link, e.g.
//   #d=202&s=street.public&h=16&m=shade&c=planted&cam=-73.8885,40.8124,16.2,-24,52
// s lists the switches that are on (street, public, private), or "none"; cam is
// lon,lat,zoom,bearing,pitch. Bad values fall back to defaults; old links with one of the retired
// cumulative strategies (s=goal), slider positions (p) or a planting level (l) open on the defaults.

import { defaultStrategies } from "../lib/scenario";
import type { AppConfig, ScenarioInput, View } from "../lib/types";

export type Mode = "priorities" | "shade" | "heat" | "who";

export interface UrlState {
  scenario: ScenarioInput;
  hour: number;
  mode: Mode;
  view: View;
  camera: string | null;
}

const CAMERA = /^-?\d+(\.\d+)?(,-?\d+(\.\d+)?){4}$/;

const MODES: Mode[] = ["priorities", "shade", "heat", "who"];
const VIEWS: View[] = ["today", "planted", "change"];

export function defaults(cfg: AppConfig, district?: string): UrlState {
  const d = cfg.districts.find((x) => x.id === district) ?? cfg.districts[0];
  return {
    scenario: {
      district: d.id,
      strategies: defaultStrategies(cfg),
    },
    hour: cfg.defaultHour,
    mode: "shade",
    view: VIEWS.includes(cfg.defaultView) ? cfg.defaultView : "planted",
    camera: null,
  };
}

export function encode(s: UrlState, cfg: AppConfig): string {
  const p = new URLSearchParams();
  p.set("d", s.scenario.district);
  p.set("s", cfg.strategies.filter((t) => s.scenario.strategies[t.id]).map((t) => t.id).join(".") || "none");
  p.set("h", String(s.hour));
  p.set("m", s.mode);
  p.set("c", s.view);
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
  const c = p.get("c") as View | null;
  if (c && VIEWS.includes(c)) out.view = c;
  const cam = p.get("cam");
  if (cam && CAMERA.test(cam)) out.camera = cam;
  return out;
}
