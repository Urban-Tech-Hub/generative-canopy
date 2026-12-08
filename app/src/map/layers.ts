// deck.gl layers for one district, in the style of the landing-page renderings (after Tree
// Folio NYC): pale extruded buildings, round tree crowns at mature size, sidewalks colored by
// sun and shade, a 10 m felt-heat grid, and land colored by who would plant it.
//
// Everything is drawn in meter offsets from the district origin (COORDINATE_SYSTEM.METER_OFFSETS),
// which is how the pipeline stores coordinates.

import { COORDINATE_SYSTEM, type Layer, type PickingInfo } from "@deck.gl/core";
import { BitmapLayer, LineLayer, PathLayer, ScatterplotLayer, SolidPolygonLayer, TextLayer } from "@deck.gl/layers";
import { C, hex, type RGBA } from "../lib/colors";
import { gridBounds, linePath, outlinePaths, polygons, type PolyRecord } from "../lib/geom";
import { pixelOffsets } from "../lib/raster";
import type { AppConfig, DistrictData, ResultArrays, View } from "../lib/types";
import type { Mode } from "../state/url";

const FLAT = { depthCompare: "always", depthWriteEnabled: false } as const;

/** Per-district geometry decoded once. */
export interface Prepared {
  origin: [number, number, number];
  ground: Record<"road" | "sidewalk" | "plaza" | "park", PolyRecord[]>;
  buildings: PolyRecord<{ h: number }>[];
  lots: PolyRecord<{ who: number }>[];
  boundary: [number, number][][];
  trees: { n: number; pos3d: Float32Array; pos2d: Float32Array; radius: Float32Array; trunk: Float32Array };
  pins: { t: number; l: number; x: number; y: number }[]; // t = priority slider index, l = place layer index
  placeLines: { t: number; path: [number, number][] }[];
  placePolys: PolyRecord<{ t: number }>[];
  swOffsets: Uint32Array;
  heatOffsets: Uint32Array;
  swRgba: Uint8ClampedArray<ArrayBuffer>;
  heatRgba: Uint8ClampedArray<ArrayBuffer>;
  bounds2: [number, number, number, number];
  bounds10: [number, number, number, number];
}

const prepared = new WeakMap<DistrictData, Prepared>();

/** Index of the who-plants group (the six on the map) for each land class id. */
function groupOfLandClass(cfg: AppConfig): Map<string, number> {
  const out = new Map<string, number>();
  for (const lc of cfg.landClasses) out.set(lc.id, cfg.whoGroups.findIndex((g) => g.members.includes(lc.whoPlants)));
  return out;
}

/** For each priority component (bit k in the district data), the slider that gathers it, or -1. */
export function sliderOfComponent(cfg: AppConfig, components: string[]): number[] {
  return components.map((c) => cfg.priorities.findIndex((p) => p.components.includes(c)));
}

/** Bit mask over priority components for the sliders that are switched on. */
export function activeComponentMask(cfg: AppConfig, positions: Record<string, number>): number {
  let mask = 0;
  cfg.priorityComponents.forEach((c, k) => {
    const slider = cfg.priorities.find((p) => p.components.includes(c.id));
    if (slider && (positions[slider.id] ?? 0) > 0) mask |= 1 << k;
  });
  return mask;
}

