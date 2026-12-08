import { describe, expect, it } from "vitest";
import type { ResultArrays, ScenarioInput, Summary } from "../lib/types";
import { currentResults, placeholderResults, resultStatus, settingKey, type RunState } from "./store";

const A: ScenarioInput = { district: "202", strategy: "people-wait", level: "goal", priorities: { homes: 1, schools_care: 1, stops_sidewalks: 1 } };
const B: ScenarioInput = { ...A, priorities: { ...A.priorities, homes: 0 } };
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
  it("keys a setting regardless of slider order", () => {
    const reordered = { ...A, priorities: { stops_sidewalks: 1, homes: 1, schools_care: 1 } };
    expect(settingKey(reordered)).toBe(settingKey(A));
    expect(settingKey(B)).not.toBe(settingKey(A));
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
