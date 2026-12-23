// Shapes of the files the pipeline writes (scripts/build_app_data.py and canopy_pipeline.run).
// Coordinates in district files are integer decimeters east/north of the district origin.

/** One of the three priorities, the same for every board; it gathers one or more priority components. */
export interface Priority {
  id: string;
  label: string;
  blurb: string;
  components: string[];
}

/** One of the four priority components (used inside the method and in About the data). */
export interface PriorityComponent {
  id: string;
  label: string;
  blurb: string;
  source?: string;
}

export interface PlaceLayer {
  id: string;
  label: string;
  one?: string; // the name of a single place, for the hover label
  radiusM: number;
  component: string | null;
  source?: string;
}

/** One of the switches: a kind of land that gets a tree in every plantable site. */
export interface Strategy {
  id: string;
  tier: string; // the landTiers id it plants
  label: string;
  blurb: string;
  whoActs: string;
}

/** Street sites, public land, private land, paved ground: one switch each. */
export interface LandTier {
  id: string;
  label: string;
  public: boolean;
  classes: string[];
}

export interface LandClass {
  id: string;
  label: string;
  whoPlants: string;
}

/** One of the Brief's ten land types. */
export interface WhoPlantsCategory {
  id: string;
  label: string;
  color: string;
  controller: string;
  whoWouldPlant: string;
  ufpActions: string[];
  nameOwners: boolean;
}

/** One of the six groups the map and its legend show. */
export interface WhoGroup {
  id: string;
  label: string;
  who: string; // who would plant on this land, in a few words ("NYC Parks")
  color: string;
  public: boolean;
  members: string[];
}

export interface CanopyGoal {
  pct: number;
  label: string;
  source: string;
  districtSpecific: boolean;
  note?: string;
}

export interface DistrictConfig {
  id: string;
  code: string;
  short: string;
  name: string;
  neighborhoods: string;
  canopyGoal: CanopyGoal;
}

export interface HeatBand {
  id: string;
  label: string;
  fromC: number | null;
  toC: number | null;
}

export interface Dataset {
  id: string;
  name: string;
  provider: string;
  source: string;
  vintage: string;
  license: string;
  status: string;
  usedFor: string[];
  appFiles: string[];
  caveats: string;
  planRef: string;
}

/** A place the map can fly to from the "Jump to" list (scripts/build_jump_to.py). */
export interface JumpPlace {
  kind: "neighborhood" | "station" | "plaza" | "park";
  label: string;
  note: string;
  lon: number;
  lat: number;
  zoom: number;
  canopyPct?: number | null;
  hvi?: number | null;
}

export interface AppConfig {
  schemaVersion: number;
  dataVersion: string;
  resultsVersion: string;
  synthetic: boolean;
  syntheticNotice: string;
  assumptions: { short: string; dataYears: string };
  /** What happens to today's trees in the results: "fixed" (held as they are) or the model's name. */
  baseline?: { model: string };
  delivery: { onDemand: boolean };
  defaultView: View;
  designDay: { date: string; timezone: string; utcOffsetHours: number; label: string };
  hours: number[];
  heatWindow: { from: number; to: number; label: string };
  defaultHour: number;
  districts: DistrictConfig[];
  priorities: Priority[];
  priorityComponents: PriorityComponent[];
  startOrder: { bands: string[] }; // where-to-start bands, first to last
  placeLayers: PlaceLayer[];
  landClasses: LandClass[];
  whoPlants: WhoPlantsCategory[];
  whoGroups: WhoGroup[];
  ownerNaming: { enabled: boolean; minSites: number };
  treeSizes: { id: string; label?: string; crownDiameterM: number; heightM: number }[];
  landTiers: LandTier[];
  strategies: Strategy[];
  defaultStrategies: string[]; // the switches that are on when the tool opens
  jumpTo?: Record<string, JumpPlace[]>; // per district id, added by build_app_data.py from config/jump_to.json
  shadeIndices: { connected: boolean; credit: string; limit: string };
  heatDisplay: {
    index: string;
    label: string;
    standinRangeC: [number, number];
    bands: HeatBand[];
    aboutTheSameC: number;
    changeScaleC: number;
  };
  engines: Record<string, Record<string, string>>;
  datasets: Dataset[];
}

/** What the map shows: the district today, with the planted trees at the size the results use, or what changes. */
export type View = "today" | "planted" | "change";

export interface GridDef {
  x0: number;
  y0: number;
  cell: number;
  nx: number;
  ny: number;
}

export interface SunHour {
  hour: number;
  elevation: number;
  azimuth: number;
}

/** [[outer, hole, ...], ...]: polygon parts, each ring a flat [x0, y0, x1, y1, ...] in decimeters. */
export type MultiPolygonDm = number[][][];

