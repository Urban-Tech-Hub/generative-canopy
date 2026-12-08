import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { AppConfig } from "../lib/types";
import { decode, defaults, encode } from "./url";

const cfg = JSON.parse(readFileSync(new URL("../../../config/app.json", import.meta.url), "utf8")) as AppConfig;

describe("URL state", () => {
  it("round-trips", () => {
    const s = defaults(cfg, "305");
    s.scenario.strategy = "public";
    s.scenario.priorities = { homes: 2, schools_care: 0, stops_sidewalks: 1 };
    s.hour = 9;
    s.mode = "who";
    s.view = "change";
    s.camera = "-73.8885,40.8124,16.2,-24,52";
    expect(decode(encode(s, cfg), cfg)).toEqual(s);
  });

  it("opens on the planted view with the 30% goal strategy", () => {
    const d = defaults(cfg);
    expect(d.view).toBe("planted");
    expect(d.scenario.strategy).toBe("goal");
    expect(encode(d, cfg)).not.toMatch(/[#&]l=/);
    expect(Object.keys(d.scenario.priorities)).toEqual(cfg.priorities.map((p) => p.id));
  });

  it("falls back to defaults on junk", () => {
    const d = decode("#d=999&s=nope&l=huge&p=1.9.1&h=3&m=x&c=y", cfg);
    expect(d).toEqual(defaults(cfg));
  });

  it("opens old links with a retired strategy or a planting level on the defaults", () => {
    expect(decode("#d=305&s=people-wait&l=goal&p=1.1.1", cfg)).toEqual(defaults(cfg, "305"));
    const kept = decode("#d=404&s=streets&l=full&p=2.0.1", cfg);
    expect(kept.scenario).toEqual({ district: "404", strategy: "streets", priorities: { homes: 2, schools_care: 0, stops_sidewalks: 1 } });
  });
});