export function prepare(cfg: AppConfig, d: DistrictData): Prepared {
  let p = prepared.get(d);
  if (p) return p;
  const m = d.meta;
  const group = groupOfLandClass(cfg);
  const lotWho = d.lots.classes.map((cls) => group.get(cls) ?? -1);
  const slider = sliderOfComponent(cfg, d.places.components);

  const n = d.trees.x.length;
  const pos3d = new Float32Array(n * 3);
  const pos2d = new Float32Array(n * 3);
  const radius = new Float32Array(n);
  const trunk = new Float32Array(n * 6);
  for (let i = 0; i < n; i++) {
    const x = d.trees.x[i] / 10, y = d.trees.y[i] / 10;
    const r = Math.max(1, d.trees.r[i] / 10);
    const h = Math.max(2 * r, d.trees.h[i] / 10);
    pos3d.set([x, y, h - r], i * 3);
    pos2d.set([x, y, 0], i * 3);
    radius[i] = r;
    trunk.set([x, y, 0, x, y, h - 1.6 * r], i * 6);
  }

  const pins: Prepared["pins"] = [];
  const placeLines: Prepared["placeLines"] = [];
  const placeFeatures: { t: number; mp: number[][][] }[] = [];
  for (const f of d.places.features) {
    const t = f.t >= 0 ? slider[f.t] : -1;
    if (t < 0) continue; // overlay-only layers are left off the map to keep it calm
    pins.push({ t, l: f.l, x: f.pin[0] / 10, y: f.pin[1] / 10 });
    for (const l of f.lines ?? []) placeLines.push({ t, path: linePath(l) });
    if (f.polys) placeFeatures.push({ t, mp: f.polys });
  }

  p = {
    origin: [m.origin.lon, m.origin.lat, 0],
    ground: {
      road: polygons(d.ground.road, () => ({})),
      sidewalk: polygons(d.ground.sidewalk, () => ({})),
      plaza: polygons(d.ground.plaza, () => ({})),
      park: polygons(d.ground.park, () => ({})),
    },
    buildings: polygons(d.buildings.p, (i) => ({ h: d.buildings.h[i] })),
    lots: polygons(d.lots.p, (i) => ({ who: lotWho[d.lots.c[i]] })),
    boundary: outlinePaths(m.boundary),
    trees: { n, pos3d, pos2d, radius, trunk },
    pins,
    placeLines,
    placePolys: polygons(placeFeatures.map((f) => f.mp), (i) => ({ t: placeFeatures[i].t })),
    swOffsets: pixelOffsets(d.sidewalk, m.grid2),
    heatOffsets: pixelOffsets(d.heatCells, m.grid10),
    swRgba: new Uint8ClampedArray(m.grid2.nx * m.grid2.ny * 4),
    heatRgba: new Uint8ClampedArray(m.grid10.nx * m.grid10.ny * 4),
    bounds2: gridBounds(m.grid2),
    bounds10: gridBounds(m.grid10),
  };
  prepared.set(d, p);
  return p;
}

/** New trees from a scenario, as binary attributes. */
export interface NewTrees {
  n: number;
  pos3d: Float32Array;
  pos2d: Float32Array;
  radius: Float32Array;
  trunk: Float32Array;
  whoColor: Uint8Array; // RGBA per tree, by who controls the land
}

const newTreeCache = new WeakMap<ResultArrays, NewTrees>();

export function newTrees(cfg: AppConfig, r: ResultArrays): NewTrees {
  let t = newTreeCache.get(r);
  if (t) return t;
  const s = r.sites;
  const n = s.x.length;
  const pos3d = new Float32Array(n * 3);
  const pos2d = new Float32Array(n * 3);
  const radius = new Float32Array(n);
  const trunk = new Float32Array(n * 6);
  const whoColor = new Uint8Array(n * 4);
  const group = groupOfLandClass(cfg);
  const clsColor = s.classes.map((cls) => hex(cfg.whoGroups[group.get(cls) ?? -1]?.color ?? "#8a8f8a", 235));
  for (let i = 0; i < n; i++) {
    const x = s.x[i] / 10, y = s.y[i] / 10;
    const rr = s.crownDiameterM[s.size[i]] / 2;
    const h = s.heightM[s.size[i]];
    pos3d.set([x, y, h - rr], i * 3);
    pos2d.set([x, y, 0], i * 3);
    radius[i] = rr;
    trunk.set([x, y, 0, x, y, h - 1.6 * rr], i * 6);
    whoColor.set(clsColor[s.cls[i]], i * 4);
  }
  t = { n, pos3d, pos2d, radius, trunk, whoColor };
  newTreeCache.set(r, t);
  return t;
}

export interface LayerContext {
  cfg: AppConfig;
  d: DistrictData;
  p: Prepared;
  mode: Mode;
  view: View;
  sidewalkImage: ImageData | null;
  heatImage: ImageData | null;
  fresh: NewTrees | null; // null while results load, or when showing today
  activeTypes: Set<number>; // priority sliders that are switched on
}