export interface DistrictMeta {
  id: string;
  code: string;
  name: string;
  short: string;
  neighborhoods: string;
  origin: { lon: number; lat: number };
  crs: string;
  grid2: GridDef;
  grid10: GridDef;
  sun: SunHour[];
  stats: {
    canopyPct: number;
    cdCells: number;
    cdAreaM2: number;
    sidewalkM2: number;
    treesToday: number;
    candidates: number;
    candidatesInDistrict?: number;
    parts?: Pick<Parts, "goalPct" | "switches" | "all">;
  };
  canopyGoal: CanopyGoal;
  /** With the files for today's trees in the model's year built (scripts/build_app_data.py): which model and year. */
  then?: { model: string; year: number; signature: string };
  placeSources?: Record<string, string>; // per place layer: "synthetic: ...", "approximate: ..." or "fetched: ..."
  componentSources?: Record<string, string>;
  boundary: MultiPolygonDm;
  baseline?: { source?: string; model?: Record<string, string> };
}

export interface PlaceFeature {
  l: number; // index into places.layers
  t: number; // index into places.components, or -1 for a layer shown as an overlay only
  pin: [number, number];
  lines?: number[][];
  polys?: MultiPolygonDm;
}

/**
 * The surrounding city, drawn flat and light gray so the district does not float in empty space.
 * It carries no figures. Absent in data built before Dec 2026.
 */
export interface CityContext {
  land: MultiPolygonDm; // the five boroughs' land near the district
  focus: MultiPolygonDm; // the district and its 300 m buffer, where the tool's own layers are drawn
  buffer?: MultiPolygonDm; // the buffer alone: drawn for its shadows, never planted or counted
  parks: MultiPolygonDm;
  /** Street centerlines outside the focus area: flat [x, y, ...] in decimeters, strength 0..255, 1 = highway or bridge. */
  streets: { l: number[][]; a: number[]; m: number[] };
  /** Subway lines inside the district and outside it: flat [x, y, ...] in decimeters. */
  subway?: { in: number[][]; out: number[][] };
}

/** Everything the map needs for one district, decoded. */
export interface DistrictData {
  meta: DistrictMeta;
  buildings: { h: number[]; p: MultiPolygonDm[]; in?: number[] }; // in: 1 inside the district line, 0 in the buffer
  ground: { road: MultiPolygonDm[]; sidewalk: MultiPolygonDm[]; plaza: MultiPolygonDm[]; park: MultiPolygonDm[] };
  lots: { classes: string[]; c: number[]; p: MultiPolygonDm[]; pc?: number[] };
  trees: { x: number[]; y: number[]; h: number[]; r: number[]; in?: number[] };
  /** With config baseline.model on: today's trees at their simulated height and crown radius in the model's year (decimeters, same order as trees). */
  treesThen: { h: number[]; r: number[] } | null;
  places: { layers: string[]; components: string[]; features: PlaceFeature[] };
  context: CityContext | null;
  sidewalk: Uint32Array; // flat 2 m grid cells, row 0 = south
  sidewalkNear: Uint8Array; // bit k = within reach of priority component k
  shadeBase: Uint8Array; // [hour][sidewalk cell] 0..255
  /** With config baseline.model on: the same with today's trees at their size in the model's year, which the new trees' shade is added to. */
  shadeThen: Uint8Array | null;
  heatCells: Uint32Array; // flat 10 m grid cells
  heatBase: Uint8Array; // felt heat per heat cell, 0..255 over heatDisplay.standinRangeC
}

export interface WhoPlantsRow {
  id: string;
  label: string;
  color: string;
  controller: string;
  whoWouldPlant: string;
  ufpActions: string[];
  trees: number;
  share: number;
  owners: { name: string; trees: number }[];
}

export interface WhoGroupRow {
  id: string;
  label: string;
  color: string;
  public: boolean;
  trees: number;
  share: number;
}

/** What each switch adds on its own, and all of them together, against the 30% yardstick. */
export interface Parts {
  goalPct: number;
  todayPct: number;
  todaysTreesPct?: number; // with config baseline.model on: today's trees in the model's year, no new tree
  switches: Record<string, { trees: number; canopyPts: number }>;
  all: { trees: number; canopyPct: number; reached: boolean };
}

