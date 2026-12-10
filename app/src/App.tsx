import { useEffect } from "react";
import { fetchScenario, NotBuilt, RunFailed } from "./lib/api";
import { loadDistrict, loadResultArrays } from "./lib/data";
import { ScenarioError } from "./lib/scenario";
import { MapView } from "./map/MapView";
import { AboutData, Banner } from "./panels/Chrome";
import { ControlPanel } from "./panels/ControlPanel";
import { DetailPanel } from "./panels/DetailPanel";
import { HoldToday, TodayTag } from "./panels/HoldToday";
import { ResultsPanel } from "./panels/Results";
import { SheetTabs } from "./panels/SheetTabs";
import { settingKey, useLayersOn, useStore } from "./state/store";

export function App() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const districtError = useStore((s) => s.districtError);
  const chosen = useStore((s) => s.chosen);
  const layersOn = useLayersOn();
  const sheet = useStore((s) => s.sheet);

  // District geometry and baselines, once a district is chosen (the opening map is citywide)
  useEffect(() => {
    if (!chosen) return;
    let live = true;
    const { setDistrictData } = useStore.getState();
    loadDistrict(cfg, scenario.district).then(
      (d) => live && setDistrictData(d),
      (e: Error) => live && setDistrictData(null, `Could not load the district: ${e.message}`),
    );
    return () => {
      live = false;
    };
  }, [cfg, scenario.district, chosen]);

  // The setting's stored results: one static read, nothing is computed
  const key = settingKey(scenario);
  useEffect(() => {
    if (!chosen) return;
    const ac = new AbortController();
    const { setRun, setResult } = useStore.getState();
    setRun({ kind: "loading", key });
    (async () => {
      const summary = await fetchScenario(cfg, scenario, ac.signal);
      const arrays = await loadResultArrays(summary.hash, summary.shade.hours.length);
      if (ac.signal.aborted) return;
      setResult(key, summary, arrays);
      setRun({ kind: "ready", key });
    })().catch((e: unknown) => {
      if (ac.signal.aborted) return;
      console.error(e);
      const message =
        e instanceof NotBuilt || e instanceof RunFailed || e instanceof ScenarioError
          ? e.message
          : "Could not load results. Check the connection and try again.";
      setRun({ kind: "error", key, message });
    });
    return () => ac.abort();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cfg, key, chosen]);

  return (
    <div className="app">
      <MapView />
      <SheetTabs />
      <div className={`hud hud--${sheet}`}>
        <div className="hud__left">
          <ControlPanel />
        </div>
        <div className="hud__top">
          <Banner />
          {layersOn && <HoldToday />}
          {layersOn && <TodayTag />}
        </div>
        <div className="hud__right">
          <ResultsPanel />
        </div>
      </div>
      {chosen && districtError && (
        <div className="fatal" role="alert">
          {districtError}
        </div>
      )}
      <DetailPanel />
      <AboutData />
    </div>
  );
}
