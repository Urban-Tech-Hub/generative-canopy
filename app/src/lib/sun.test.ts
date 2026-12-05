import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { designDayDate, formatHour, solarPosition } from "./sun";

const vectors = JSON.parse(
  readFileSync(new URL("../../../pipeline/tests/data/sun_vectors.json", import.meta.url), "utf8"),
) as { lat: number; lon: number; time: string; elevation: number; azimuth: number }[];

describe("solar position matches the pipeline", () => {
  it.each(vectors)("$time at $lat,$lon", (v) => {
    const { elevation, azimuth } = solarPosition(v.lat, v.lon, new Date(v.time));
    expect(elevation).toBeCloseTo(v.elevation, 6);
    expect(azimuth).toBeCloseTo(v.azimuth, 6);
  });

  it("puts the sun at 47.2 degrees at 4 PM on the design day, as on the landing page", () => {
    const { elevation } = solarPosition(40.81, -73.89, designDayDate("2026-07-21", -4, 16));
    expect(elevation).toBeCloseTo(47.2, 1);
  });

  it("formats clock times", () => {
    expect(formatHour(16)).toBe("4:00 PM");
    expect(formatHour(12)).toBe("12:00 PM");
    expect(formatHour(9.5)).toBe("9:30 AM");
  });
});
