// Symbols for the priority places: a white pictogram on a black disc, one per kind of place.
// The same path data draws the map pins (one image holding them all, built in the browser, so
// the page fetches nothing extra) and the legend (inline SVG).

/** Pictograms on a 24 x 24 box, centered on (12, 12). `fill` uses the even-odd rule, so shapes inside shapes are cut out. */
export const PLACE_GLYPHS: Record<string, { fill?: string; stroke?: string }> = {
  bus_stop: {
    fill:
      "M8.6 5.8h6.8a1.6 1.6 0 0 1 1.6 1.6v8.1H7V7.4a1.6 1.6 0 0 1 1.6-1.6Z M8.5 7.6h7v3.6h-7Z " +
      "M8.3 12.7h1.8v1.3H8.3Z M13.9 12.7h1.8v1.3h-1.8Z M7.9 15.5h2.2v2.2H7.9Z M13.9 15.5h2.2v2.2h-2.2Z",
  },
  subway_entrance: {
    fill:
      "M10 5.2h4a3 3 0 0 1 3 3v6a1.8 1.8 0 0 1-1.8 1.8H8.8A1.8 1.8 0 0 1 7 14.2v-6a3 3 0 0 1 3-3Z M8.7 8h6.6v3.3H8.7Z " +
      "M8.7 13.5a.9.9 0 1 0 1.8 0a.9.9 0 1 0-1.8 0Z M13.5 13.5a.9.9 0 1 0 1.8 0a.9.9 0 1 0-1.8 0Z " +
      "M9.1 16.6h1.6l-1.5 2.2H7.6Z M13.3 16.6h1.6l1.5 2.2h-1.6Z",
  },
  school: {
    fill: "M12 5.6 4.6 9.6 12 13.6l7.4-4Z M7.6 12.7v2.9c0 1 2 2.1 4.4 2.1s4.4-1.1 4.4-2.1v-2.9L12 15.1Z M18.3 10.4h1v4.3h-1Z",
  },
  older_adult_center: {
    fill: "M9.3 6.7a1.8 1.8 0 1 0 3.6 0a1.8 1.8 0 1 0-3.6 0Z",
    stroke: "M11.1 9.6v4.7 M11.1 14.3l-1.9 4.2 M11.1 14.3l1.7 4.2 M11.1 10.6l3.5 1.9 M15.2 12.2v6.3",
  },
  health_library: {
    fill: "M10.1 6h3.8v4.1H18v3.8h-4.1V18h-3.8v-4.1H6v-3.8h4.1Z",
  },
  public_housing: {
    fill:
      "M7.8 5.4h8.4v13.2H7.8Z M9.5 7.1h1.9v1.8H9.5Z M12.6 7.1h1.9v1.8h-1.9Z M9.5 10.3h1.9v1.8H9.5Z M12.6 10.3h1.9v1.8h-1.9Z " +
      "M9.5 13.5h1.9v1.8H9.5Z M12.6 13.5h1.9v1.8h-1.9Z M11 16.5h2v2.1h-2Z",
  },
};

/** For a kind of place with no pictogram of its own: a plain dot. */
export const FALLBACK_GLYPH = { fill: "M9 12a3 3 0 1 0 6 0a3 3 0 1 0-6 0Z" };

export function placeGlyph(id: string): { fill?: string; stroke?: string } {
  return PLACE_GLYPHS[id] ?? FALLBACK_GLYPH;
}

const CELL = 64; // pixels per symbol in the image; pins are drawn at about a third of this
const DISC = "#1c1f1c";
const INK = "#ffffff";

export interface PlaceIcons {
  image: ImageData;
  mapping: Record<string, { x: number; y: number; width: number; height: number; mask: boolean }>;
}

let cache: { key: string; icons: PlaceIcons } | null = null;

/** One image with a pin for each kind of place, and where each sits in it. */
export function placeIcons(ids: string[]): PlaceIcons | null {
  const key = ids.join();
  if (cache?.key === key) return cache.icons;
  const canvas = document.createElement("canvas");
  canvas.width = CELL * Math.max(1, ids.length);
  canvas.height = CELL;
  const g = canvas.getContext("2d");
  if (!g) return null;
  const mapping: PlaceIcons["mapping"] = {};
  ids.forEach((id, i) => {
    const glyph = placeGlyph(id);
    g.save();
    g.translate(i * CELL + CELL / 2, CELL / 2);
    g.beginPath();
    g.arc(0, 0, CELL / 2 - 2, 0, 2 * Math.PI);
    g.fillStyle = INK; // a white rim keeps a pin legible over trees and buildings
    g.fill();
    g.beginPath();
    g.arc(0, 0, CELL / 2 - 6, 0, 2 * Math.PI);
    g.fillStyle = DISC;
    g.fill();
    const k = ((CELL - 12) / 24) * 0.92;
    g.scale(k, k);
    g.translate(-12, -12);
    g.fillStyle = INK;
    g.strokeStyle = INK;
    g.lineWidth = 1.7;
    g.lineCap = "round";
    g.lineJoin = "round";
    if (glyph.fill) g.fill(new Path2D(glyph.fill), "evenodd");
    if (glyph.stroke) g.stroke(new Path2D(glyph.stroke));
    g.restore();
    mapping[id] = { x: i * CELL, y: 0, width: CELL, height: CELL, mask: false };
  });
  const icons = { image: g.getImageData(0, 0, canvas.width, canvas.height), mapping };
  cache = { key, icons };
  return icons;
}
