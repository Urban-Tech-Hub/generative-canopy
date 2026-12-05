import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import type { AppConfig } from "../lib/types";
import { decode, defaults, encode } from "./url";

const cfg = JSON.parse(readFileSync(new URL("../../../config/app.json", import.meta.url), "utf8")) as AppConfig;

describe("URL state", () => {
  it("round-trips", () => {
    const s = defaults(cfg, "305");
    s.scenario.weights.school = 15;
    s.scenario.target = 27.5;
    s.hour = "window";
    s.mode = "who";
    s.view = "plan";
    s.camera = "-73.8885,40.8124,16.2,-24,52";
    expect(decode(encode(s, cfg), cfg)).toEqual(s);
  });

  it("falls back to defaults on junk", () => {
    const d = decode("#d=999&s=nope&t=500&w=1.2&h=3&m=x&c=y&v=z", cfg);
    expect(d).toEqual(defaults(cfg));
  });
});
