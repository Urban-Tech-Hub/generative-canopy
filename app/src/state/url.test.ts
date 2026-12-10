import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { AppConfig } from "../lib/types";
import { bestView, decode, defaults, encode } from "./url";

const cfg = JSON.parse(readFileSync(new URL("../../../config/app.json", import.meta.url), "utf8")) as AppConfig;

describe("URL state", () => {
  it("round-trips", () => {
    const s = defaults(cfg, "305");
    s.scenario.strategies = { street: 0, public: 1, private: 1, paved: 1 };
    s.hour = 9;
    s.mode = "who";
    s.camera = "-73.8885,40.8124,16.2,-24,52";
    expect(encode(s, cfg)).toContain("s=public.private.paved");
    expect(decode(encode(s, cfg), cfg)).toEqual(s);
  });

  it("round-trips nothing switched on", () => {
    const s = defaults(cfg, "202");
    s.scenario.strategies = { street: 0, public: 0, private: 0, paved: 0 };
    expect(encode(s, cfg)).toContain("s=none");
    expect(decode(encode(s, cfg), cfg)).toEqual(s);
  });

  it("opens empty: no district chosen, no switches on, no hash", () => {
    const d = decode("", cfg);
    expect(d.chosen).toBe(false);
    expect(Object.values(d.scenario.strategies).some((v) => v)).toBe(false);
    expect(encode(d, cfg)).toBe("");
    expect(decode("#d=305", cfg).chosen).toBe(true);
  });

  it("opens on the shade view with the default switches", () => {
    const d = defaults(cfg);
    expect(d.mode).toBe("canopy");
    expect(Object.keys(d.scenario.strategies).filter((k) => d.scenario.strategies[k])).toEqual(cfg.defaultStrategies);
    expect(encode(d, cfg)).not.toMatch(/[#&][lp]=/);
  });

  it("falls back to defaults on junk", () => {
    const d = decode("#d=999&s=nope&l=huge&p=1.9.1&h=3&m=x&c=y", cfg);
    expect(d).toEqual(defaults(cfg));
    expect(decode("#d=202&s=street.street", cfg)).toEqual(defaults(cfg, "202"));
    expect(decode("#d=202&s=street.bogus", cfg)).toEqual(defaults(cfg, "202"));
  });

  it("opens old links with a retired strategy, slider positions or a planting level on the defaults", () => {
    expect(decode("#d=305&s=people-wait&l=goal&p=1.1.1", cfg)).toEqual(defaults(cfg, "305"));
    expect(decode("#d=404&s=goal&p=2.0.1", cfg)).toEqual(defaults(cfg, "404"));
    expect(decode("#d=404&s=streets&l=full", cfg)).toEqual(defaults(cfg, "404"));
  });

  it("ignores the retired Today / Planted / Change parameter", () => {
    expect(decode("#d=202&m=heat&c=today", cfg)).toEqual({ ...defaults(cfg, "202"), mode: "heat" });
    expect(encode(defaults(cfg), cfg)).not.toContain("c=");
  });

  it("shows each view's own picture, or today while it is held", () => {
    expect(bestView("priorities")).toBe("planted");
    expect(bestView("shade")).toBe("change");
    expect(bestView("heat")).toBe("change");
    expect(bestView("who")).toBe("planted");
    expect(bestView("who", true)).toBe("today");
    expect(bestView("canopy")).toBe("planted");
  });

  it("keeps an old link that names a switch still in use", () => {
    expect(decode("#d=404&s=public&p=2.0.1", cfg).scenario).toEqual({ district: "404", strategies: { street: 0, public: 1, private: 0, paved: 0 } });
  });
});
