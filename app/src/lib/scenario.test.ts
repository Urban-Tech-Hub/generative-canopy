import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { canonicalJson, defaultStrategies, normalize, scenarioHash, ScenarioError, switchedOn } from "./scenario";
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

  it("treats a switch left out as off, so the hash is total", () => {
    const sc = normalize({ district: "202", strategies: { public: 1 } }, cfg);
    expect(sc.strategies).toEqual({ street: 0, public: 1, private: 0, paved: 0 });
    expect(normalize({ district: "202" }, cfg).strategies).toEqual({ street: 0, public: 0, private: 0, paved: 0 });
  });

  it("has nothing but the district and the switches", () => {
    const sc = normalize({ district: "202", strategies: { street: 1 } }, cfg);
    expect(Object.keys(sc).sort()).toEqual(["district", "strategies", "v"]);
  });

  it.each([
    { district: "999", strategies: { street: 1 } },
    { strategies: { street: 1 } },
    { district: "202", strategy: "goal" },
    { district: "202", strategies: { street: 1 }, priorities: { homes: 1 } },
    { district: "202", strategies: { bogus: 1 } },
    { district: "202", strategies: { street: 2 } },
    { district: "202", strategies: { street: 0.5 } },
    { district: "202", strategies: { street: "1" } },
    { district: "202", strategies: { street: true } },
    { district: "202", strategies: [] },
  ])("rejects %j", (raw) => {
    expect(() => normalize(raw as unknown as Partial<ScenarioInput>, cfg)).toThrow(ScenarioError);
  });
});

describe("the switches", () => {
  it("open on the config's defaults", () => {
    const on = defaultStrategies(cfg);
    expect(Object.keys(on)).toEqual(cfg.strategies.map((s) => s.id));
    expect(Object.keys(on).filter((k) => on[k])).toEqual(cfg.defaultStrategies);
  });

  it("list what is on in config order", () => {
    expect(switchedOn(cfg.strategies, { paved: 1, private: 1, street: 1, public: 0 }).map((s) => s.id)).toEqual(["street", "private", "paved"]);
    expect(switchedOn(cfg.strategies, {})).toEqual([]);
  });
});
