export const int = (n: number) => Math.round(n).toLocaleString("en-US");
export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
export const pct0 = (p: number) => `${Math.round(p)}%`; // already a percentage
export const pct1 = (p: number) => `${p.toFixed(1)}%`; // already a percentage
/** Dollars rounded to what a screening estimate supports: two figures, in millions or thousands. */
function roundMoney(x: number): { n: number; unit: string } {
  if (x >= 999_500) {
    const m = x / 1e6;
    return { n: m >= 100 ? Math.round(m / 10) * 10 : m >= 10 ? Math.round(m) : Math.round(m * 10) / 10, unit: " million" };
  }
  return { n: x >= 100_000 ? Math.round(x / 10_000) * 10_000 : Math.round(x / 1000) * 1000, unit: "" };
}

/** "$84 million", "$1.6 million", "$420,000". */
export function dollars(x: number): string {
  const { n, unit } = roundMoney(x);
  return `$${n.toLocaleString("en-US")}${unit}`;
}

/** A low and a high as one range: "$51 to 230 million", "$900,000 to $2.1 million"; one figure when they round the same. */
export function dollarRange(low: number, high: number): string {
  const a = roundMoney(low);
  const b = roundMoney(high);
  if (a.n === b.n && a.unit === b.unit) return dollars(low);
  if (a.unit === b.unit && a.unit) return `$${a.n.toLocaleString("en-US")} to ${b.n.toLocaleString("en-US")}${b.unit}`;
  return `${dollars(low)} to ${dollars(high)}`;
}

export const acres = (m2: number) => `${int(m2 / 4046.86)} acres`;

/** A share as "6 in 10": plain enough to say aloud at a board meeting. */
export function inTen(share: number): string {
  const n = Math.round(share * 10);
  if (n <= 0) return share > 0 ? "Fewer than 1 in 10" : "None";
  if (n >= 10) return share < 1 ? "Nearly all" : "All";
  return `${n} in 10`;
}

/** A change in felt temperature, rounded to what a screening estimate supports. Negative is cooler. */
export function coolerPhrase(changeC: number | null, aboutTheSameC: number): string {
  if (changeC === null || Math.abs(changeC) < aboutTheSameC) return "About the same";
  const n = Math.max(1, Math.round(Math.abs(changeC)));
  return `About ${n} °C ${changeC < 0 ? "cooler" : "warmer"}`;
}

/** The same rounding as coolerPhrase, short enough for a table cell: "3 °C cooler", "About the same". */
export function coolerShort(changeC: number | null, aboutTheSameC: number): string {
  if (changeC === null || Math.abs(changeC) < aboutTheSameC) return "About the same";
  return `${Math.max(1, Math.round(Math.abs(changeC)))} °C ${changeC < 0 ? "cooler" : "warmer"}`;
}

export function engineLabel(kind: "shade" | "heat", name: string): string {
  const labels: Record<string, string> = {
    geometric: "geometric stand-in (synthetic)",
    "technion-drop": "Technion shade model (dropped files)",
    standin: "stand-in for Infrared.city (synthetic)",
    infrared: "Infrared.city",
  };
  return labels[name] ?? `${kind} engine “${name}”`;
}

/** Config text points readers to About the data; shown inside About the data, that pointer is dropped. */
export function inAbout(text: string): string {
  return text.replace(/\s*\(see About the data\)/gi, "");
}

/** A temperature difference in °F, from °C. */
export const deltaF = (c: number) => c * 1.8;

/** A temperature in °F, from °C, rounded: "93 °F". */
export const degF = (c: number) => `${Math.round(c * 1.8 + 32)} °F`;

/** Changes smaller than this (°C) are no change at all, not a small one. */
const NO_CHANGE_C = 0.005;

/**
 * A change in felt temperature in whole °F, the same words in the topic and in every table:
 * "2 °F cooler". A change under the cutoff (`smallC`, in °C, the unit the engine reports in) is
 * given as "Under 1 °F cooler", never as a figure, so a small change is not printed in one place
 * and called nothing in another.
 */
export function coolerShortF(changeC: number | null, smallC: number): string {
  if (changeC === null || Math.abs(changeC) < NO_CHANGE_C) return "No change";
  const way = changeC < 0 ? "cooler" : "warmer";
  if (Math.abs(changeC) < smallC) return `Under ${Math.max(1, Math.ceil(deltaF(smallC)))} °F ${way}`;
  return `${Math.max(1, Math.round(Math.abs(deltaF(changeC))))} °F ${way}`;
}

/** As coolerShortF, for a headline: "About 4 °F cooler". Small changes and none read the same as there. */
export function coolerPhraseF(changeC: number | null, smallC: number): string {
  const short = coolerShortF(changeC, smallC);
  return changeC === null || Math.abs(changeC) < smallC ? short : `About ${short}`;
}

/** A count said the way a person would: exact below 100, then to the nearest 10, then 100. */
export function about(n: number): string {
  const r = n < 100 ? Math.round(n) : n < 1000 ? Math.round(n / 10) * 10 : Math.round(n / 100) * 100;
  return int(r);
}
