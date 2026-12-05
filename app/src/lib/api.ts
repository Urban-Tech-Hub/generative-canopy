// Getting a scenario's results: static first, compute only when needed.
//
//   1. hash the scenario in the browser (same canonical form as the pipeline);
//   2. GET results/<hash>/summary.json from CloudFront: precomputed and earlier runs end here;
//   3. otherwise POST /api/scenarios, which starts the pipeline (or finds it already running),
//      and poll /api/scenarios/<hash> until it is ready, then read the static files.

import { getJson, loadSummary, NotFound } from "./data";
import { normalize, scenarioHash } from "./scenario";
import type { AppConfig, ScenarioInput, Summary } from "./types";

export type Progress = { state: "checking" | "queued" | "running" | "loading"; step?: string };

interface ApiStatus {
  hash: string;
  state: "queued" | "running" | "ready" | "failed";
  step?: string;
  error?: string;
}

export class RunFailed extends Error {}

const sleep = (ms: number, signal?: AbortSignal) =>
  new Promise<void>((resolve, reject) => {
    const t = setTimeout(resolve, ms);
    signal?.addEventListener("abort", () => {
      clearTimeout(t);
      reject(signal.reason);
    });
  });

export async function fetchScenario(
  cfg: AppConfig,
  input: ScenarioInput,
  onProgress: (p: Progress) => void,
  signal?: AbortSignal,
): Promise<Summary> {
  const sc = normalize(input, cfg);
  const hash = await scenarioHash(sc);
  onProgress({ state: "checking" });
  try {
    return await loadSummary(hash);
  } catch (e) {
    if (!(e instanceof NotFound)) throw e;
  }

  const r = await fetch(new URL("api/scenarios", document.baseURI), {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(input),
    signal,
  });
  const body = (await r.json().catch(() => ({}))) as Partial<ApiStatus> & { error?: string };
  if (r.status === 429) throw new RunFailed("The planner is busy. Try again in a minute.");
  if (!r.ok) throw new RunFailed(body.error ?? `The planner could not start (HTTP ${r.status}).`);
  if (body.hash && body.hash !== hash) console.warn(`scenario hash differs: browser ${hash}, server ${body.hash}`);
  const h = body.hash ?? hash;

  let st = body as ApiStatus;
  const started = Date.now();
  let delay = 700;
  while (st.state !== "ready") {
    if (st.state === "failed") throw new RunFailed(st.error ?? "The planner failed on this scenario.");
    onProgress({ state: st.state === "running" ? "running" : "queued", step: st.step });
    if (Date.now() - started > 180_000) throw new RunFailed("The planner is taking too long. Try again later.");
    await sleep(delay, signal);
    delay = Math.min(delay * 1.3, 3000);
    st = await getJson<ApiStatus>(`api/scenarios/${h}`, { cache: "no-store", signal });
  }
  onProgress({ state: "loading" });
  return loadSummary(h, { cache: "no-cache" }); // skip any earlier miss the browser kept
}
