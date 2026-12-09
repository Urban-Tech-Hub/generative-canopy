export const int = (n: number) => Math.round(n).toLocaleString("en-US");
export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
export const pct0 = (p: number) => `${Math.round(p)}%`; // already a percentage
export const pct1 = (p: number) => `${p.toFixed(1)}%`; // already a percentage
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

/**
 * A change in felt temperature in °F for a broad public: "About 4 °F cooler". The about-the-same
 * threshold stays in °C, the unit the engine reports in.
 */
export function coolerPhraseF(changeC: number | null, aboutTheSameC: number): string {
  if (changeC === null || Math.abs(changeC) < aboutTheSameC) return "About the same";
  const n = Math.max(1, Math.round(Math.abs(deltaF(changeC))));
  return `About ${n} °F ${changeC < 0 ? "cooler" : "warmer"}`;
}

/** As coolerPhraseF, short enough for a table cell: "4 °F cooler", "Same". */
export function coolerShortF(changeC: number | null, aboutTheSameC: number): string {
  if (changeC === null || Math.abs(changeC) < aboutTheSameC) return "Same";
  return `${Math.max(1, Math.round(Math.abs(deltaF(changeC))))} °F ${changeC < 0 ? "cooler" : "warmer"}`;
}

/** A change in °F with °C beside it, signed: "−3.6 °F (−2.0 °C)". */
export function changeFC(changeC: number | null): string {
  if (changeC === null) return "–";
  const sign = (v: number) => (v > 0 ? "+" : v < 0 ? "−" : "");
  return `${sign(changeC)}${Math.abs(deltaF(changeC)).toFixed(1)} °F (${sign(changeC)}${Math.abs(changeC).toFixed(1)} °C)`;
}

/** A count said the way a person would: exact below 100, then to the nearest 10, then 100. */
export function about(n: number): string {
  const r = n < 100 ? Math.round(n) : n < 1000 ? Math.round(n / 10) * 10 : Math.round(n / 100) * 100;
  return int(r);
}
