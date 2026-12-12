// Colors from the landing page (site/index.html), so the tool reads as the same project.

export type RGB = [number, number, number];
export type RGBA = [number, number, number, number];

export function hex(h: string, alpha = 255): RGBA {
  const s = h.replace("#", "");
  return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16), alpha];
}

export const C = {
  bg: "#f6f8f6",
  paper: "#fbfcfb",
  text: "#14120f",
  canopy: "#6bc43a", // new canopy at mature size
  canopyText: "#2a6f10", // today's canopy
  sun: "#e8b54a", // sidewalk in sun
  sunText: "#7a5209",
  shaded: "#0072b2", // sidewalk in shade
  priority: "#cc79a7", // sidewalks near a priority place
  gain: "#0072b2", // sidewalk that gains shade (change view)
  newShade: "#009e73", // the Shade view: sidewalk the new trees shade, over today's sun and shade
  change: "#ffcf1a", // the new trees in a change view: the one highlight color on a muted scene
  cooler: "#1f5f9e", // felt heat: cooler (change view)
  todayCanopyGhost: "#7d877d", // today's canopy see-through on a muted scene (shade and heat change views): darker than the solid muted gray so it still reads
  todayCanopyKey: "#b3bab3", // today's canopy in the legend, once new trees are on the map: the gray the crowns read as in all four views
  todayCanopyMuted: "#cdd3cd", // today's canopy in the who-plants view: pale, so the gray "other" categories stay distinct
  outside: "#e3e6e3", // buildings and trees in the 300 m buffer: context, not part of the district
  water: "#dfe5e8", // behind everything, once the surrounding city is drawn
  cityLand: "#e7e9e7", // the surrounding city: land, parks and streets, flat and quiet
  cityPark: "#dfe6da",
  cityStreet: "#cfd3cf",
  subway: "#a9b3c6", // subway lines behind the maps: faint, but cooler and darker than the streets
  road: "#e2e5e2",
  sidewalk: "#d3d8d3",
  plaza: "#dde1dd",
  park: "#d9ead0",
  building: "#f4f5f3",
  boundary: "#565b55", // the district outline: a mid gray, so it frames without dominating
};


/** Felt heat, cooler to hotter (the landing page's .heatscale gradient). */
export const HEAT_STOPS = ["#3a6fa8", "#8ab6d6", "#f3e3a3", "#f2a766", "#d6542b"];

function lerp(a: RGBA, b: RGBA, t: number): RGBA {
  return [0, 1, 2, 3].map((i) => Math.round(a[i] + (b[i] - a[i]) * t)) as RGBA;
}

/** 256-entry RGBA lookup table, flattened. */
export type Lut = Uint8ClampedArray;

function lut(f: (t: number) => RGBA): Lut {
  const out = new Uint8ClampedArray(256 * 4);
  for (let v = 0; v < 256; v++) out.set(f(v / 255), v * 4);
  return out;
}

/** Sidewalk shade 0..1: sun yellow to shade blue. Partial shade (under one crown) sits between. */
export const SHADE_LUT = lut((s) => {
  const t = Math.min(1, Math.max(0, (s - 0.15) / 0.7));
  return lerp(hex(C.sun), hex(C.shaded), t * t * (3 - 2 * t));
});

/** Felt heat 0..1 on the five-stop scale, slightly transparent like the mock-up. */
export const HEAT_LUT = lut((v) => {
  const stops = HEAT_STOPS.map((h) => hex(h, 215));
  const x = v * (stops.length - 1);
  const i = Math.min(stops.length - 2, Math.floor(x));
  return lerp(stops[i], stops[i + 1], x - i);
});

export const HEAT_CSS_GRADIENT = `linear-gradient(90deg, ${HEAT_STOPS.map((c, i) => `${c} ${i * 25}%`).join(", ")})`;

/** Change in felt heat, 0 = no change (nothing drawn) .. 1 = heatDisplay.changeScaleC cooler. */
export const COOLER_LUT = lut((t) => (t <= 0 ? [0, 0, 0, 0] : lerp(hex("#c9d6e2", 150), hex(C.cooler, 240), Math.sqrt(t))));

export const COOLER_CSS_GRADIENT = `linear-gradient(90deg, #e6ebe6, #c9d6e2 12%, ${C.cooler})`;
