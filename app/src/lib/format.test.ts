import { describe, expect, it } from "vitest";
import { dollarRange, dollars } from "./format";

describe("money", () => {
  it("rounds to two figures, in millions or thousands", () => {
    expect(dollars(84_300_000)).toBe("$84 million");
    expect(dollars(1_640_000)).toBe("$1.6 million");
    expect(dollars(233_000_000)).toBe("$230 million");
    expect(dollars(1_234_000_000)).toBe("$1,230 million");
    expect(dollars(999_600)).toBe("$1 million");
    expect(dollars(423_000)).toBe("$420,000");
    expect(dollars(42_400)).toBe("$42,000");
  });

  it("gives a range once, with one unit where both ends share it", () => {
    expect(dollarRange(51_000_000, 233_000_000)).toBe("$51 to 230 million");
    expect(dollarRange(900_000, 2_100_000)).toBe("$900,000 to $2.1 million");
    expect(dollarRange(120_000, 480_000)).toBe("$120,000 to $480,000");
    expect(dollarRange(3_940_000, 3_960_000)).toBe("$3.9 to 4 million");
    expect(dollarRange(84_100_000, 84_300_000)).toBe("$84 million");
  });
});
