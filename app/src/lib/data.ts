// Loads the static files CloudFront serves under data/ and results/. URLs are relative to the
// page, so the app works at the root of its distribution or under any path prefix.

import type { AppConfig, CityContext, DistrictData, ResultArrays, Sites, Summary } from "./types";

export class NotFound extends Error {}

function url(path: string): string {
  return new URL(path, document.baseURI).toString();
}

async function get(path: string, init?: RequestInit): Promise<Response> {
  const r = await fetch(url(path), init);
  if (r.status === 404 || r.status === 403) throw new NotFound(path);
  if (!r.ok) throw new Error(`${path}: HTTP ${r.status}`);
  return r;
}

export async function getJson<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await get(path, init);
  const type = r.headers.get("content-type") ?? "";
  // A CDN error page served as HTML must not be mistaken for a result.
  if (type.includes("text/html")) throw new NotFound(path);
  return (await r.json()) as T;
}

async function getBytes(path: string): Promise<ArrayBuffer> {
  return (await get(path)).arrayBuffer();
}

const u8 = async (p: string) => new Uint8Array(await getBytes(p));
const u32 = async (p: string) => new Uint32Array(await getBytes(p)); // little-endian, as numpy writes

let configPromise: Promise<AppConfig> | null = null;

/** data/<v>/config.json is config/app.json plus the dataset registry. "v1" is the data version. */
export function loadConfig(dataVersion = "v1"): Promise<AppConfig> {
  configPromise ??= getJson<AppConfig>(`data/${dataVersion}/config.json`, { cache: "no-cache" });
  return configPromise;
}

/** The opening citywide map (scripts/build_app_data.py, build_overview): lon/lat rings. */
export interface Overview {
  boroughs: [number, number][][][]; // each a polygon: outer ring, then holes
  districts: { id: string; label: string; at: [number, number]; rings: [number, number][][][] }[];
  bounds: [number, number, number, number]; // the pilot districts: west, south, east, north
  subway: [number, number][][]; // subway lines (subway.json, scripts/build_context.py); empty if not built
}

let overviewPromise: Promise<Overview> | null = null;

export function loadOverview(cfg: AppConfig): Promise<Overview> {
  overviewPromise ??= Promise.all([
    getJson<Omit<Overview, "subway">>(`data/${cfg.dataVersion}/overview.json`),
    // scenery: a store built without it still works
    getJson<{ l: Overview["subway"] }>(`data/${cfg.dataVersion}/subway.json`).catch(() => ({ l: [] })),
  ]).then(([ov, subway]) => ({ ...ov, subway: subway.l }));
  return overviewPromise;
}

const districtCache = new Map<string, Promise<DistrictData>>();

export function loadDistrict(cfg: AppConfig, id: string): Promise<DistrictData> {
  const key = `${cfg.dataVersion}/${id}`;
  let p = districtCache.get(key);
  if (!p) {
    const base = `data/${cfg.dataVersion}/${id}/`;
    p = (async () => {
      // with the model for today's trees on: their size and shade in the model's year
      const then = (cfg.baseline?.model ?? "fixed") !== "fixed";
      const [meta, buildings, ground, lots, trees, places, sidewalk, sidewalkNear, shadeBase, heatCells, heatBase, context, shadeThen, treesThen] =
        await Promise.all([
          getJson<DistrictData["meta"]>(base + "meta.json"),
          getJson<DistrictData["buildings"]>(base + "buildings.json"),
          getJson<DistrictData["ground"]>(base + "ground.json"),
          getJson<DistrictData["lots"]>(base + "lots.json"),
          getJson<DistrictData["trees"]>(base + "trees.json"),
          getJson<DistrictData["places"]>(base + "places.json"),
          u32(base + "sidewalk.u32"),
          u8(base + "sidewalk_near.u8"),
          u8(base + "shade_base.u8"),
          u32(base + "heat_cells.u32"),
          u8(base + "heat_base.u8"),
          // the surrounding city is scenery: a store built without it still works
          getJson<CityContext>(base + "context.json").catch(() => null),
          then ? u8(base + "shade_then.u8") : null,
          then ? getJson<NonNullable<DistrictData["treesThen"]>>(base + "trees_then.json") : null,
        ]);
      const nh = meta.sun.length;
      if (shadeBase.length !== nh * sidewalk.length) throw new Error(`shade_base.u8 does not match ${nh} hours x ${sidewalk.length} cells`);
      if (heatBase.length !== heatCells.length) throw new Error("heat_base.u8 does not match heat_cells.u32");
      if (shadeThen && shadeThen.length !== shadeBase.length) throw new Error("shade_then.u8 does not match shade_base.u8");
      if (treesThen && treesThen.r.length !== trees.r.length) throw new Error("trees_then.json does not match trees.json");
      return { meta, buildings, ground, lots, trees, treesThen, places, context, sidewalk, sidewalkNear, shadeBase, shadeThen, heatCells, heatBase };
    })();
    p.catch(() => districtCache.delete(key));
    districtCache.set(key, p);
  }
  return p;
}

export function resultPath(hash: string, file: string): string {
  return `results/${hash}/${file}`;
}

/** The summary of a computed scenario, or NotFound if it has not been computed. */
export function loadSummary(hash: string, init?: RequestInit): Promise<Summary> {
  return getJson<Summary>(resultPath(hash, "summary.json"), init);
}

const resultCache = new Map<string, Promise<ResultArrays>>();

export function loadResultArrays(hash: string, nHours: number): Promise<ResultArrays> {
  let p = resultCache.get(hash);
  if (!p) {
    p = (async () => {
      const [sites, shadePos, shadeAfter, heatAfter] = await Promise.all([
        getJson<Sites>(resultPath(hash, "sites.json")),
        u32(resultPath(hash, "shade_pos.u32")),
        u8(resultPath(hash, "shade_after.u8")),
        u8(resultPath(hash, "heat_after.u8")),
      ]);
      if (shadeAfter.length !== nHours * shadePos.length) throw new Error("shade_after.u8 does not match shade_pos.u32");
      return { sites, shadePos, shadeAfter, heatAfter };
    })();
    p.catch(() => resultCache.delete(hash));
    resultCache.set(hash, p);
    if (resultCache.size > 12) resultCache.delete(resultCache.keys().next().value!);
  }
  return p;
}
