// What is on screen against the whole district: new trees, afternoon sidewalk shade and felt heat.
// The district column is the stored summary (the figures of record). The in-view column is worked
// out here from the arrays the map draws, and follows the map as it moves. The results panel's
// "In view" switch uses useInViewFigures; the table is in Detailed outcomes.

import { useMemo } from "react";
import { coolerShortF, int, pct } from "../lib/format";
import { sidewalkShade } from "../lib/raster";
import type { AppConfig, DistrictData, ResultArrays, Summary } from "../lib/types";
import { buildViewIndex, viewStats, type ViewIndex, type ViewStats as ViewStatsResult } from "../lib/viewstats";
import { groupOfLandClass } from "../map/layers";
import { useStore } from "../state/store";

const M2_PER_ACRE = 4046.86;
/** At or above this share the whole district counts as in view, and both columns show the summary. */
const ALL_IN_VIEW = 0.999;

const indexCache = new WeakMap<DistrictData, ViewIndex>();
const todayCache = new WeakMap<DistrictData, Uint8Array>();
const afterCache = new WeakMap<ResultArrays, Uint8Array>();

/** Positions in the hour list that fall in the afternoon window, both ends included. */
export function windowIndices(cfg: AppConfig): number[] {
  return cfg.hours.flatMap((h, i) => (h >= cfg.heatWindow.from && h <= cfg.heatWindow.to ? [i] : []));
}

function viewIndex(d: DistrictData): ViewIndex {
  let ix = indexCache.get(d);
  if (!ix) {
    ix = buildViewIndex(d.meta.boundary, d.meta.grid2, d.meta.grid10, d.sidewalk, d.heatCells);
    indexCache.set(d, ix);
  }
  return ix;
}

function windowShade(cfg: AppConfig, d: DistrictData, r: ResultArrays): { today: Uint8Array; after: Uint8Array } {
  const idx = windowIndices(cfg);
  let today = todayCache.get(d);
  if (!today) {
    today = sidewalkShade(d.shadeBase, d.sidewalk.length, "window", idx);
    todayCache.set(d, today);
  }
  let after = afterCache.get(r);
  if (!after) {
    after = sidewalkShade(d.shadeThen ?? d.shadeBase, d.sidewalk.length, "window", idx, { pos: r.shadePos, values: r.shadeAfter });
    afterCache.set(r, after);
  }
  return { today, after };
}

const perAcre = (trees: number, m2: number) => (m2 > 0 ? (trees / (m2 / M2_PER_ACRE)).toFixed(1) : "–");
const shadeCell = (a: number | null, b: number | null) =>
  a === null || b === null ? "–" : pct(a) === pct(b) ? pct(a) : `${pct(a)} → ${pct(b)}`;

/** The figures for the map view, or null before the district and its results are on screen. */
export function useInView(s: Summary | null, arrays: ResultArrays | null): ViewStatsResult | null {
  const cfg = useStore((st) => st.cfg)!;
  const d = useStore((st) => st.district);
  const quad = useStore((st) => st.viewQuad);
  return useMemo(() => {
    if (!s || !arrays || !d || !quad || d.meta.id !== s.district.id) return null;
    const { today, after } = windowShade(cfg, d, arrays);
    return viewStats({
      index: viewIndex(d),
      quad,
      sites: arrays.sites,
      shadeToday: today,
      shadeAfter: after,
      heatToday: d.heatBase,
      heatAfter: arrays.heatAfter,
      rangeC: s.heat.rangeC,
    });
  }, [cfg, d, quad, s, arrays]);
}

/** True when part of the district is on screen, but not all of it: the in-view figures differ. */
export const isZoomedIn = (v: ViewStatsResult | null): v is ViewStatsResult =>
  v !== null && v.districtShare > 0 && v.districtShare < ALL_IN_VIEW;

const groupCache = new WeakMap<ResultArrays, Int8Array>();

/** Each new tree's who-would-plant group (index into cfg.whoGroups, -1 for none). */
function siteGroups(cfg: AppConfig, r: ResultArrays): Int8Array {
  let g = groupCache.get(r);
  if (!g) {
    const of = groupOfLandClass(cfg);
    const byClass = r.sites.classes.map((c) => of.get(c) ?? -1);
    g = Int8Array.from(r.sites.cls, (c) => byClass[c] ?? -1);
    groupCache.set(r, g);
  }
  return g;
}

