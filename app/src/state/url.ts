// The view lives in the URL hash so any plan can be shared as a link, e.g.
//   #d=202&s=goal&p=1.1.1&h=16&m=shade&c=planted&cam=-73.8885,40.8124,16.2,-24,52
// s is the canopy strategy (streets, public or goal); p lists the priority slider positions in
// config order, kept even where the strategy does not use them so they come back with "goal";
// cam is lon,lat,zoom,bearing,pitch. Bad values fall back to defaults; old links with a planting
// level (l) or a retired strategy open on the defaults.

import { defaultPriorities } from "../lib/scenario";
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
      strategy: cfg.defaultStrategy,
      priorities: defaultPriorities(cfg),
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
  p.set("s", s.scenario.strategy);
  p.set("p", cfg.priorities.map((t) => s.scenario.priorities[t.id] ?? 0).join("."));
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
  const s = p.get("s");
  if (s && cfg.strategies.some((x) => x.id === s)) sc.strategy = s;
  const pos = p.get("p")?.split(".");
  if (pos && pos.length === cfg.priorities.length && pos.every((v) => /^\d$/.test(v) && Number(v) < cfg.priorityPositions.length)) {
    cfg.priorities.forEach((pr, i) => (sc.priorities[pr.id] = Number(pos[i])));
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
