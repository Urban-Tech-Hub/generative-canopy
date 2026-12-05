// Scenario normalization and hashing, byte-for-byte the same as canopy_pipeline/scenario.py.
// The browser hashes a scenario and asks CloudFront for results/<hash>/summary.json before it
// calls the API, so precomputed and already-run scenarios never touch Lambda.
// Shared test vectors: pipeline/tests/data/scenario_vectors.json.

import type { AppConfig, NormalizedScenario, ScenarioInput } from "./types";

export const HASH_LEN = 16;

export class ScenarioError extends Error {}

/** Python's round(): nearest integer, ties to even. */
export function roundHalfEven(x: number): number {
  const r = Math.round(x);
  return Math.abs(x % 1) === 0.5 ? 2 * Math.round(x / 2) : r;
}

type ConfigSubset = Pick<AppConfig, "districts" | "strategies" | "priorityTypes" | "weightStep" | "targetStepPct" | "resultsVersion">;

export function normalize(raw: Partial<ScenarioInput>, cfg: ConfigSubset): NormalizedScenario {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new ScenarioError("scenario must be an object");
  const district = String(raw.district ?? "");
  if (!cfg.districts.some((d) => d.id === district)) throw new ScenarioError(`unknown district ${district}`);
  const strategy = String(raw.strategy ?? "");
  if (!cfg.strategies.some((s) => s.id === strategy)) throw new ScenarioError(`unknown strategy ${strategy}`);

  const step = cfg.weightStep;
  const ids = cfg.priorityTypes.map((p) => p.id);
  const win = raw.weights ?? {};
  const unknown = Object.keys(win).filter((k) => !ids.includes(k));
  if (unknown.length) throw new ScenarioError(`unknown priority types ${unknown.sort().join(", ")}`);
  const weights: Record<string, number> = {};
  for (const id of ids) {
    const v = Number(win[id] ?? 0);
    if (!Number.isFinite(v)) throw new ScenarioError(`weight ${id} must be a number`);
    weights[id] = roundHalfEven(Math.min(100, Math.max(0, v)) / step) * step;
  }

  const target = Number(raw.target);
  if (raw.target === undefined || raw.target === null || !Number.isFinite(target)) {
    throw new ScenarioError("target (canopy percent) is required");
  }
  if (target < 0 || target > 100) throw new ScenarioError("target must be a percentage");
  const tstep = cfg.targetStepPct;
  const tenths = roundHalfEven(roundHalfEven(target / tstep) * tstep * 10);

  return { v: cfg.resultsVersion, district, strategy, weights, target: tenths };
}

/** JSON with sorted keys and no whitespace (Python json.dumps(sort_keys=True, separators=(",", ":"))). */
export function canonicalJson(value: unknown): string {
  if (value === null || typeof value !== "object") {
    if (typeof value === "number" && !Number.isInteger(value)) throw new ScenarioError("canonical JSON holds integers only");
    return JSON.stringify(value).replace(/[\u007f-￿]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
  }
  if (Array.isArray(value)) return "[" + value.map(canonicalJson).join(",") + "]";
  const obj = value as Record<string, unknown>;
  const keys = Object.keys(obj).sort();
  return "{" + keys.map((k) => canonicalJson(k) + ":" + canonicalJson(obj[k])).join(",") + "}";
}

export async function scenarioHash(sc: NormalizedScenario): Promise<string> {
  const bytes = new TextEncoder().encode(canonicalJson(sc));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, "0"))
    .join("")
    .slice(0, HASH_LEN);
}

export function isHash(s: string): boolean {
  return /^[0-9a-f]{16}$/.test(s);
}

export function targetPct(sc: NormalizedScenario): number {
  return sc.target / 10;
}

export function defaultWeights(cfg: Pick<AppConfig, "priorityTypes">): Record<string, number> {
  return Object.fromEntries(cfg.priorityTypes.map((p) => [p.id, p.defaultWeight]));
}
