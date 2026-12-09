// Setting normalization and hashing, byte-for-byte the same as canopy_pipeline/scenario.py.
// Every setting is built ahead and stored, so the browser hashes the setting and reads
// results/<hash>/summary.json directly; nothing is computed when a board moves a control.
// Shared test vectors: pipeline/tests/data/scenario_vectors.json.

import type { AppConfig, NormalizedScenario, ScenarioInput } from "./types";

export const HASH_LEN = 16;

export class ScenarioError extends Error {}

type ConfigSubset = Pick<AppConfig, "districts" | "strategies" | "resultsVersion">;

/** A switch left out is off. Nothing is rounded or guessed. */
export function normalize(raw: Partial<ScenarioInput>, cfg: ConfigSubset): NormalizedScenario {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new ScenarioError("setting must be an object");
  const extra = Object.keys(raw).filter((k) => !["district", "strategies", "v"].includes(k));
  if (extra.length) throw new ScenarioError(`unknown keys ${extra.sort().join(", ")}`);
  const district = String(raw.district ?? "");
  if (!cfg.districts.some((d) => d.id === district)) throw new ScenarioError(`unknown district ${district}`);

  const ids = cfg.strategies.map((s) => s.id);
  const sin = raw.strategies ?? {};
  if (typeof sin !== "object" || Array.isArray(sin)) throw new ScenarioError("strategies must be an object");
  const unknown = Object.keys(sin).filter((k) => !ids.includes(k));
  if (unknown.length) throw new ScenarioError(`unknown strategies ${unknown.sort().join(", ")}`);
  const strategies: Record<string, number> = {};
  for (const id of ids) {
    const v = sin[id] ?? 0;
    if (v !== 0 && v !== 1) throw new ScenarioError(`strategy ${id} must be 0 (off) or 1 (on)`);
    strategies[id] = v;
  }
  return { v: cfg.resultsVersion, district, strategies };
}

/** JSON with sorted keys and no whitespace (Python json.dumps(sort_keys=True, separators=(",", ":"))). */
export function canonicalJson(value: unknown): string {
  if (value === null || typeof value !== "object") {
    if (typeof value === "number" && !Number.isInteger(value)) throw new ScenarioError("canonical JSON holds integers only");
    return JSON.stringify(value).replace(/[\u007f-\uffff]/g, (c) => "\\u" + c.charCodeAt(0).toString(16).padStart(4, "0"));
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

/** The switches the tool opens with. */
export function defaultStrategies(cfg: Pick<AppConfig, "strategies" | "defaultStrategies">): Record<string, number> {
  return Object.fromEntries(cfg.strategies.map((s) => [s.id, cfg.defaultStrategies.includes(s.id) ? 1 : 0]));
}

/** The switches that are on, in config order. */
export function switchedOn<T extends { id: string }>(strategies: T[], on: Record<string, number>): T[] {
  return strategies.filter((s) => (on[s.id] ?? 0) === 1);
}