export function buildLayers(ctx: LayerContext): Layer[] {
  const { cfg, p, mode, fresh } = ctx;
  const coords = { coordinateSystem: COORDINATE_SYSTEM.METER_OFFSETS, coordinateOrigin: p.origin };
  const layers: Layer[] = [];

  const ground = (id: keyof Prepared["ground"], color: RGBA) =>
    new SolidPolygonLayer<PolyRecord>({
      id: `ground-${id}`,
      ...coords,
      data: p.ground[id],
      getPolygon: (r) => r.polygon as never,
      positionFormat: "XY",
      getFillColor: color,
      parameters: FLAT,
    });

  layers.push(ground("park", hex(C.park)), ground("plaza", hex(C.plaza)), ground("road", hex(C.road)));

  if (mode === "who") {
    layers.push(
      new SolidPolygonLayer<PolyRecord<{ who: number }>>({
        id: "lots-who",
        ...coords,
        data: p.lots,
        getPolygon: (r) => r.polygon as never,
        positionFormat: "XY",
        getFillColor: (r) => (r.props.who >= 0 ? hex(cfg.whoGroups[r.props.who].color, 70) : [0, 0, 0, 0]),
        parameters: FLAT,
        updateTriggers: { getFillColor: cfg.whoGroups.map((w) => w.color).join() },
      }),
    );
  }

  if (mode === "priorities") {
    layers.push(
      new SolidPolygonLayer<PolyRecord<{ t: number }>>({
        id: "place-areas",
        ...coords,
        data: p.placePolys,
        getPolygon: (r) => r.polygon as never,
        positionFormat: "XY",
        getFillColor: (r) => hex(C.priority, ctx.activeTypes.has(r.props.t) ? 60 : 18),
        parameters: FLAT,
        updateTriggers: { getFillColor: [...ctx.activeTypes].join() },
      }),
    );
  }

  if (ctx.sidewalkImage && (mode === "shade" || mode === "priorities")) {
    layers.push(
      new BitmapLayer({
        id: "sidewalks",
        ...coords,
        image: ctx.sidewalkImage,
        bounds: p.bounds2,
        textureParameters: { minFilter: "linear", magFilter: "linear" }, // softer edges on 2 m cells,
        parameters: FLAT,
      }),
    );
  } else {
    layers.push(ground("sidewalk", hex(C.sidewalk)));
  }

  if (ctx.heatImage && mode === "heat") {
    layers.push(
      new BitmapLayer({
        id: "heat",
        ...coords,
        image: ctx.heatImage,
        bounds: p.bounds10,
        textureParameters: { minFilter: "nearest", magFilter: "nearest" },
        parameters: FLAT,
      }),
    );
  }

  if (mode === "priorities") {
    layers.push(
      new PathLayer<{ t: number; path: [number, number][] }>({
        id: "place-lines",
        ...coords,
        data: p.placeLines,
        getPath: (r) => r.path,
        getColor: (r) => hex(C.text, ctx.activeTypes.has(r.t) ? 150 : 40),
        getWidth: 2,
        widthUnits: "meters",
        widthMinPixels: 1,
        parameters: FLAT,
        updateTriggers: { getColor: [...ctx.activeTypes].join() },
      }),
    );
  }

  layers.push(
    new PathLayer({
      id: "boundary",
      ...coords,
      data: p.boundary,
      getPath: (r: [number, number][]) => r,
      getColor: hex(C.boundary, 150),
      getWidth: 1.5,
      widthUnits: "pixels",
      parameters: FLAT,
    }),
  );

  layers.push(
    new SolidPolygonLayer<PolyRecord<{ h: number }>>({
      id: "buildings",
      ...coords,
      data: p.buildings,
      getPolygon: (r) => r.polygon as never,
      positionFormat: "XY",
      extruded: true,
      getElevation: (r) => r.props.h,
      getFillColor: hex(C.building),
      material: { ambient: 0.55, diffuse: 0.55, shininess: 8, specularColor: [40, 40, 40] },
      pickable: true,
    }),
  );

  // Today's canopy, then the new trees at mature size
  const todayColor = mode === "who" ? hex(C.todayCanopyMuted, 190) : hex(C.canopyText, 225);
  layers.push(...treeLayers("trees-today", coords, p.trees, todayColor, null));
  if (fresh) {
    // in a change view the new crowns step back so what changes under them can be read
    const color = mode === "who" ? null : hex(C.canopy, ctx.view === "change" && mode !== "priorities" ? 70 : 240);
    layers.push(...treeLayers("trees-new", coords, fresh, color ?? [0, 0, 0, 0], color ? null : fresh.whoColor));
  }

  if (mode === "priorities") {
    const pins = p.pins;
    layers.push(
      new ScatterplotLayer<Prepared["pins"][number]>({
        id: "pins",
        ...coords,
        data: pins,
        getPosition: (r) => [r.x, r.y, 0],
        radiusUnits: "pixels",
        getRadius: 9,
        stroked: true,
        getLineColor: [255, 255, 255, 230],
        lineWidthUnits: "pixels",
        getLineWidth: 1.5,
        getFillColor: (r) => hex(C.text, ctx.activeTypes.has(r.t) ? 235 : 70),
        billboard: true,
        pickable: true,
        parameters: { depthCompare: "always" },
        updateTriggers: { getFillColor: [...ctx.activeTypes].join() },
      }),
      new TextLayer<Prepared["pins"][number]>({
        id: "pin-numbers",
        ...coords,
        data: pins,
        getPosition: (r) => [r.x, r.y, 0],
        getText: (r) => String(r.t + 1),
        getSize: 11,
        getColor: (r) => [246, 248, 246, ctx.activeTypes.has(r.t) ? 255 : 120],
        fontFamily: '"Helvetica Neue", Arial, Helvetica, sans-serif',
        fontWeight: 700,
        characterSet: "123456789",
        parameters: { depthCompare: "always" },
        updateTriggers: { getColor: [...ctx.activeTypes].join() },
      }),
    );
  }
  return layers;
}

