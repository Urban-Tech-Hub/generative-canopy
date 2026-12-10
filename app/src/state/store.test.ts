import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { AppConfig, ResultArrays, ScenarioInput, Summary } from "../lib/types";
import { currentResults, placeholderResults, resultStatus, settingKey, useStore, type RunState } from "./store";

const cfg = JSON.parse(readFileSync(new URL("../../../config/app.json", import.meta.url), "utf8")) as AppConfig;

const A: ScenarioInput = { district: "202", strategies: { street: 1, public: 1, private: 0 } };
const B: ScenarioInput = { ...A, strategies: { ...A.strategies, public: 0 } };
const summary = { district: { id: "202", name: "x" } } as Summary;
const arrays = {} as ResultArrays;

const state = (scenario: ScenarioInput, resultFor: ScenarioInput | null, run: RunState) => ({
  scenario,
  summary: resultFor ? summary : null,
  arrays: resultFor ? arrays : null,
  resultKey: resultFor ? settingKey(resultFor) : null,
  run,
});

describe("results belong to a setting", () => {
  it("keys a setting regardless of the order the switches are listed in", () => {
    const reordered = { ...A, strategies: { private: 0, public: 1, street: 1 } };
    expect(settingKey(reordered)).toBe(settingKey(A));
    expect(settingKey(B)).not.toBe(settingKey(A));
    expect(settingKey({ district: "202", strategies: {} })).toBe(settingKey({ district: "202", strategies: { street: 0 } }));
  });

  it("shows results only for the setting they were read for", () => {
    expect(currentResults(state(A, A, { kind: "ready", key: settingKey(A) }))).toEqual({ summary, arrays });
    expect(currentResults(state(B, A, { kind: "loading", key: settingKey(B) }))).toBeNull();
  });

  it("is loading, not showing old numbers, while the next setting is read", () => {
    const s = state(B, A, { kind: "loading", key: settingKey(B) });
    expect(resultStatus(s)).toEqual({ kind: "loading" });
    // the map may keep the previous trees meanwhile
    expect(placeholderResults(s)).toEqual({ summary, arrays });
    // before the read even starts, the run still names the old setting: also loading
    expect(resultStatus(state(B, A, { kind: "ready", key: settingKey(A) }))).toEqual({ kind: "loading" });
  });

  it("drops the old results after a failed read", () => {
    const s = state(B, A, { kind: "error", key: settingKey(B), message: "This combination has not been built yet." });
    expect(resultStatus(s)).toEqual({ kind: "error", message: "This combination has not been built yet." });
    expect(placeholderResults(s)).toBeNull();
  });

  it("an error for another setting does not stick", () => {
    // A -> B (fails) -> back to A: A's stored results show again, B's error is gone
    expect(resultStatus(state(A, A, { kind: "error", key: settingKey(B), message: "x" })).kind).toBe("ready");
    expect(resultStatus(state(A, null, { kind: "error", key: settingKey(B), message: "x" }))).toEqual({ kind: "loading" });
  });

  it("does not carry results across districts", () => {
    const other = { ...A, district: "404" };
    expect(placeholderResults(state(other, A, { kind: "loading", key: settingKey(other) }))).toBeNull();
  });
});

describe("the panel under the map on a phone", () => {
  const sheetFor = (hash: string) => {
    useStore.getState().init(cfg, hash);
    return useStore.getState().sheet;
  };

  it("opens on the choices until a district is planted", () => {
    expect(sheetFor("")).toBe("choices");
    expect(sheetFor("#d=202&s=none")).toBe("choices");
  });

  it("opens a link to a planted district on its results", () => {
    expect(sheetFor("#d=202&s=street.public&h=16&m=shade")).toBe("results");
  });
});
