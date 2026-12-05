// The view lives in the URL hash so any plan can be shared as a link, e.g.
//   #d=202&s=people-wait&t=30&w=80.60.65.45.50.40.55&h=16&m=shade&c=after&v=3d&cam=-73.8885,40.8124,16.2,-24,52
// Weights are listed in config order; cam is lon,lat,zoom,bearing,pitch. Bad values fall back
// to defaults.

import type { AppConfig, ScenarioInput } from "../lib/types";

export type Mode = "priorities" | "shade" | "heat" | "who";
export type Compare = "today" | "after";
export type ViewKind = "3d" | "plan";
export type Hour = number | "window";

export interface UrlState {
  scenario: ScenarioInput;
  hour: Hour;
  mode: Mode;
  compare: Compare;
  view: ViewKind;
  camera: string | null;
}

const CAMERA = /^-?\d+(\.\d+)?(,-?\d+(\.\d+)?){4}$/;

const MODES: Mode[] = ["priorities", "shade", "heat", "who"];

export function defaults(cfg: AppConfig, district?: string): UrlState {
  const d = cfg.districts.find((x) => x.id === district) ?? cfg.districts[0];
  return {
    scenario: {
      district: d.id,
      strategy: cfg.defaultStrategy,
      weights: Object.fromEntries(cfg.priorityTypes.map((p) => [p.id, p.defaultWeight])),
      target: d.target.pct,
    },
    hour: cfg.defaultHour,
    mode: "shade",
    compare: "after",
    view: "3d",
    camera: null,
  };
}

export function encode(s: UrlState, cfg: AppConfig): string {
  const p = new URLSearchParams();
  p.set("d", s.scenario.district);
  p.set("s", s.scenario.strategy);
  p.set("t", String(s.scenario.target));
  p.set("w", cfg.priorityTypes.map((t) => Math.round(s.scenario.weights[t.id] ?? 0)).join("."));
  p.set("h", s.hour === "window" ? "pm" : String(s.hour));
  p.set("m", s.mode);
  p.set("c", s.compare);
  p.set("v", s.view);
  if (s.camera) p.set("cam", s.camera);
  return "#" + p.toString();
}

export function decode(hash: string, cfg: AppConfig): UrlState {
  const p = new URLSearchParams(hash.replace(/^#/, ""));
  const out = defaults(cfg, p.get("d") ?? undefined);
  const sc = out.scenario;
  const s = p.get("s");
  if (s && cfg.strategies.some((x) => x.id === s)) sc.strategy = s;
  const t = Number(p.get("t"));
  if (p.has("t") && Number.isFinite(t) && t >= 0 && t <= 100) sc.target = t;
  const w = p.get("w")?.split(".");
  if (w && w.length === cfg.priorityTypes.length) {
    cfg.priorityTypes.forEach((pt, i) => {
      const v = Number(w[i]);
      if (Number.isFinite(v)) sc.weights[pt.id] = Math.min(100, Math.max(0, v));
    });
  }
  const h = p.get("h");
  if (h === "pm") out.hour = "window";
  else if (h && cfg.hours.includes(Number(h))) out.hour = Number(h);
  const m = p.get("m") as Mode | null;
  if (m && MODES.includes(m)) out.mode = m;
  const c = p.get("c");
  if (c === "today" || c === "after") out.compare = c;
  const v = p.get("v");
  if (v === "3d" || v === "plan") out.view = v;
  const cam = p.get("cam");
  if (cam && CAMERA.test(cam)) out.camera = cam;
  return out;
}
