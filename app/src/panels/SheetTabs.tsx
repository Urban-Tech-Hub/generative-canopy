// On a phone the map is pinned to the top of the screen and one panel shows under it: the choices
// or the results. This is the switch between them; wider screens show both panels and hide it.
// The Results tab carries the number of new trees, so a switch turned on in Choices is seen to
// have done something without leaving the tab.

import { about } from "../lib/format";
import { useLayersOn, useResultStatus, useStore } from "../state/store";

const TABS = [
  { id: "choices", label: "Choices" },
  { id: "results", label: "Results" },
] as const;

export function SheetTabs() {
  const sheet = useStore((s) => s.sheet);
  const layersOn = useLayersOn();
  const status = useResultStatus();
  const trees = layersOn && status.kind === "ready" ? status.results.summary.trees.new : null;

  const show = (id: "choices" | "results") => {
    useStore.getState().setSheet(id);
    // each panel starts at its top
    document.querySelector(".hud")?.scrollTo({ top: 0 });
  };

  return (
    <div className="sheet-tabs" role="tablist" aria-label="Panel under the map">
      {TABS.map((t) => (
        <button key={t.id} type="button" role="tab" aria-selected={sheet === t.id} className={sheet === t.id ? "on" : ""} onClick={() => show(t.id)}>
          {t.label}
          {t.id === "results" && trees !== null && (
            <small>
              {about(trees)} {trees === 1 ? "tree" : "trees"}
            </small>
          )}
        </button>
      ))}
    </div>
  );
}
