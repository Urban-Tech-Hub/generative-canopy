// Getting a setting's results. Every setting is built ahead and stored, so this is one static
// read: hash the setting in the browser (same canonical form as the pipeline) and GET
// results/<hash>/summary.json. Nothing a board does starts a computation.
//
// Development only: when the local server runs with --on-demand it sets delivery.onDemand, and
// a setting that is not stored yet is built on request and polled for.

import { getJson, loadSummary, NotFound } from "./data";
import { normalize, scenarioHash } from "./scenario";
import type { AppConfig, ScenarioInput, Summary } from "./types";

interface ApiStatus {
  hash: string;
  state: "queued" | "running" | "ready" | "failed";
  step?: string;
  error?: string;
}

export class NotBuilt extends Error {}
export class RunFailed extends Error {}

const sleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const t = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(t);
      reject(signal.reason);
    });
  });

export async function fetchScenario(cfg: AppConfig, input: ScenarioInput, signal?: AbortSignal): Promise<Summary> {
  const hash = await scenarioHash(normalize(input, cfg));
  try {
    return await loadSummary(hash);
  } catch (e) {
    if (!(e instanceof NotFound)) throw e;
  }
  if (!cfg.delivery?.onDemand) throw new NotBuilt("This combination has not been built yet.");

  const r = await fetch(new URL("api/scenarios", document.baseURI), {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(input),
    signal,
  });
  let st = (await r.json().catch(() => ({}))) as Partial<ApiStatus>;
  if (!r.ok) throw new RunFailed(st.error ?? `The development server could not build this setting (HTTP ${r.status}).`);
  const h = st.hash ?? hash;
  const started = Date.now();
  while (st.state !== "ready") {
    if (st.state === "failed") throw new RunFailed(st.error ?? "The build failed on this setting.");
    if (Date.now() - started > 180_000) throw new RunFailed("The build is taking too long.");
    await sleep(800, signal);
    st = await getJson<ApiStatus>(`api/scenarios/${h}`, { cache: "no-store", signal });
  }
  return loadSummary(h, { cache: "no-cache" }); // skip any earlier miss the browser kept
}
