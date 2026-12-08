// App state. Every control applies at once: each setting is a stored result, so there is
// nothing to queue or confirm.

import { create } from "zustand";
import type { AppConfig, DistrictData, ResultArrays, ScenarioInput, Summary, View } from "../lib/types";
import { decode, encode, type Mode, type UrlState } from "./url";

export type RunState = { kind: "loading" } | { kind: "ready" } | { kind: "error"; message: string };

interface Store {
  cfg: AppConfig | null;
  scenario: ScenarioInput | null;
  hour: number;
  mode: Mode;
  view: View;
  camera: string | null; // "lon,lat,zoom,bearing,pitch", kept in the URL
  aboutOpen: boolean;

  district: DistrictData | null;
  districtError: string | null;
  summary: Summary | null;
  arrays: ResultArrays | null;
  run: RunState;

  init(cfg: AppConfig, hash: string): void;
  setDistrict(id: string): void;
  setStrategy(id: string): void;
  setLevel(id: string): void;
  setPriority(id: string, position: number): void;
  setHour(h: number): void;
  setMode(m: Mode): void;
  setView(v: View): void;
  setCamera(c: string | null): void;
  setAboutOpen(o: boolean): void;
  setDistrictData(d: DistrictData | null, err?: string): void;
  setResult(summary: Summary | null, arrays: ResultArrays | null): void;
  setRun(r: RunState): void;
}

export const useStore = create<Store>((set, get) => ({
  cfg: null,
  scenario: null,
  hour: 16,
  mode: "shade",
  view: "planted",
  camera: null,
  aboutOpen: false,
  district: null,
  districtError: null,
  summary: null,
  arrays: null,
  run: { kind: "loading" },

  init(cfg, hash) {
    set({ cfg, ...fromUrl(decode(hash, cfg)) });
  },
  setDistrict(id) {
    const { scenario } = get();
    if (!scenario || id === scenario.district) return;
    // strategy, level and priorities carry over to the new district
    set({ scenario: { ...scenario, district: id }, district: null, summary: null, arrays: null, camera: null });
  },
  setStrategy(id) {
    const { scenario } = get();
    if (scenario) set({ scenario: { ...scenario, strategy: id } });
  },
  setLevel(id) {
    const { scenario } = get();
    if (scenario) set({ scenario: { ...scenario, level: id } });
  },
  setPriority(id, position) {
    const { scenario } = get();
    if (scenario) set({ scenario: { ...scenario, priorities: { ...scenario.priorities, [id]: position } } });
  },
  setHour: (hour) => set({ hour }),
  setMode: (mode) => set({ mode }),
  setView: (view) => set({ view }),
  setCamera: (camera) => set({ camera }),
  setAboutOpen: (aboutOpen) => set({ aboutOpen }),
  setDistrictData: (district, err) => set({ district, districtError: err ?? null }),
  setResult: (summary, arrays) => set({ summary, arrays }),
  setRun: (run) => set({ run }),
}));

function fromUrl(s: UrlState) {
  return { scenario: s.scenario, hour: s.hour, mode: s.mode, view: s.view, camera: s.camera };
}

/** Keep the URL hash in step with the view, without adding history entries. */
export function syncUrl(): () => void {
  return useStore.subscribe((st) => {
    if (!st.cfg || !st.scenario) return;
    const h = encode({ scenario: st.scenario, hour: st.hour, mode: st.mode, view: st.view, camera: st.camera }, st.cfg);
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
