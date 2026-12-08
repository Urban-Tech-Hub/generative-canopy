// Setting normalization and hashing, byte-for-byte the same as canopy_pipeline/scenario.py.
// Every setting is built ahead and stored, so the browser hashes the setting and reads
// results/<hash>/summary.json directly; nothing is computed when a board moves a control.
// Shared test vectors: pipeline/tests/data/scenario_vectors.json.

import type { AppConfig, NormalizedScenario, ScenarioInput } from "./types";

export const HASH_LEN = 16;

export class ScenarioError extends Error {}

type ConfigSubset = Pick<AppConfig, "districts" | "strategies" | "priorities" | "priorityPositions" | "resultsVersion">;

export function normalize(raw: Partial<ScenarioInput>, cfg: ConfigSubset): NormalizedScenario {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw new ScenarioError("setting must be an object");
  const district = String(raw.district ?? "");
  if (!cfg.districts.some((d) => d.id === district)) throw new ScenarioError(`unknown district ${district}`);
  const strategy = String(raw.strategy ?? "");
  const st = cfg.strategies.find((s) => s.id === strategy);
  if (!st) throw new ScenarioError(`unknown strategy ${strategy}`);

  const ids = cfg.priorities.map((p) => p.id);
  const pin = raw.priorities ?? {};
  if (typeof pin !== "object" || Array.isArray(pin)) throw new ScenarioError("priorities must be an object");
  const unknown = Object.keys(pin).filter((k) => !ids.includes(k));
  if (unknown.length) throw new ScenarioError(`unknown priorities ${unknown.sort().join(", ")}`);
  const n = cfg.priorityPositions.length;
  const priorities: Record<string, number> = {};
  for (const id of ids) {
    const v = pin[id] ?? 0;
    if (typeof v !== "number" || !Number.isInteger(v) || v < 0 || v >= n) {
      throw new ScenarioError(`priority ${id} must be a position from 0 to ${n - 1}`);
    }
    priorities[id] = v;
  }
  // the sliders change nothing in a strategy that plants every site of its land: one setting
  if (!st.prioritiesApply) for (const id of ids) priorities[id] = 0;
  return { v: cfg.resultsVersion, district, strategy, priorities };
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

/** Whether the sliders change anything in this strategy (only "To the 30% goal"). */
export function prioritiesApply(cfg: Pick<AppConfig, "strategies">, strategy: string): boolean {
  return cfg.strategies.find((s) => s.id === strategy)?.prioritiesApply ?? false;
}

/** The opening slider positions for "To the 30% goal": the default named configuration. */
export function defaultPriorities(cfg: Pick<AppConfig, "priorities" | "priorityPresets" | "defaultPreset">): Record<string, number> {
  const preset = cfg.priorityPresets.find((p) => p.id === cfg.defaultPreset) ?? cfg.priorityPresets[0];
  return Object.fromEntries(cfg.priorities.map((p) => [p.id, preset?.positions[p.id] ?? 0]));
}
