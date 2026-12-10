import { describe, expect, it } from "vitest";
import { about, coolerPhraseF, coolerShortF, degF } from "./format";
import { listWords, planterRows, shareChange, sharePoints } from "./headlines";

describe("figures for a broad public", () => {
  it("rounds counts the way a person says them", () => {
    expect(about(47)).toBe("47");
    expect(about(791)).toBe("790");
    expect(about(3728)).toBe("3,700");
    expect(about(36465)).toBe("36,500");
  });

  it("says heat in whole °F, with the same words in the topic and the tables", () => {
    expect(coolerPhraseF(-2.1, 0.5)).toBe("About 4 °F cooler");
    expect(coolerShortF(-2.1, 0.5)).toBe("4 °F cooler");
    expect(coolerPhraseF(-0.5, 0.5)).toBe("About 1 °F cooler");
    expect(coolerShortF(1.2, 0.5)).toBe("2 °F warmer");
    // Bronx 2, street trees and public land: −2.46 °F where new shade falls, −0.86 °F on average
    expect(coolerPhraseF(-1.366, 0.5)).toBe("About 2 °F cooler");
    expect(coolerShortF(-1.366, 0.5)).toBe("2 °F cooler");
    expect(degF(26)).toBe("79 °F");
  });

  it("gives a change under the cutoff as under 1 °F, never as a figure or as nothing", () => {
    expect(coolerPhraseF(-0.476, 0.5)).toBe("Under 1 °F cooler");
    expect(coolerShortF(-0.476, 0.5)).toBe("Under 1 °F cooler");
    expect(coolerShortF(0.3, 0.5)).toBe("Under 1 °F warmer");
    expect(coolerPhraseF(null, 0.5)).toBe("No change");
    expect(coolerShortF(0, 0.5)).toBe("No change");
  });

  it("puts shares in tens and says when they round the same", () => {
    expect(shareChange(0.31, 0.44)).toEqual({ today: "3 in 10", after: "4 in 10", same: false, more: true });
    expect(shareChange(0.41, 0.43)).toEqual({ today: "4 in 10", after: "4 in 10", same: true, more: true });
    expect(shareChange(0.41, 0.41).more).toBe(false);
    // 33% to 36% is not a jump from 3 in 10 to 4 in 10
    expect(shareChange(0.33, 0.36)).toMatchObject({ after: "4 in 10", same: true, more: true });
  });

  it("lists the switches as words", () => {
    expect(listWords(["Street-tree sites"])).toBe("street-tree sites");
    expect(listWords(["Street-tree sites", "Public land"])).toBe("street-tree sites and public land");
    expect(listWords(["A", "B", "C"])).toBe("a, b and c");
  });

  it("gives a change in a share as the two shares and the points between them", () => {
    expect(sharePoints(0.334, 0.361)).toEqual({ value: "33% → 36%", change: "3 points more than today" });
    expect(sharePoints(0.413, 0.432)).toEqual({ value: "41% → 43%", change: "2 points more than today" });
    expect(sharePoints(0.41, 0.42)).toEqual({ value: "41% → 42%", change: "1 point more than today" });
    // the points are the difference the reader sees, not the unrounded one (2.2 points here)
    expect(sharePoints(0.334, 0.356).change).toBe("3 points more than today");
    expect(sharePoints(0.36, 0.33)).toEqual({ value: "36% → 33%", change: "3 points less than today" });
  });

  it("shows one share when both round the same, and says whether it moved", () => {
    expect(sharePoints(0.5, 0.502)).toEqual({ value: "50%", change: "less than 1 point more than today" });
    expect(sharePoints(0.3, 0.3)).toEqual({ value: "30%", change: "no change from today" });
  });

  it("adds up the groups that share a planter, largest first", () => {
    const g = (id: string, who: string, trees: number) => ({ id, label: id, color: "#000", who, trees });
    // Bronx 2, street trees and public land
    const rows = planterRows([
      g("streets", "NYC Parks", 791),
      g("parks", "NYC Parks", 493),
      g("public_housing", "NYCHA", 68),
      g("schools_public", "Other City and public agencies", 2376),
      g("homes", "Homeowners and building owners", 0),
    ]);
    expect(rows.map((r) => [r.who, r.trees])).toEqual([
      ["Other City and public agencies", 2376],
      ["NYC Parks", 1284],
      ["NYCHA", 68],
    ]);
    expect(rows[1].parts.map((p) => p.id)).toEqual(["streets", "parks"]);
  });
});
