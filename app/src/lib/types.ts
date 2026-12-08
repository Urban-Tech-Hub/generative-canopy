// Shapes of the files the pipeline writes (scripts/build_app_data.py and canopy_pipeline.run).
// Coordinates in district files are integer decimeters east/north of the district origin.

/** One of the three sliders a board sees; it gathers one or more priority components. */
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

export interface PriorityPosition {
  label: string; // "Off", "On", "×2"
  long: string;
  weight: number;
}

export interface PlaceLayer {
  id: string;
  label: string;
  radiusM: number;
  component: string | null;
  source?: string;
}

export type StrategyId = "streets" | "public" | "goal";

/** One of the three canopy strategies; each includes the one before it. */
export interface Strategy {
  id: StrategyId;
  label: string;
  blurb: string;
  whoActs: string;
  land: string[]; // landTiers ids, a prefix of the fixed order street, public, private
  stop: "all" | "canopyGoal";
  prioritiesApply: boolean; // false: the sliders change nothing and are shown switched off
  prioritiesNote: string;
}

/** Street sites, public land, private land: the fixed order every strategy plants in. */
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

export interface AppConfig {
  schemaVersion: number;
  dataVersion: string;
  resultsVersion: string;
  synthetic: boolean;
  syntheticNotice: string;
  assumptions: { short: string; dataYears: string };
  delivery: { onDemand: boolean };
  defaultView: View;
  designDay: { date: string; timezone: string; utcOffsetHours: number; label: string };
  hours: number[];
  heatWindow: { from: number; to: number; label: string };
  defaultHour: number;
  districts: DistrictConfig[];
  priorities: Priority[];
  priorityComponents: PriorityComponent[];
  priorityPositions: PriorityPosition[];
  priorityPresets: { id: string; label: string; positions: Record<string, number> }[];
  defaultPreset: string;
  placeLayers: PlaceLayer[];
  landClasses: LandClass[];
  whoPlants: WhoPlantsCategory[];
  whoGroups: WhoGroup[];
  ownerNaming: { enabled: boolean; minSites: number };
  treeSizes: { id: string; label?: string; crownDiameterM: number; heightM: number }[];
  landTiers: LandTier[];
  strategies: Strategy[];
  defaultStrategy: StrategyId;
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

/** What the map shows: the district today, with the planted trees at maturity, or what changes. */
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
    ladder?: LadderRungs & { priorities: Record<string, number>; firstReachedBy: FirstReachedBy };
  };
  canopyGoal: CanopyGoal;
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

/** Everything the map needs for one district, decoded. */
export interface DistrictData {
  meta: DistrictMeta;
  buildings: { h: number[]; p: MultiPolygonDm[] };
  ground: { road: MultiPolygonDm[]; sidewalk: MultiPolygonDm[]; plaza: MultiPolygonDm[]; park: MultiPolygonDm[] };
  lots: { classes: string[]; c: number[]; p: MultiPolygonDm[]; pc?: number[] };
  trees: { x: number[]; y: number[]; h: number[]; r: number[] };
  places: { layers: string[]; components: string[]; features: PlaceFeature[] };
  sidewalk: Uint32Array; // flat 2 m grid cells, row 0 = south
  sidewalkNear: Uint8Array; // bit k = within reach of priority component k
  shadeBase: Uint8Array; // [hour][sidewalk cell] 0..255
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

export interface LadderRung {
  trees: number;
  privateTrees?: number;
  canopyPct: number;
  reached: boolean;
}

export interface LadderRungs {
  streets: LadderRung;
  public: LadderRung;
  goal: LadderRung;
  full: LadderRung; // every plantable site, private land included: room left beyond the goal
}

/** Where the canopy goal is first reached: "today", a strategy id, "full", or null if never. */
export type FirstReachedBy = "today" | StrategyId | "full" | null;

/** The district's three strategies plus every plantable site, for one set of slider positions. */
export interface Ladder {
  goalPct: number;
  firstReachedBy: FirstReachedBy;
  priorities: Record<string, number>;
  rungs: LadderRungs;
}

export interface Summary {
  hash: string;
  scenario: NormalizedScenario;
  synthetic: boolean;
  createdAt: string;
  district: { id: string; name: string };
  strategy: { id: StrategyId; label: string; prioritiesApply: boolean };
  preset: string | null;
  trees: { new: number; byTier: Record<string, number>; bySize: Record<string, number> };
  canopy: { todayPct: number; afterPct: number; addedM2: number; fullPct: number };
  goal: {
    pct: number;
    reached: boolean;
    firstReachedBy: FirstReachedBy;
    publicAloneReaches: boolean;
    fallsShort: boolean;
    privateTreesNeeded: number | null;
  };
  ladder: Ladder;
  shade: {
    hours: number[];
    window: string;
    sidewalkM2: number;
    todayByHour: number[];
    afterByHour: number[];
    windowToday: number;
    windowAfter: number;
    newlyShadedM2ByHour: number[];
    nearPriority: { id: string; label: string; sidewalkM2: number; today: number | null; after: number | null }[];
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
  engines: { select: string; shade: string; heat: string; heatNote?: string };
  timings?: Record<string, unknown>;
}

export interface Sites {
  n: number;
  x: number[];
  y: number[];
  cls: number[];
  size: number[];
  classes: string[];
  sizes: string[];
  crownDiameterM: number[];
  heightM: number[];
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
  strategy: string;
  priorities: Record<string, number>; // slider id -> position 0, 1 or 2
}

export interface NormalizedScenario extends ScenarioInput {
  v: string;
}