function treeLayers(
  id: string,
  coords: object,
  t: { n: number; pos3d: Float32Array; pos2d: Float32Array; radius: Float32Array; trunk: Float32Array },
  color: RGBA,
  colors: Uint8Array | null,
): Layer[] {
  const out: Layer[] = [];
  {
    out.push(
      new LineLayer({
        id: `${id}-trunks`,
        ...coords,
        data: {
          length: t.n,
          attributes: {
            getSourcePosition: { value: t.trunk, size: 3, stride: 24, offset: 0 },
            getTargetPosition: { value: t.trunk, size: 3, stride: 24, offset: 12 },
          },
        },
        getColor: [92, 80, 66, 200],
        getWidth: 1.2,
        widthUnits: "pixels",
      }),
    );
  }
  out.push(
    new ScatterplotLayer({
      id,
      ...coords,
      data: {
        length: t.n,
        attributes: {
          getPosition: { value: t.pos3d, size: 3 },
          getRadius: { value: t.radius, size: 1 },
          ...(colors ? { getFillColor: { value: colors, size: 4, normalized: true } } : {}),
        },
      },
      ...(colors ? {} : { getFillColor: color }),
      radiusUnits: "meters",
      stroked: true,
      getLineColor: [255, 255, 255, colors || color[3] > 200 ? 90 : 0],
      lineWidthUnits: "pixels",
      getLineWidth: 0.6,
      billboard: true,
      pickable: true,
      updateTriggers: { getFillColor: colors ? "who" : color.join() },
    }),
  );
  return out;
}

export function tooltip(cfg: AppConfig, d: DistrictData | null, r: ResultArrays | null) {
  return ({ layer, index, object }: PickingInfo): { text: string } | null => {
    if (!layer || index < 0) return null;
    const id = layer.id;
    if (id === "trees-new" && r) {
      const s = r.sites;
      const cls = cfg.landClasses.find((l) => l.id === s.classes[s.cls[index]]);
      const who = cfg.whoPlants.find((w) => w.id === cls?.whoPlants);
      const size = cfg.treeSizes[s.size[index]];
      return {
        text: `New tree${cfg.synthetic ? " (synthetic placement)" : ""}\n${size?.label ?? s.sizes[s.size[index]]}: ${size?.crownDiameterM} m crown at maturity\n${cls?.label ?? ""}\nWho would plant: ${who?.whoWouldPlant ?? ""}`,
      };
    }
    if (id === "trees-today" && d) {
      return { text: `Tree today\nabout ${Math.round(d.trees.h[index] / 10)} m tall, ${Math.round((2 * d.trees.r[index]) / 10)} m crown` };
    }
    if (id === "buildings" && object) {
      return { text: `Building, about ${Math.round((object as PolyRecord<{ h: number }>).props.h)} m tall` };
    }
    if (id === "pins" && object) {
      const o = object as { t: number; l: number };
      const layer = cfg.placeLayers.find((x) => x.id === d?.places.layers[o.l]);
      if (!layer) return null;
      const source = d?.meta.placeSources?.[layer.id] ?? layer.source ?? "";
      const kind = source.startsWith("fetched") ? "" : source.startsWith("synthetic") ? " (synthetic location)" : " (approximate location)";
      return { text: `${layer.label}${kind}\nPriority: ${cfg.priorities[o.t]?.label ?? ""}` };
    }
    return null;
  };
}