export interface InViewFigures {
  v: ViewStatsResult;
  /** Sidewalk in shade in view at the hour on the map, today and planted (null with no sidewalk). */
  hourToday: number | null;
  hourAfter: number | null;
}

/**
 * The results panel's "In view" figures: new trees (by who would plant), afternoon shade and heat
 * for the map view, and shade at the hour on the map. Null until the district and results are on
 * screen.
 */
export function useInViewFigures(s: Summary | null, arrays: ResultArrays | null, hour: number): InViewFigures | null {
  const cfg = useStore((st) => st.cfg)!;
  const d = useStore((st) => st.district);
  const quad = useStore((st) => st.viewQuad);
  return useMemo(() => {
    if (!s || !arrays || !d || !quad || d.meta.id !== s.district.id) return null;
    const { today, after } = windowShade(cfg, d, arrays);
    const base = {
      index: viewIndex(d),
      quad,
      sites: arrays.sites,
      heatToday: d.heatBase,
      heatAfter: arrays.heatAfter,
      rangeC: s.heat.rangeC,
    };
    const v = viewStats({ ...base, shadeToday: today, shadeAfter: after, siteGroup: siteGroups(cfg, arrays), groups: cfg.whoGroups.length });
    const hi = Math.max(0, cfg.hours.indexOf(hour));
    const hToday = sidewalkShade(d.shadeBase, d.sidewalk.length, hi, [hi]);
    const hAfter = sidewalkShade(d.shadeThen ?? d.shadeBase, d.sidewalk.length, hi, [hi], { pos: arrays.shadePos, values: arrays.shadeAfter });
    const h = viewStats({ ...base, shadeToday: hToday, shadeAfter: hAfter });
    return { v, hourToday: h.shadeToday, hourAfter: h.shadeAfter };
  }, [cfg, d, quad, s, arrays, hour]);
}

/** In view against the whole district, for Detailed outcomes. */
export function ViewTable({ summary: s, arrays }: { summary: Summary; arrays: ResultArrays }) {
  const cfg = useStore((st) => st.cfg)!;
  const d = useStore((st) => st.district);
  const v = useInView(s, arrays);
  if (!d || !v) return null;
  const same = cfg.heatDisplay.aboutTheSameC;
  const district = {
    trees: int(s.trees.new),
    density: perAcre(s.trees.new, d.meta.stats.cdAreaM2),
    shade: shadeCell(s.shade.windowToday, s.shade.windowAfter),
    heat: coolerShortF(s.heat.meanChangeC, same),
  };
  const all = v.districtShare >= ALL_IN_VIEW;
  const none = v.districtShare <= 0;
  const view = all
    ? district
    : {
        trees: int(v.trees),
        density: perAcre(v.trees, v.areaM2),
        shade: shadeCell(v.shadeToday, v.shadeAfter),
        heat: v.heatChangeC === null ? "–" : coolerShortF(v.heatChangeC, same),
      };
  const share = all ? "all" : v.districtShare < 0.01 ? "less than 1%" : pct(v.districtShare);

  return (
    <div className="viewstats" aria-live="polite">
      {none ? (
        <p className="viewstats__none">The district is out of view.</p>
      ) : (
        <table className="tbl tbl--view">
          <thead>
            <tr><th /><th>In view</th><th>District</th></tr>
          </thead>
          <tbody>
            <tr><td>New trees</td><td>{view.trees}</td><td>{district.trees}</td></tr>
            <tr><td>Per acre</td><td>{view.density}</td><td>{district.density}</td></tr>
            <tr><td>Sidewalk shade</td><td>{view.shade}</td><td>{district.shade}</td></tr>
            <tr><td>Felt heat</td><td>{view.heat}</td><td>{district.heat}</td></tr>
          </tbody>
        </table>
      )}
      <p className="viewstats__note">
        {none ? "" : `In view: ${share} of the district. `}Shade and heat are for {s.shade.window} on a clear July day; heat is
        the average over all ground.
      </p>
    </div>
  );
}
