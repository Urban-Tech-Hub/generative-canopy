export const int = (n: number) => Math.round(n).toLocaleString("en-US");
export const pct = (x: number, digits = 0) => `${(x * 100).toFixed(digits)}%`;
export const pct1 = (p: number) => `${p.toFixed(1)}%`; // already a percentage
export const acres = (m2: number) => `${int(m2 / 4046.86)} acres`;
export const sqft = (m2: number) => `${int(m2 * 10.7639)} sq ft`;

export function engineLabel(kind: "shade" | "heat", name: string): string {
  const labels: Record<string, string> = {
    geometric: "geometric stand-in (synthetic)",
    "technion-drop": "Technion shade model (dropped files)",
    standin: "stand-in for Infrared.City (synthetic)",
    surrogate: "fast surrogate, trained on precomputed heat runs",
    infrared: "Infrared.City",
  };
  return labels[name] ?? `${kind} engine “${name}”`;
}
