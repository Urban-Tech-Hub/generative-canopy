// App state. The *applied* scenario is what the map and results show; the sliders edit a
// *draft* that is applied with "Place trees" (district and strategy apply at once).

import { create } from "zustand";
import type { Progress } from "../lib/api";
import { canonicalJson, normalize } from "../lib/scenario";
import type { AppConfig, DistrictData, ResultArrays, ScenarioInput, Summary } from "../lib/types";
import { type Compare, decode, encode, type Hour, type Mode, type UrlState, type ViewKind } from "./url";

export type RunState =
  | { kind: "idle" }
  | { kind: "working"; progress: Progress }
  | { kind: "ready" }
  | { kind: "error"; message: string };

interface Store {
  cfg: AppConfig | null;
  scenario: ScenarioInput | null;
  draft: { weights: Record<string, number>; target: number } | null;
  hour: Hour;
  mode: Mode;
  compare: Compare;
  view: ViewKind;
  camera: string | null; // "lon,lat,zoom,bearing,pitch", kept in the URL
  playing: boolean;
  aboutOpen: boolean;

  district: DistrictData | null;
  districtError: string | null;
  summary: Summary | null;
  arrays: ResultArrays | null;
  run: RunState;

  init(cfg: AppConfig, hash: string): void;
  setDistrict(id: string): void;
  setStrategy(id: string): void;
  setWeight(id: string, v: number): void;
  setTarget(pct: number): void;
  applyDraft(): void;
  resetDraft(): void;
  setHour(h: Hour): void;
  setMode(m: Mode): void;
  setCompare(c: Compare): void;
  setView(v: ViewKind): void;
  setCamera(c: string | null): void;
  setPlaying(p: boolean): void;
  setAboutOpen(o: boolean): void;
  setDistrictData(d: DistrictData | null, err?: string): void;
  setResult(summary: Summary | null, arrays: ResultArrays | null): void;
  setRun(r: RunState): void;
}

export const useStore = create<Store>((set, get) => ({
  cfg: null,
  scenario: null,
  draft: null,
  hour: 16,
  mode: "shade",
  compare: "after",
  view: "3d",
  camera: null,
  playing: false,
  aboutOpen: false,
  district: null,
  districtError: null,
  summary: null,
  arrays: null,
  run: { kind: "idle" },

  init(cfg, hash) {
    const s = decode(hash, cfg);
    set({ cfg, ...fromUrl(s) });
  },
  setDistrict(id) {
    const { cfg, scenario, draft } = get();
    if (!cfg || !scenario || id === scenario.district) return;
    // each district starts at its own canopy target; the priority sliders carry over
    const target = cfg.districts.find((d) => d.id === id)!.target.pct;
    const next = { ...scenario, district: id, weights: draft?.weights ?? scenario.weights, target };
    set({ scenario: next, draft: { weights: next.weights, target }, district: null, summary: null, arrays: null, camera: null });
  },
  setStrategy(id) {
    const { scenario, draft } = get();
    if (!scenario) return;
    // a strategy change also applies whatever the sliders say
    set({ scenario: { ...scenario, strategy: id, ...(draft ?? {}) } });
  },
  setWeight(id, v) {
    const d = get().draft;
    if (d) set({ draft: { ...d, weights: { ...d.weights, [id]: v } } });
  },
  setTarget(pct) {
    const d = get().draft;
    if (d) set({ draft: { ...d, target: pct } });
  },
  applyDraft() {
    const { scenario, draft } = get();
    if (scenario && draft) set({ scenario: { ...scenario, ...draft } });
  },
  resetDraft() {
    const s = get().scenario;
    if (s) set({ draft: { weights: s.weights, target: s.target } });
  },
  setHour: (hour) => set({ hour }),
  setMode: (mode) => set({ mode }),
  setCompare: (compare) => set({ compare }),
  setView: (view) => set({ view }),
  setCamera: (camera) => set({ camera }),
  setPlaying: (playing) => set({ playing }),
  setAboutOpen: (aboutOpen) => set({ aboutOpen }),
  setDistrictData: (district, err) => set({ district, districtError: err ?? null }),
  setResult: (summary, arrays) => set({ summary, arrays }),
  setRun: (run) => set({ run }),
}));

function fromUrl(s: UrlState) {
  return {
    scenario: s.scenario,
    draft: { weights: s.scenario.weights, target: s.scenario.target },
    hour: s.hour,
    mode: s.mode,
    compare: s.compare,
    view: s.view,
    camera: s.camera,
  };
}

/** True when the sliders differ from what the map shows (after quantization). */
export function draftDirty(cfg: AppConfig, scenario: ScenarioInput, draft: { weights: Record<string, number>; target: number }): boolean {
  try {
    return canonicalJson(normalize(scenario, cfg)) !== canonicalJson(normalize({ ...scenario, ...draft }, cfg));
  } catch {
    return true;
  }
}

/** Keep the URL hash in step with the view, without adding history entries. */
export function syncUrl(): () => void {
  return useStore.subscribe((st) => {
    if (!st.cfg || !st.scenario) return;
    const h = encode({ scenario: st.scenario, hour: st.hour, mode: st.mode, compare: st.compare, view: st.view, camera: st.camera }, st.cfg);
    if (h !== window.location.hash) history.replaceState(null, "", h);
  });
}

/** Follow hand-edited or pasted URLs. */
export function listenToUrl(): () => void {
  const on = () => {
    const { cfg } = useStore.getState();
    if (!cfg) return;
    const s = decode(window.location.hash, cfg);
    const cur = useStore.getState();
    if (cur.scenario?.district !== s.scenario.district) useStore.setState({ district: null, summary: null, arrays: null });
    window.dispatchEvent(new CustomEvent("canopy:camera", { detail: s.camera }));
    useStore.setState(fromUrl(s));
  };
  window.addEventListener("hashchange", on);
  return () => window.removeEventListener("hashchange", on);
}
