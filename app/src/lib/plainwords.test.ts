import { describe, expect, it } from "vitest";
import { about, changeFC, coolerPhraseF, coolerShortF, degF } from "./format";
import { listWords, shareChange, shareRise } from "./headlines";

describe("figures for a broad public", () => {
  it("rounds counts the way a person says them", () => {
    expect(about(47)).toBe("47");
    expect(about(791)).toBe("790");
    expect(about(3728)).toBe("3,700");
    expect(about(36465)).toBe("36,500");
  });

  it("says heat in °F, keeping the about-the-same threshold in °C", () => {
    expect(coolerPhraseF(-2.1, 0.5)).toBe("About 4 °F cooler");
    expect(coolerPhraseF(-0.3, 0.5)).toBe("About the same");
    expect(coolerPhraseF(-0.5, 0.5)).toBe("About 1 °F cooler");
    expect(coolerPhraseF(null, 0.5)).toBe("About the same");
    expect(coolerShortF(1.2, 0.5)).toBe("2 °F warmer");
    expect(degF(26)).toBe("79 °F");
    expect(changeFC(-2)).toBe("−3.6 °F (−2.0 °C)");
    expect(changeFC(null)).toBe("–");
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

  it("gives a rise in a share as a percent increase over today", () => {
    expect(shareRise(0.33, 0.36).words).toBe("+9%");
    expect(shareRise(0.41, 0.43).words).toBe("+5%");
    expect(shareRise(0.5, 0.502).words).toBe("+0.4%");
    expect(shareRise(0.3, 0.3)).toEqual({ relative: 0, words: "No change" });
    expect(shareRise(0.004, 0.02)).toEqual({ relative: null, words: "+1.6 points" });
  });
});
