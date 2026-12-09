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
