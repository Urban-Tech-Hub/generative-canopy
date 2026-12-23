// deck.gl layers for one district, in the style of the landing-page renderings (after Tree
// Folio NYC): pale extruded buildings, tree crowns as shaded spheres, sidewalks colored by
// sun and shade, a 10 m felt-heat grid, and land colored by who would plant it.
//
// Everything is drawn in meter offsets from the district origin (COORDINATE_SYSTEM.METER_OFFSETS),
// which is how the pipeline stores coordinates.

import { COORDINATE_SYSTEM, type Layer, type PickingInfo } from "@deck.gl/core";
import { BitmapLayer, IconLayer, LineLayer, PathLayer, ScatterplotLayer, SolidPolygonLayer } from "@deck.gl/layers";
import { C, hex, type RGBA } from "../lib/colors";
import { gridBounds, linePath, outlinePaths, polygons, type PolyRecord } from "../lib/geom";
import { newTreeLines } from "../lib/headlines";
import { fringePairs, pixelOffsets } from "../lib/raster";
import { placeIcons } from "./icons";
import { ShadedPolygonLayer } from "./ShadedPolygonLayer";
import type { AppConfig, DistrictData, ResultArrays, View } from "../lib/types";
import { byLand, type Mode } from "../state/url";

const FLAT = { depthCompare: "always", depthWriteEnabled: false } as const;

/** Per-district geometry decoded once. */
export interface Prepared {
  origin: [number, number, number];
  ground: Record<"road" | "sidewalk" | "plaza" | "park", PolyRecord[]>;
  buildings: PolyRecord<{ h: number; inside: boolean }>[];
  lots: PolyRecord<{ who: number }>[];
  boundary: [number, number][][];
  city: { land: PolyRecord[]; focus: PolyRecord[]; buffer: PolyRecord[]; parks: PolyRecord[]; streets: { path: [number, number][]; a: number; m: number }[]; subwayIn: [number, number][][]; subwayOut: [number, number][][] } | null;
  /** Today's trees: those inside the district line, and those in the buffer (drawn pale). src = index in the district's tree list. */
  trees: { inside: TreeSet & { src: Uint32Array }; outside: TreeSet & { src: Uint32Array } };
  /** The same trees at their simulated size in the model's year, drawn with the new trees. Null with config baseline.model off. */
  treesThen: { inside: TreeSet; outside: TreeSet } | null;
  pins: { t: number; l: number; x: number; y: number }[]; // t = priority slider index, l = place layer index
  placeLines: { t: number; path: [number, number][] }[];
  placePolys: PolyRecord<{ t: number }>[];
  swOffsets: Uint32Array;
  swFringe: Uint32Array; // pixels just outside the sidewalk cells, see fringePairs
  heatOffsets: Uint32Array;
  swRgba: Uint8ClampedArray<ArrayBuffer>;
  heatRgba: Uint8ClampedArray<ArrayBuffer>;
  bounds2: [number, number, number, number];
  bounds10: [number, number, number, number];
}

export interface TreeSet {
  n: number;
  pos3d: Float32Array;
  pos2d: Float32Array;
  radius: Float32Array;
  trunk: Float32Array;
}

const prepared = new WeakMap<DistrictData, Prepared>();

/** Index of the who-plants group (the six on the map) for each land class id. */
export function groupOfLandClass(cfg: AppConfig): Map<string, number> {
  const out = new Map<string, number>();
  for (const lc of cfg.landClasses) out.set(lc.id, cfg.whoGroups.findIndex((g) => g.members.includes(lc.whoPlants)));
  return out;
}

/** For each priority component (bit k in the district data), the priority that gathers it, or -1. */
export function sliderOfComponent(cfg: AppConfig, components: string[]): number[] {
  return components.map((c) => cfg.priorities.findIndex((p) => p.components.includes(c)));
}

/** Bit mask over the priority components: every one a priority gathers. The same for everyone. */
export function priorityComponentMask(cfg: AppConfig): number {
  let mask = 0;
  cfg.priorityComponents.forEach((c, k) => {
    if (cfg.priorities.some((p) => p.components.includes(c.id))) mask |= 1 << k;
  });
  return mask;
}

