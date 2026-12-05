// Shapes of the files the pipeline writes (scripts/build_app_data.py and canopy_pipeline.run).
// Coordinates in district files are integer decimeters east/north of the district origin.

export interface PriorityType {
  id: string;
  label: string;
  radiusM: number;
  defaultWeight: number;
  source?: string;
}

export interface Strategy {
  id: string;
  label: string;
  blurb: string;
  eligible: Record<string, number>;
  score: { shade: number; priority: number; heat: number };
  status?: string;
}

export interface LandClass {
  id: string;
  label: string;
  whoPlants: string;
}

export interface WhoPlantsCategory {
  id: string;
  label: string;
  color: string;
  controller: string;
  programs: string[];
  nameOwners: boolean;
  placeholder?: string;
}

export interface DistrictConfig {
  id: string;
  code: string;
  short: string;
  name: string;
  neighborhoods: string;
  target: { pct: number; source: string; districtSpecific: boolean; note?: string };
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
  designDay: { date: string; timezone: string; utcOffsetHours: number; label: string };
  hours: number[];
  heatWindow: { from: number; to: number };
  defaultHour: number;
  districts: DistrictConfig[];
  priorityTypes: PriorityType[];
  weightStep: number;
  targetStepPct: number;
  landClasses: LandClass[];
  whoPlants: WhoPlantsCategory[];
  ownerNaming: { enabled: boolean; minSites: number };
  treeSizes: { id: string; label?: string; crownDiameterM: number; heightM: number }[];
  strategies: Strategy[];
  defaultStrategy: string;
  engines: Record<string, Record<string, string>>;
  datasets: Dataset[];
}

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
    maxPctByStrategy: Record<string, number>;
  };
  target: { pct: number; source: string; districtSpecific: boolean; note?: string };
  placeSources?: Record<string, string>; // per priority type: "synthetic: ...", "approximate: ..." or "fetched: ..."
  boundary: MultiPolygonDm;
  baseline?: { source?: string; model?: Record<string, string> };
}

export interface PlaceFeature {
  t: number; // index into priorityTypes
  pin: [number, number];
  lines?: number[][];
  polys?: MultiPolygonDm;
}

/** Everything the map needs for one district, decoded. */
export interface DistrictData {
  meta: DistrictMeta;
  buildings: { h: number[]; p: MultiPolygonDm[] };
  ground: { road: MultiPolygonDm[]; sidewalk: MultiPolygonDm[]; plaza: MultiPolygonDm[]; park: MultiPolygonDm[] };
  lots: { classes: string[]; c: number[]; p: MultiPolygonDm[] };
  trees: { x: number[]; y: number[]; h: number[]; r: number[] };
  places: { types: string[]; features: PlaceFeature[] };
  sidewalk: Uint32Array; // flat 2 m grid cells, row 0 = south
  sidewalkNear: Uint8Array; // bit k = within reach of priority type k
  shadeBase: Uint8Array; // [hour][sidewalk cell] 0..255
  heatCells: Uint32Array; // flat 10 m grid cells
  heatBase: Uint8Array; // relative felt heat per heat cell 0..255
}

export interface WhoPlantsRow {
  id: string;
  label: string;
  color: string;
  controller: string;
  programs: string[];
  trees: number;
  share: number;
  owners: { name: string; trees: number }[];
}

export interface Summary {
  hash: string;
  scenario: NormalizedScenario;
  synthetic: boolean;
  createdAt: string;
  district: { id: string; name: string };
  strategy: { id: string; label: string };
  trees: { new: number; bySize: Record<string, number> };
  canopy: {
    todayPct: number;
    afterPct: number;
    targetPct: number;
    reached: boolean;
    addedM2: number;
    neededM2: number;
    maxPct: number;
  };
  shade: {
    hours: number[];
    sidewalkM2: number;
    todayByHour: number[];
    afterByHour: number[];
    windowToday: number;
    windowAfter: number;
    newlyShadedM2ByHour: number[];
    nearPriority: { id: string; label: string; sidewalkM2: number; today: number; after: number }[];
  };
  heat: {
    window: string;
    meanToday: number;
    meanAfter: number;
    shareCooler: number;
    hottestFifthToday: number;
    hottestFifthAfter: number;
    cellM2: number;
  };
  whoPlants: WhoPlantsRow[];
  engines: { shade: string; heat: string; heatNote?: string };
  timings?: Record<string, number>;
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

/** A scenario's map layers, decoded. */
export interface ResultArrays {
  sites: Sites;
  shadePos: Uint32Array; // positions into the sidewalk list whose shade changes
  shadeAfter: Uint8Array; // [hour][shadePos] 0..255
  heatAfter: Uint8Array; // per heat cell 0..255
}

export interface ScenarioInput {
  district: string;
  strategy: string;
  weights: Record<string, number>;
  target: number; // canopy percent
}

export interface NormalizedScenario {
  v: string;
  district: string;
  strategy: string;
  weights: Record<string, number>;
  target: number; // tenths of a percent
}