export interface Summary {
  hash: string;
  scenario: NormalizedScenario;
  synthetic: boolean;
  createdAt: string;
  district: { id: string; name: string };
  strategies: { on: string[]; labels: string[] }; // the switches that are on
  trees: { new: number; byTier: Record<string, number>; bySize: Record<string, number> };
  canopy: { todayPct: number; afterPct: number; addedM2: number; allPct: number }; // allPct: with every switch on
  /** The yardstick: the citywide goal, and how far this setting gets. */
  goal: { pct: number; reached: boolean; shortByPts: number; allReaches: boolean };
  parts: Parts;
  shade: {
    hours: number[];
    window: string;
    sidewalkM2: number;
    todayByHour: number[];
    afterByHour: number[];
    windowToday: number;
    windowAfter: number;
    newlyShadedM2ByHour: number[];
    /** With config baseline.model on: today's trees in the model's year, with no new tree. */
    windowTodaysTrees?: number;
    todaysTreesByHour?: number[];
    nearPriority: { id: string; label: string; sidewalkM2: number; today: number | null; after: number | null }[];
    /** Near any priority place, all priorities together: the headline of the Priorities step. */
    nearAnyPriority: { sidewalkM2: number; today: number | null; after: number | null };
  };
  heat: {
    window: string;
    basis: "simulated";
    cellM2: number;
    index: string;
    scale: string;
    rangeC: [number, number];
    meanTodayC: number;
    meanAfterC: number;
    meanChangeC: number;
    newShadeChangeC: number | null;
    nearPriority: { id: string; label: string; changeC: number | null }[];
    bandsToday: Record<string, number>;
    bandsAfter: Record<string, number>;
    shareCooler: number;
  };
  whoPlants: WhoPlantsRow[];
  whoGroups: { groups: WhoGroupRow[]; publicShare: number };
  engines: { select: string; growth?: string; baseline?: string; shade: string; heat: string; heatNote?: string };
  /** With config baseline.model on: today's trees carried to the model's year (docs/app/todays-trees-model.md). */
  baseline?: {
    model: string;
    year: number;
    method: string;
    measured: { fromYear: number; toYear: number };
    /** How trees new since the first flight are left out of the gain: "measured" per kind of land, or "share" (one share everywhere). */
    planted?: string;
    plantedShare: number; // the share of the district's measured gain left out
    /** How today's crowns are drawn in the model's year: "grown" along the published curves, or "scaled" by one ratio. */
    crowns?: string;
    /** What published growth and death rates would give instead: a comparison, not a result. */
    published?: { trunkCmPerYear: number; cases: { deathsPerYear: number; pct: number }[] };
    todayPct: number;
    pct: number; // today's trees in the model's year, with no new tree
    changePts: number;
    newTreesKept: number; // the share of a new tree's canopy that falls on ground still open then
    byClass: { id: string; label: string; acres: number; todayPct: number; pct: number }[];
  };
  /** With the growth model on: its settings and what they give for this setting's trees. */
  growth?: GrowthAssumptions & {
    treesPlanted: number;
    expectedAlive: number; // trees planted first that are alive in the model's year
    expectedStanding: number; // sites holding a living tree of any age
    expectedReplantings: number; // replacement trees planted by the model's year, on top of treesPlanted
    meanCrownDiameterM: number | null;
  };
  /**
   * With the cost model on and trees to plant: what they would cost from the first planting year
   * through the model's year, in the dollars of the year spent, at three levels of every price
   * (docs/app/cost-model.md).
   */
  cost?: {
    model: string;
    baseYear: number;
    ratePerYear: number; // yearly rise in prices; 0 is today's dollars
    fromYear: number;
    toYear: number;
    covers: { replacing: boolean; care: boolean };
    total: CostLevels;
    parts: { planting: CostLevels; pavement: CostLevels; replacing: CostLevels; care: CostLevels };
    publicShare: number; // of the middle figure
    byLand: (CostLevels & { id: string; label: string; trees: number; pavedTrees: number; whoPays: string })[];
    byGroup: (CostLevels & { id: string; public: boolean })[];
    pavedTrees: number;
    pavementPlaceholder: boolean; // the price of opening paved ground is a stand-in
    replantingsPaid: number;
    replantingsFree: number; // replacements the planting contractor owes
  };
  timings?: Record<string, unknown>;
}

export interface CostLevels {
  low: number;
  mid: number;
  high: number;
}

export interface Sites {
  n: number;
  x: number[];
  y: number[];
  cls: number[];
  size: number[];
  start: number[]; // where-to-start band per tree, 0 = first (config startOrder.bands)
  paved?: number[]; // 1 = on paved ground that would be opened up
  classes: string[];
  sizes: string[];
  crownDiameterM: number[];
  heightM: number[];
  /** With the growth model on (config growth.model): what it says about each tree. */
  growth?: SiteGrowth;
}

/** The growth model's settings, as a result was built with them (docs/app/growth-model.md). */
export interface GrowthAssumptions {
  model: string;
  year: number; // the one year the tool shows
  curve: string;
  survivalCase: string;
  planting: { firstYear: number; lastYear: number };
  replacement: "none" | "next_year";
}

/** Per tree, in the order of Sites.x: size class, planting year, and the tree planted first. */
export interface SiteGrowth extends GrowthAssumptions {
  classes: string[];
  classLabels: string[];
  siteTypes: string[];
  cls: number[];
  siteType: number[];
  plantYear: number[];
  crownDm: number[]; // crown diameter in the model's year, decimeters
  heightDm: number[];
  alivePct: number[]; // chance the tree planted first is alive in the model's year
}

/** A setting's map layers, decoded. */
export interface ResultArrays {
  sites: Sites;
  shadePos: Uint32Array; // positions into the sidewalk list whose shade changes
  shadeAfter: Uint8Array; // [hour][shadePos] 0..255
  heatAfter: Uint8Array; // per heat cell, 0..255 over heatDisplay.standinRangeC
}

/** A setting: what a board chooses. Every part is a discrete choice, so every setting is stored. */
export interface ScenarioInput {
  district: string;
  strategies: Record<string, number>; // switch id -> 0 (off) or 1 (on)
}

export interface NormalizedScenario extends ScenarioInput {
  v: string;
}
