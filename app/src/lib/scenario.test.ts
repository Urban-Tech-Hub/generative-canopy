import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { canonicalJson, normalize, roundHalfEven, scenarioHash, ScenarioError } from "./scenario";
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

  it("rounds ties to even like Python", () => {
    expect([0.5, 1.5, 2.5, 12.5, 13.5, -0.5, 2.4, 2.6].map(roundHalfEven)).toEqual([0, 2, 2, 12, 14, -0, 2, 3]);
  });

  it("fills missing weights with zero so the hash is total", () => {
    const sc = normalize({ district: "202", strategy: "people-wait", weights: { bus_stop: 82 }, target: 30 }, cfg);
    expect(sc.weights.bus_stop).toBe(80);
    expect(sc.weights.playground).toBe(0);
    expect(sc.target).toBe(300);
  });

  it.each([
    { district: "999", strategy: "people-wait", target: 30 },
    { district: "202", strategy: "nope", target: 30 },
    { district: "202", strategy: "people-wait" },
    { district: "202", strategy: "people-wait", target: 130 },
    { district: "202", strategy: "people-wait", target: 30, weights: { bogus: 10 } },
  ])("rejects %j", (raw) => {
    expect(() => normalize(raw as Partial<ScenarioInput>, cfg)).toThrow(ScenarioError);
  });
});
