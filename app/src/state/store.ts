// App state. Every control applies at once: each setting is a stored result, so there is
// nothing to queue or confirm.

import { create } from "zustand";
import { useShallow } from "zustand/react/shallow";
import type { AppConfig, DistrictData, ResultArrays, ScenarioInput, Summary, View } from "../lib/types";
import type { Quad } from "../lib/viewstats";
import { bestView, decode, encode, type Mode, type UrlState } from "./url";

/** The state of reading one setting's results; `key` names the setting it is about. */
export type RunState = { kind: "loading"; key: string | null } | { kind: "ready"; key: string } | { kind: "error"; key: string; message: string };

/** A setting as one string: the district and the switches that are on, in a fixed order. */
export function settingKey(sc: ScenarioInput): string {
  const on = Object.keys(sc.strategies)
    .filter((k) => sc.strategies[k])
    .sort()
    .join("+");
  return `${sc.district}|${on}`;
}

export interface Results {
  summary: Summary;
  arrays: ResultArrays;
}

type ResultFields = Pick<Store, "scenario" | "summary" | "arrays" | "resultKey" | "run">;

/**
 * The results for the setting on screen, or null while they load or after they failed. This is
 * the only way panels and the map should read `summary` and `arrays`: the store keeps the last
 * setting's results until the next ones arrive, and those must never pass for the new setting's.
 */
export function currentResults(s: ResultFields): Results | null {
  if (!s.scenario || !s.summary || !s.arrays || s.resultKey === null) return null;
  return s.resultKey === settingKey(s.scenario) ? { summary: s.summary, arrays: s.arrays } : null;
}

/**
 * The previous setting's results while the current one is still loading, in the same district,
 * so the map can keep its planted trees instead of flashing empty. Null once the read failed.
 */
export function placeholderResults(s: ResultFields): Results | null {
  const cur = currentResults(s);
  if (cur) return cur;
  if (!s.scenario || !s.summary || !s.arrays) return null;
  if (resultStatus(s).kind !== "loading") return null;
  return s.summary.district.id === s.scenario.district ? { summary: s.summary, arrays: s.arrays } : null;
}

export type ResultStatus = { kind: "loading" } | { kind: "ready"; results: Results } | { kind: "error"; message: string };

/** Ready, loading or failed, for the setting on screen (never for an earlier one). */
export function resultStatus(s: ResultFields): ResultStatus {
  const results = currentResults(s);
  if (results) return { kind: "ready", results };
  const key = s.scenario ? settingKey(s.scenario) : null;
  if (s.run.kind === "error" && s.run.key === key) return { kind: "error", message: s.run.message };
  return { kind: "loading" };
}

interface Store {
  cfg: AppConfig | null;
  chosen: boolean; // a district has been picked; until then the map shows the citywide overview
  scenario: ScenarioInput | null;
  hour: number;
  mode: Mode;
  peekToday: boolean; // "see today" held (or tapped on); not in the URL
  detailOpen: boolean; // the Detailed outcomes panel
  detailSection: Mode | null; // the topic whose part of Detailed outcomes to scroll to
  scope: "district" | "view"; // the results panel's figures: whole district or the map view; not in the URL
  sheet: "choices" | "results"; // on a phone, the one panel shown under the map; not in the URL
  camera: string | null; // "lon,lat,zoom,bearing,pitch", kept in the URL
  viewQuad: Quad | null; // the map view on the ground, meters from the district origin; not in the URL
  aboutOpen: boolean;

  district: DistrictData | null;
  districtError: string | null;
  summary: Summary | null; // read through currentResults(), never directly
  arrays: ResultArrays | null;
  resultKey: string | null; // settingKey() of the setting summary and arrays belong to
  run: RunState;

  init(cfg: AppConfig, hash: string): void;
  setDistrict(id: string): void;
  toggleStrategy(id: string): void;
  setHour(h: number): void;
  setMode(m: Mode): void;
  setPeekToday(p: boolean): void;
  setDetailOpen(o: boolean, section?: Mode): void;
  setScope(s: "district" | "view"): void;
  setSheet(s: "choices" | "results"): void;
  clearChoices(): void;
  setCamera(c: string | null): void;
  setViewQuad(q: Quad | null): void;
  setAboutOpen(o: boolean): void;
  setDistrictData(d: DistrictData | null, err?: string): void;
  setResult(key: string, summary: Summary, arrays: ResultArrays): void;
  setRun(r: RunState): void;
}