/** Today's trees on one side of the district line, as binary attributes. */
function todayTrees(d: DistrictData, inside: boolean, size: { h: number[]; r: number[] } = d.trees): TreeSet & { src: Uint32Array } {
  const src: number[] = [];
  for (let i = 0; i < d.trees.x.length; i++) if (((d.trees.in?.[i] ?? 1) === 1) === inside) src.push(i);
  const n = src.length;
  const pos3d = new Float32Array(n * 3);
  const pos2d = new Float32Array(n * 3);
  const radius = new Float32Array(n);
  const trunk = new Float32Array(n * 6);
  src.forEach((j, i) => {
    const x = d.trees.x[j] / 10, y = d.trees.y[j] / 10;
    const r = Math.max(1, size.r[j] / 10);
    const h = Math.max(2 * r, size.h[j] / 10);
    pos3d.set([x, y, h - r], i * 3);
    pos2d.set([x, y, 0], i * 3);
    radius[i] = r;
    trunk.set([x, y, 0, x, y, h - 1.6 * r], i * 6);
  });
  return { n, pos3d, pos2d, radius, trunk, src: Uint32Array.from(src) };
}

export function prepare(cfg: AppConfig, d: DistrictData): Prepared {
  let p = prepared.get(d);
  if (p) return p;
  const m = d.meta;
  const group = groupOfLandClass(cfg);
  const lotWho = d.lots.classes.map((cls) => group.get(cls) ?? -1);
  const slider = sliderOfComponent(cfg, d.places.components);

  const swOffsets = pixelOffsets(d.sidewalk, m.grid2);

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
    buildings: polygons(d.buildings.p, (i) => ({ h: d.buildings.h[i], inside: (d.buildings.in?.[i] ?? 1) === 1 })),
    lots: polygons(d.lots.p, (i) => ({ who: lotWho[d.lots.c[i]] })),
    boundary: outlinePaths(m.boundary),
    city: d.context && {
      land: polygons([d.context.land], () => ({})),
      focus: polygons([d.context.focus], () => ({})),
      buffer: polygons([d.context.buffer ?? []], () => ({})),
      parks: polygons([d.context.parks], () => ({})),
      streets: d.context.streets.l.map((l, i) => ({ path: linePath(l), a: d.context!.streets.a[i], m: d.context!.streets.m[i] })),
      subwayIn: (d.context.subway?.in ?? []).map(linePath),
      subwayOut: (d.context.subway?.out ?? []).map(linePath),
    },
    trees: { inside: todayTrees(d, true), outside: todayTrees(d, false) },
    treesThen: d.treesThen && { inside: todayTrees(d, true, d.treesThen), outside: todayTrees(d, false, d.treesThen) },
    pins,
    placeLines,
    placePolys: polygons(placeFeatures.map((f) => f.mp), (i) => ({ t: placeFeatures[i].t })),
    swOffsets,
    swFringe: fringePairs(swOffsets, m.grid2),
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
  const g = s.growth;
  for (let i = 0; i < n; i++) {
    const x = s.x[i] / 10, y = s.y[i] / 10;
    // with the growth model on, each tree at its own crown and height in the model's year
    const rr = g ? g.crownDm[i] / 20 : s.crownDiameterM[s.size[i]] / 2;
    const h = g ? g.heightDm[i] / 10 : s.heightM[s.size[i]];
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

/**
 * Tree crowns as spheres. Each crown is still one camera-facing disc (cheap enough for the 70,000
 * trees of the largest district), shaded in the fragment shader as the sphere with that outline:
 * lit from the upper left, darker toward the rim and on the far side. Picking is unaffected: deck.gl
 * replaces the color after this hook when it draws the picking pass.
 */
class CrownLayer extends ScatterplotLayer {
  static layerName = "CrownLayer";

  getShaders() {
    const shaders = super.getShaders();
    return {
      ...shaders,
      inject: {
        ...(shaders.inject ?? {}),
        "fs:DECKGL_FILTER_COLOR": `
          vec2 crownUv = geometry.uv;
          float crownZ = sqrt(max(0.0, 1.0 - min(1.0, dot(crownUv, crownUv))));
          float crownLit = max(0.0, dot(vec3(crownUv, crownZ), normalize(vec3(-0.5, 0.55, 0.67))));
          float crownShade = (0.56 + 0.56 * crownLit) * mix(0.74, 1.0, crownZ);
          color.rgb = min(vec3(1.0), color.rgb * crownShade + vec3(0.12) * pow(crownLit, 8.0));
        `,
      },
    };
  }
}

export interface LayerContext {
  cfg: AppConfig;
  d: DistrictData;
  p: Prepared;
  mode: Mode | "base"; // base: the district as it is, no result layers (nothing chosen yet)
  view: View;
  sidewalkImage: ImageData | null;
  heatImage: ImageData | null;
  fresh: NewTrees | null; // null while results load, or when showing today
}

/** True where crowns are see-through: the Shade and Heat views, which are about the ground under them. */
export function isGhostCanopy(mode: Mode | "base"): boolean {
  return mode === "shade" || mode === "heat";
}

/** How opaque a see-through crown is: today's trees faintest, new trees clearer, and the new trees
 *  of a change view (in the highlight color) clearest, so what a setting adds still stands out. */
export const GHOST_OPACITY = { today: 0.3, outside: 0.2, planted: 0.5, change: 0.62 };

/** True where the change view shows the new trees in the highlight color (shade and heat). */
export function isChangeHighlight(mode: Mode | "base", view: View): boolean {
  return view === "change" && (mode === "shade" || mode === "heat");
}

export function buildLayers(ctx: LayerContext): Layer[] {
  const { p, mode, fresh } = ctx;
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

  // The surrounding city first: land, parks and streets in light gray, then the district's own
  // ground (the focus area) in the page color the rest of the scene was designed on.
  if (p.city) {
    const flat = (id: string, data: PolyRecord[], color: RGBA) =>
      new SolidPolygonLayer<PolyRecord>({
        id: `city-${id}`,
        ...coords,
        data,
        getPolygon: (r) => r.polygon as never,
        positionFormat: "XY",
        getFillColor: color,
        parameters: FLAT,
      });
    layers.push(
      flat("land", p.city.land, hex(C.cityLand)),
      flat("parks", p.city.parks, hex(C.cityPark)),
      new PathLayer<{ path: [number, number][]; a: number; m: number }>({
        id: "city-streets",
        ...coords,
        data: p.city.streets,
        getPath: (r) => r.path,
        getColor: (r) => hex(C.cityStreet, r.a),
        getWidth: (r) => (r.m ? 14 : 7),
        widthUnits: "meters",
        widthMinPixels: 0.6,
        capRounded: true,
        parameters: FLAT,
      }),
      flat("focus", p.city.focus, hex(C.bg)),
    );
  }

  layers.push(ground("park", hex(C.park)), ground("plaza", hex(C.plaza)), ground("road", hex(C.road)));

  // Subway lines, faint, to find your way by. Inside the district they go under the sidewalks and
  // the heat; outside, over the wash on the buffer (below).
  const subway = (id: string, data: [number, number][][]) =>
    new PathLayer<[number, number][]>({
      id: `subway-${id}`,
      ...coords,
      data,
      getPath: (r) => r,
      getColor: hex(C.subway),
      getWidth: 5,
      widthUnits: "meters",
      widthMinPixels: 2,
      widthMaxPixels: 3,
      jointRounded: true,
      capRounded: true,
      parameters: FLAT,
    });
  if (p.city) layers.push(subway("in", p.city.subwayIn));

  if (mode === "priorities") {
    layers.push(
      new SolidPolygonLayer<PolyRecord<{ t: number }>>({
        id: "place-areas",
        ...coords,
        data: p.placePolys,
        getPolygon: (r) => r.polygon as never,
        positionFormat: "XY",
        getFillColor: hex(C.priority, 60),
        parameters: FLAT,
      }),
    );
  }

  if (ctx.sidewalkImage && (mode === "shade" || mode === "priorities")) {
    layers.push(
      // the sidewalk polygons themselves, colored from the 2 m image: true outlines at any zoom
      new ShadedPolygonLayer<PolyRecord>({
        id: "sidewalks",
        ...coords,
        data: p.ground.sidewalk,
        getPolygon: (r) => r.polygon as never,
        positionFormat: "XY",
        shadeImage: ctx.sidewalkImage,
        shadeBounds: p.bounds2,
        fallbackColor: hex(C.sidewalk),
        textureParameters: { minFilter: "linear", magFilter: "linear" },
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
        getColor: hex(C.text, 150),
        getWidth: 2,
        widthUnits: "meters",
        widthMinPixels: 1,
        parameters: FLAT,
      }),
    );
  }

  // The 300 m around the district is there for its shadows only. A pale wash over everything flat
  // drawn so far, and a bold district line, say plainly that it is outside.
  if (p.city?.buffer.length) {
    layers.push(
      new SolidPolygonLayer<PolyRecord>({
        id: "buffer-wash",
        ...coords,
        data: p.city.buffer,
        getPolygon: (r) => r.polygon as never,
        positionFormat: "XY",
        getFillColor: hex(C.cityLand, 200),
        parameters: FLAT,
      }),
    );
  }
  if (p.city) layers.push(subway("out", p.city.subwayOut));
  layers.push(
    new PathLayer({
      id: "boundary",
      ...coords,
      data: p.boundary,
      getPath: (r: [number, number][]) => r,
      getColor: hex(C.boundary, 210),
      getWidth: 1.5,
      widthUnits: "pixels",
      jointRounded: true,
      parameters: FLAT,
    }),
  );

  layers.push(
    new SolidPolygonLayer<PolyRecord<{ h: number; inside: boolean }>>({
      id: "buildings",
      ...coords,
      data: p.buildings,
      getPolygon: (r) => r.polygon as never,
      positionFormat: "XY",
      extruded: true,
      getElevation: (r) => r.props.h,
      getFillColor: (r) => (r.props.inside ? hex(C.building) : hex(C.outside, 105)),
      material: { ambient: 0.55, diffuse: 0.55, shininess: 8, specularColor: [40, 40, 40] },
      pickable: true,
    }),
  );

  // Today's canopy, then the new trees, in green. With new trees on the map today's
  // canopy goes gray in every view, so the new trees are what stands out; Who would plant colors
  // the new trees by who controls the land.
  // In the Shade and Heat views, which are about the ground, every crown keeps its 3D shape but is
  // see-through (GHOST_OPACITY), so the sidewalks and heat under the trees stay readable.
  const highlight = isChangeHighlight(mode, ctx.view) && fresh !== null;
  const ghost = isGhostCanopy(mode);
  // gray in every view once the new trees are on the map (and always in Who would plant), so
  // today's trees do not change color from topic to topic
  const muted = byLand(mode) || highlight || fresh !== null;
  const todayColor = ghost
    ? muted ? hex(C.todayCanopyGhost) : hex(C.canopyText)
    : muted ? hex(C.todayCanopyMuted, 190) : hex(C.canopyText, 225);
  const g = (o: number) => (ghost ? o : null);
  // with the new trees on the map, today's trees are drawn at their size in the same year
  const standing = (fresh !== null && p.treesThen) || p.trees;
  layers.push(...treeLayers("trees-outside", coords, standing.outside, hex(C.outside, ghost ? 255 : 70), null, false, "", g(GHOST_OPACITY.outside)));
  layers.push(...treeLayers("trees-today", coords, standing.inside, todayColor, null, true, "", g(GHOST_OPACITY.today)));
  if (fresh) {
    const perTree = byLand(mode) ? fresh.whoColor : null;
    // new trees are green everywhere; in Shade and Heat they are see-through, over gray today's trees
    const color = hex(C.canopy, ghost ? 255 : 240);
    layers.push(...treeLayers("trees-new", coords, fresh, color, perTree, true, mode, g(highlight ? GHOST_OPACITY.change : GHOST_OPACITY.planted)));
  }

  if (mode === "priorities") {
    // One symbol per kind of place.
    const icons = placeIcons(ctx.d.places.layers);
    if (icons) {
      layers.push(
        new IconLayer<Prepared["pins"][number]>({
          id: "pins",
          ...coords,
          data: p.pins,
          iconAtlas: icons.image as never,
          iconMapping: icons.mapping,
          getIcon: (r) => ctx.d.places.layers[r.l],
          getPosition: (r) => [r.x, r.y, 0],
          sizeUnits: "pixels",
          getSize: 23,
          billboard: true,
          pickable: true,
          parameters: { depthCompare: "always" },
        }),
      );
    }
  }
  return layers;
}

function treeLayers(
  id: string,
  coords: object,
  t: TreeSet,
  color: RGBA,
  colors: Uint8Array | null,
  trunks = true,
  colorKey = "",
  ghostOpacity: number | null = null,
): Layer[] {
  const ghost = ghostOpacity !== null;
  const out: Layer[] = [];
  if (trunks) {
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
    new CrownLayer({
      id,
      ...coords,
      data: {
        length: t.n,
        attributes: {
          getPosition: { value: t.pos3d, size: 3 },
          getRadius: { value: t.radius, size: 1 },
          ...(colors ? { getFillColor: { value: colors, size: 4, normalized: true } } : {}),
        },
      } as never,
      ...(colors ? {} : { getFillColor: color }),
      radiusUnits: "meters",
      stroked: false,
      billboard: true,
      pickable: true,
      opacity: ghostOpacity ?? 1,
      // a see-through crown writes no depth, so the crowns behind it and the ground show through
      parameters: ghost ? { depthWriteEnabled: false } : {},
      updateTriggers: { getFillColor: colors ? `per-tree:${colorKey}` : color.join() },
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
        text: `${newTreeLines(s, index) ?? `New tree\n${size?.label ?? s.sizes[s.size[index]]}: ${size?.crownDiameterM} m crown`}\n${cls?.label ?? ""}\nWho would plant: ${who?.whoWouldPlant ?? ""}${s.paved?.[index] ? "\nOn paved ground that would be opened up" : ""}`,
      };
    }
    if ((id === "trees-today" || id === "trees-outside") && d) {
      const set = prepare(cfg, d).trees[id === "trees-today" ? "inside" : "outside"];
      const j = set.src[index];
      const where = id === "trees-today" ? "" : "\nOutside the district: shown for its shade, not counted";
      const t = d.treesThen;
      const then = t && d.meta.then ? `\nIn ${d.meta.then.year}, simulated: about ${Math.round(t.h[j] / 10)} m tall, ${Math.round((2 * t.r[j]) / 10)} m crown` : "";
      return { text: `Tree today\nabout ${Math.round(d.trees.h[j] / 10)} m tall, ${Math.round((2 * d.trees.r[j]) / 10)} m crown${then}${where}` };
    }
    if (id === "buildings" && object) {
      const b = (object as PolyRecord<{ h: number; inside: boolean }>).props;
      return { text: `Building, about ${Math.round(b.h)} m tall${b.inside ? "" : "\nOutside the district: shown for its shade"}` };
    }
    if (id === "pins" && object) {
      const o = object as { t: number; l: number };
      const layer = cfg.placeLayers.find((x) => x.id === d?.places.layers[o.l]);
      if (!layer) return null;
      const source = d?.meta.placeSources?.[layer.id] ?? layer.source ?? "";
      const kind = source.startsWith("fetched") ? "" : source.startsWith("synthetic") ? " (synthetic location)" : " (approximate location)";
      return { text: `${layer.one ?? layer.label}${kind}\nPriority: ${cfg.priorities[o.t]?.label ?? ""}` };
    }
    return null;
  };
}
