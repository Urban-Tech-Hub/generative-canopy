import { useEffect } from "react";
import { fetchScenario, NotBuilt, RunFailed } from "./lib/api";
import { loadDistrict, loadResultArrays } from "./lib/data";
import { ScenarioError } from "./lib/scenario";
import { MapView } from "./map/MapView";
import { AboutData, Banner, Legend, ModeBar } from "./panels/Chrome";
import { ControlPanel } from "./panels/ControlPanel";
import { HeadlinePanel, TitlePanel } from "./panels/ResultsPanel";
import { SunPanel } from "./panels/SunPanel";
import { settingKey, useStore } from "./state/store";

export function App() {
  const cfg = useStore((s) => s.cfg)!;
  const scenario = useStore((s) => s.scenario)!;
  const districtError = useStore((s) => s.districtError);

  // District geometry and baselines
  useEffect(() => {
    let live = true;
    const { setDistrictData } = useStore.getState();
    loadDistrict(cfg, scenario.district).then(
      (d) => live && setDistrictData(d),
      (e: Error) => live && setDistrictData(null, `Could not load the district: ${e.message}`),
    );
    return () => {
      live = false;
    };
  }, [cfg, scenario.district]);

  // The setting's stored results: one static read, nothing is computed
  const key = settingKey(scenario);
  useEffect(() => {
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
  }, [cfg, key]);

  return (
    <div className="app">
      <MapView />
      <div className="hud">
        <div className="hud__left">
          <TitlePanel />
          <HeadlinePanel />
        </div>
        <div className="hud__top">
          <Banner />
          <ModeBar />
        </div>
        <div className="hud__right">
          <ControlPanel />
        </div>
        <div className="hud__bottom-left">
          <SunPanel />
        </div>
        <div className="hud__bottom">
          <Legend />
        </div>
      </div>
      {districtError && (
        <div className="fatal" role="alert">
          {districtError}
        </div>
      )}
      <AboutData />
    </div>
  );
}