export const useStore = create<Store>((set, get) => ({
  cfg: null,
  chosen: false,
  scenario: null,
  hour: 16,
  mode: "shade",
  peekToday: false,
  detailOpen: false,
  detailSection: null,
  scope: "district",
  sheet: "choices",
  camera: null,
  viewQuad: null,
  aboutOpen: false,
  district: null,
  districtError: null,
  summary: null,
  arrays: null,
  resultKey: null,
  run: { kind: "loading", key: null },

  init(cfg, hash) {
    const url = decode(hash, cfg);
    // a link to a planted district opens on its results; anything else on the choices
    const planted = url.chosen && Object.values(url.scenario.strategies).some((v) => v === 1);
    set({ cfg, ...fromUrl(url), sheet: planted ? "results" : "choices" });
  },
  setDistrict(id) {
    const { scenario, chosen } = get();
    if (!scenario) return;
    if (id === scenario.district) {
      // the district already loaded behind the overview: just open it
      if (!chosen) {
        set({ chosen: true, camera: null });
        window.dispatchEvent(new CustomEvent("canopy:fit"));
      }
      return;
    }
    set({ chosen: true });
    // the switches carry over to the new district
    set({ scenario: { ...scenario, district: id }, district: null, summary: null, arrays: null, resultKey: null, camera: null, viewQuad: null });
  },
  toggleStrategy(id) {
    const { scenario } = get();
    if (!scenario) return;
    const strategies = { ...scenario.strategies, [id]: scenario.strategies[id] ? 0 : 1 };
    // with every switch off "Hold to see today" goes away, so it must not stay held
    const anyOn = Object.values(strategies).some((v) => v === 1);
    set({ scenario: { ...scenario, strategies }, ...(anyOn ? {} : { peekToday: false, detailOpen: false }) });
  },
  setHour: (hour) => set({ hour }),
  setMode: (mode) => set({ mode }),
  setPeekToday: (peekToday) => set({ peekToday }),
  setDetailOpen: (detailOpen, section) => set({ detailOpen, detailSection: section ?? null }),
  setScope: (scope) => set({ scope }),
  setSheet: (sheet) => set({ sheet }),
  clearChoices() {
    // back to the opening state: no district chosen, every switch off, the opening hour and
    // topic, the citywide map (MapView listens for canopy:overview)
    const { scenario, cfg } = get();
    if (!scenario || !cfg) return;
    const off = Object.fromEntries(cfg.strategies.map((s) => [s.id, 0]));
    set({ chosen: false, scenario: { ...scenario, strategies: off }, hour: cfg.defaultHour, mode: "canopy", peekToday: false, detailOpen: false, scope: "district", sheet: "choices", camera: null });
    window.dispatchEvent(new CustomEvent("canopy:overview"));
  },
  setCamera: (camera) => set({ camera }),
  setViewQuad: (viewQuad) => set({ viewQuad }),
  setAboutOpen: (aboutOpen) => set({ aboutOpen }),
  setDistrictData: (district, err) => set({ district, districtError: err ?? null }),
  setResult: (resultKey, summary, arrays) => set({ resultKey, summary, arrays }),
  setRun: (run) => set({ run }),
}));

const resultFields = (s: Store): ResultFields => ({
  scenario: s.scenario,
  summary: s.summary,
  arrays: s.arrays,
  resultKey: s.resultKey,
  run: s.run,
});

/** What the map shows: the view's own picture, or today while "see today" is held. */
export function useView(): View {
  const mode = useStore((s) => s.mode);
  const peek = useStore((s) => s.peekToday);
  return bestView(mode, peek);
}

/**
 * Whether the results layers and figures are on: a district is chosen and at least one switch is
 * on. Until then the map shows no result layers and the results panel says what to choose.
 */
export function useLayersOn(): boolean {
  return useStore((s) => s.chosen && !!s.scenario && Object.values(s.scenario.strategies).some((v) => v === 1));
}

/** resultStatus() for the setting on screen, as a hook. */
export function useResultStatus(): ResultStatus {
  return resultStatus(useStore(useShallow(resultFields)));
}

/** placeholderResults() as a hook, for the map. */
export function usePlaceholderResults(): Results | null {
  return placeholderResults(useStore(useShallow(resultFields)));
}

function fromUrl(s: UrlState) {
  return { chosen: s.chosen, scenario: s.scenario, hour: s.hour, mode: s.mode, camera: s.camera };
}

/** Keep the URL hash in step with the view, without adding history entries. */
export function syncUrl(): () => void {
  return useStore.subscribe((st) => {
    if (!st.cfg || !st.scenario) return;
    const h = encode({ chosen: st.chosen, scenario: st.scenario, hour: st.hour, mode: st.mode, camera: st.camera }, st.cfg);
    if (h !== window.location.hash) history.replaceState(null, "", h || window.location.pathname + window.location.search);
  });
}

/** Follow hand-edited or pasted URLs. */
export function listenToUrl(): () => void {
  const on = () => {
    const { cfg } = useStore.getState();
    if (!cfg) return;
    const s = decode(window.location.hash, cfg);
    const cur = useStore.getState();
    if (cur.scenario?.district !== s.scenario.district) useStore.setState({ district: null, summary: null, arrays: null, resultKey: null });
    window.dispatchEvent(new CustomEvent("canopy:camera", { detail: s.camera }));
    useStore.setState(fromUrl(s));
  };
  window.addEventListener("hashchange", on);
  return () => window.removeEventListener("hashchange", on);
}
