import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { canonicalJson, normalize, scenarioHash, ScenarioError } from "./scenario";
import type { AppConfig, ScenarioInput } from "./types";

// The same files the Python tests read, so both sides must agree byte for byte.
const root = new URL("../../../", import.meta.url);
const cfg = JSON.parse(readFileSync(new URL("config/app.json", root), "utf8")) as AppConfig;
const vectors = JSON.parse(readFileSync(new URL("pipeline/tests/data/scenario_vectors.json", root), "utf8")) as {
  input: ScenarioInput;
  resultsVersion: string;
  canonical: string;
  hash: string;
}[];

describe("scenario hashing matches the pipeline", () => {
  it.each(vectors.map((v, i) => [i, v] as const))("vector %i", async (_i, v) => {
    const sc = normalize(v.input, { ...cfg, resultsVersion: v.resultsVersion });
    expect(canonicalJson(sc)).toBe(v.canonical);
    expect(await scenarioHash(sc)).toBe(v.hash);
  });

  it("fills missing priorities with Off so the hash is total", () => {
    const sc = normalize({ district: "202", strategy: "goal", priorities: { stops_sidewalks: 2 } }, cfg);
    expect(sc.priorities).toEqual({ homes: 0, schools_care: 0, stops_sidewalks: 2 });
  });

  it("switches every slider off where the priorities do not apply, after checking them", () => {
    const sc = normalize({ district: "305", strategy: "public", priorities: { homes: 2, schools_care: 1 } }, cfg);
    expect(sc.priorities).toEqual({ homes: 0, schools_care: 0, stops_sidewalks: 0 });
  });

  it("has no planting level any more", () => {
    const sc = normalize({ district: "202", strategy: "goal", level: "goal" } as unknown as Partial<ScenarioInput>, cfg);
    expect(Object.keys(sc).sort()).toEqual(["district", "priorities", "strategy", "v"]);
  });

  it.each([
    { district: "999", strategy: "goal" },
    { district: "202", strategy: "nope" },
    { district: "202" },
    { district: "202", strategy: "streets", priorities: { homes: 3 } },
    { district: "202", strategy: "goal", priorities: { bogus: 1 } },
    { district: "202", strategy: "goal", priorities: { homes: 3 } },
    { district: "202", strategy: "goal", priorities: { homes: 1.5 } },
    { district: "202", strategy: "goal", priorities: { homes: "1" } },
    { district: "202", strategy: "goal", priorities: { homes: true } },
    { district: "202", strategy: "goal", priorities: [] },
  ])("rejects %j", (raw) => {
    expect(() => normalize(raw as unknown as Partial<ScenarioInput>, cfg)).toThrow(ScenarioError);
  });
});
