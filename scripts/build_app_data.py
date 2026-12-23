"""Build the tool's per-district data from the v1.1 data package.

Reads package/<cd>/vectors_<cd>.gpkg and tree_canopy_2021_<cd>.gpkg and writes, under
build/app-data/ (the same layout as the S3 data bucket):

    data/v1/config.json                    config/app.json + the dataset registry + config/jump_to.json, for browsers
    data/v1/overview.json                  the opening citywide map: borough outlines and the pilot districts
    data/v1/<cd>/meta.json                 frame, grids, sun, district stats
    data/v1/<cd>/{buildings,ground,lots,trees,places}.json   base layers (decimeters, local frame);
                                           buildings and trees carry in = 1 inside the district line
    data/v1/<cd>/sidewalk.u32              2 m sidewalk cells (flat index, row 0 = south)
    data/v1/<cd>/sidewalk_near.u8          bit k set = within reach of priority component k
    data/v1/<cd>/shade_base.u8             baseline shade [hour][sidewalk cell], 0..255
    data/v1/<cd>/heat_cells.u32, heat_base.u8   10 m heat grid cells and baseline felt heat
    data/v1/<cd>/context.json              the surrounding city (written by scripts/build_context.py)
    data/v1/<cd>/shade_then.u8, trees_then.json   today's trees in the horizon year of config/baseline.json:
                                           sidewalk shade as shade_base.u8, and each tree's height and crown
    pipeline-data/v1/<cd>/...              what the pipeline needs (see canopy_pipeline.district)

Real: buildings, sidewalks, roads, parks, lots, today's trees and the planting sites (NYC Parks'
empty street spaces and the planting-land layout of scripts/planting_land.py, which must run
first). Synthetic or approximate: priority places, shade and heat (see config/datasets.json).

    uv run python scripts/build_app_data.py [--cd 202 305 404] [--out build/app-data]
    uv run python scripts/build_app_data.py --stats-only     after a change to config that moves
        results but not the district files (the growth model, a results version): rewrites
        config.json and what each switch adds in meta.json from the files already built, and
        needs no package
    uv run python scripts/build_app_data.py --todays-trees [--package DIR]     after a change to
        config/baseline.json: redraws today's trees at their size in the horizon year and their
        shade (then.npz, shade_then.u8, trees_then.json) for districts already built, and
        touches nothing else. A full build writes these files too.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from canopy_pipeline import baseline as baseline_mod
from canopy_pipeline import baseline_map
from canopy_pipeline import sites as sites_format
from canopy_pipeline.config import load_config
from canopy_pipeline.district import clear_cache, load_district
from canopy_pipeline.grid import Grid
from canopy_pipeline.landclass import lot_classes
from canopy_pipeline.prep import baseline_shade, heat_at, heat_inputs, shade_gain
from canopy_pipeline.select import in_district, parts
from canopy_pipeline.store import (
    LocalStore,
    read_json,
    read_npz,
    write_array,
    write_json,
    write_npz,
)
from canopy_pipeline.sun import design_day_positions
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import MultiPolygon, Polygon

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package"
FT = 0.3048

# Every source used here must be in config/datasets.json.
USES = [
    "cd-boundaries", "building-footprints", "planimetric-sidewalk", "planimetric-roadbed",
    "planimetric-public-plazas", "mappluto", "lion", "parks-properties", "forestry-tree-points",
    "tnc-canopy-2021", "tnc-canopy-change", "landcover-2021", "bus-stops", "subway-entrances", "schools", "older-adult-centers", "nycha",
    "health-libraries", "residential-units",
    "playgrounds", "shopping-streets", "planting-spaces", "tnc-practical-canopy-2026", "tree-sizes",
    "urban-tree-database", "tree-survival-studies", "canopy-targets",
]
NOT_SUBWAY = ("AMTRAK", "HELLGATE", "LIRR", "LONG ISLAND", "FREIGHT", "BAY RIDGE", "MONTAUK",
              "PORT MORRIS", "OAK POINT", "SPUR", "METRO NORTH", "METRO-NORTH", "HARLEM", "HUDSON",
              "NEW HAVEN", "CSX", "CONRAIL", "RR", "RAILROAD", "YARD")


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# --- geometry helpers ------------------------------------------------------------------------
def ring_dm(coords) -> list[int]:
    a = np.round(np.asarray(coords)[:, :2] * 10).astype(np.int64)
    return a.reshape(-1).tolist()


def polys_dm(geom, tol: float) -> list[list[list[int]]]:
    """Polygon/MultiPolygon -> [[outer, hole, ...], ...] in decimeters."""
    if geom is None or geom.is_empty:
        return []
    g = geom.simplify(tol, preserve_topology=True) if tol else geom
    parts = list(g.geoms) if isinstance(g, MultiPolygon) else [g] if isinstance(g, Polygon) else [
        p for p in getattr(g, "geoms", []) if isinstance(p, Polygon)
    ]
    out = []
    for p in parts:
        if p.is_empty or p.area < 1:
            continue
        out.append([ring_dm(p.exterior.coords)] + [ring_dm(r.coords) for r in p.interiors if Polygon(r).area > 4])
    return out


class Raster:
    def __init__(self, grid: Grid):
        self.grid = grid
        self.transform = from_origin(grid.x0, grid.y0 + grid.ny * grid.cell, grid.cell, grid.cell)

    def burn(self, shapes, fill=0, dtype="uint8", all_touched=False) -> np.ndarray:
        shapes = [(g, v) for g, v in shapes if g is not None and not g.is_empty]
        if not shapes:
            return np.full(self.grid.shape, fill, dtype)
        a = rasterize(shapes, out_shape=self.grid.shape, transform=self.transform, fill=fill,
                      dtype=dtype, all_touched=all_touched)
        return a[::-1].copy()  # row 0 = south

    def mask(self, geoms, all_touched=False) -> np.ndarray:
        return self.burn(((g, 1) for g in geoms), all_touched=all_touched).astype(bool)

    def sample(self, a: np.ndarray, x, y, default=0):
        c, r = self.grid.col_row(x, y)
        ok = (c >= 0) & (c < self.grid.nx) & (r >= 0) & (r < self.grid.ny)
        out = np.full(len(c), default, a.dtype)
        out[ok] = a[r[ok], c[ok]]
        return out


# --- land control --------------------------------------------------------------------------
def lot_components(cfg, lots: gpd.GeoDataFrame, cls: pd.Series) -> dict[str, np.ndarray]:
    """Priority components read straight from tax lots (boolean per lot). Approximations of the
    Brief's per-segment components until the real method (units x household size, percentiles
    per sidewalk segment) is built."""
    lc = cfg["lotComponents"]
    units = pd.to_numeric(lots["UnitsRes"], errors="coerce").fillna(0).values
    res = units > 0
    cut = np.quantile(units[res], 1 - lc["residentsTopShare"]) if res.any() else np.inf
    return {
        "residents": res & (units >= cut),
        "public_housing": (cls == "public_housing").values,
    }


# --- priority places ---------------------------------------------------------------------------
def merged_lines(gdf: gpd.GeoDataFrame, by: str):
    for name, grp in gdf.groupby(by):
        m = shapely.line_merge(shapely.union_all(grp.geometry.values))
        for part in getattr(m, "geoms", [m]):
            if part.length > 0:
                yield name, part


def points_along(line, every: float, start: float, offset: float = 0.0, alternate: bool = True):
    out = []
    d, k = start, 0
    while d < line.length - start / 2:
        p = line.interpolate(d)
        if offset:
            a, b = line.interpolate(max(0, d - 1)), line.interpolate(min(line.length, d + 1))
            dx, dy = b.x - a.x, b.y - a.y
            n = math.hypot(dx, dy) or 1
            s = offset * (1 if (k % 2 == 0 or not alternate) else -1)
            p = shapely.Point(p.x - dy / n * s, p.y + dx / n * s)
        out.append(p)
        d += every
        k += 1
    return out


def build_places(cfg, lots, cls, lion, parks, aoi, cd_km2, rng):
    """Place layers by id. Returns {layer_id: [geometries]} (points, lines or polygons)."""
    places = {p["id"]: [] for p in cfg["placeLayers"]}
    street = lion[(lion["FeatureTyp"] == "0") & (lion["RW_TYPE"].str.strip() == "1")]
    wide = street[pd.to_numeric(street["StreetWidth_Min"], errors="coerce").fillna(0) >= 50]
    for _, line in merged_lines(wide, "Street"):
        if line.length >= 400:
            places["bus_stop"] += points_along(line, 300, 100, offset=9)
    rail = lion[(lion["FeatureTyp"] == "1") & lion["Street"].fillna("").str.contains("LINE")]
    rail = rail[~rail["Street"].str.upper().str.contains("|".join(NOT_SUBWAY))]
    for _, line in merged_lines(rail, "Street"):
        if line.length >= 300:
            places["subway_entrance"] += points_along(line, 800, 250, offset=14)
    bc = lots["BldgClass"].fillna("")
    places["school"] = list(lots[bc.str.startswith("W")].geometry.values)
    places["health_library"] = list(lots[bc.str.startswith(("I", "N")) | (bc == "P8")].geometry.values)
    inst = lots[(lots["LandUse"] == "08") & ~bc.str.startswith("W")]
    n = min(len(inst), max(3, round(cd_km2 * 1.0)))
    if n:
        pick = rng.choice(len(inst), size=n, replace=False)
        places["older_adult_center"] = [g.representative_point() for g in inst.geometry.values[pick]]
    nycha = shapely.union_all(lots[cls == "public_housing"].geometry.buffer(3).values).buffer(-3)
    places["public_housing"] = [g for g in getattr(nycha, "geoms", [nycha]) if not g.is_empty and g.area > 500]
    places["playground"] = list(parks[parks["typecategory"].isin(["Playground", "Jointly Operated Playground"])].geometry.values)
    retail = lots[lots["LandUse"].isin(["04", "05"]) & (pd.to_numeric(lots["RetailArea"], errors="coerce").fillna(0) > 0)]
    if len(retail) and len(street):
        tree = shapely.STRtree(retail.geometry.representative_point().values)
        segs = street.geometry.values
        pairs = tree.query(segs, predicate="dwithin", distance=30)
        counts = np.bincount(pairs[0], minlength=len(segs))
        places["shopping_street"] = list(segs[counts >= 3])
    for k, geoms in places.items():
        places[k] = [g for g in geoms if g is not None and not g.is_empty and g.intersects(aoi)]
    return places


def fetched_places(cfg, crs, aoi) -> tuple[dict, dict]:
    """Real places from scripts/fetch_priority_places.py (package/places/<type>.geojson), which
    replace the synthetic or approximate ones of the same type."""
    folder = PACKAGE / "places"
    report = json.loads((folder / "_report.json").read_text()) if (folder / "_report.json").exists() else {}
    out, src = {}, {}
    for p in cfg["placeLayers"]:
        f = folder / f"{p['id']}.geojson"
        if not f.exists():
            continue
        g = gpd.read_file(f)
        g = g[g.geometry.notna()].to_crs(crs)
        out[p["id"]] = [x for x in g.geometry.values if x.intersects(aoi)]
        r = report.get(p["id"], {})
        src[p["id"]] = f"fetched: {r.get('name', f.name)}, {r.get('source', '')} ({r.get('fetched', 'date unknown')})"
    return out, src


def places_json(cfg, places) -> dict:
    """Pins for the Priorities view: l = place layer, t = the priority component it feeds (-1 for
    an overlay that feeds none)."""
    comp = [c["id"] for c in cfg["priorityComponents"]]
    feats = []
    for k, p in enumerate(cfg["placeLayers"]):
        t = comp.index(p["component"]) if p.get("component") else -1
        for g in places[p["id"]]:
            pin = g.representative_point() if g.geom_type != "Point" else g
            f = {"l": k, "t": t, "pin": [round(pin.x * 10), round(pin.y * 10)]}
            if g.geom_type in ("LineString", "MultiLineString"):
                f["lines"] = [ring_dm(part.coords) for part in getattr(g, "geoms", [g])]
            elif g.geom_type in ("Polygon", "MultiPolygon"):
                f["polys"] = polys_dm(g, 0.5)
            feats.append(f)
    return {"layers": [p["id"] for p in cfg["placeLayers"]], "components": comp, "features": feats}


# --- candidate sites ---------------------------------------------------------------------------
def street_candidates(lion, R: Raster, sidewalk, building_near, ftrees, tnc_xy, tnc_r):
    street = lion[(lion["FeatureTyp"] == "0") & (lion["RW_TYPE"].str.strip() == "1")]
    width = pd.to_numeric(street["StreetWidth_Min"], errors="coerce").fillna(32).values * FT
    pts, widths = [], []
    for geom, w in zip(street.geometry.values, width):
        for line in getattr(geom, "geoms", [geom]):
            if line.length < 25:
                continue
            for side in (1, -1):
                off = shapely.offset_curve(line, side * (w / 2 + 1.0))
                for part in getattr(off, "geoms", [off]):
                    if part.is_empty or part.length < 20:
                        continue
                    d = np.arange(9.0, part.length - 9.0, 7.6)
                    if len(d):
                        pts.append(shapely.line_interpolate_point(part, d))
                        widths.append(np.full(len(d), w))
    if not pts:
        return np.zeros((0, 2)), np.zeros(0)
    p = np.concatenate(pts)
    w = np.concatenate(widths)
    xy = shapely.get_coordinates(p)
    ok = R.sample(sidewalk.astype(np.uint8), xy[:, 0], xy[:, 1]).astype(bool)
    xy, w = xy[ok], w[ok]
    if len(ftrees):
        _, dist = shapely.STRtree(ftrees).query_nearest(shapely.points(xy), return_distance=True, all_matches=False)
        ok = dist >= 5.0
        xy, w = xy[ok], w[ok]
    if len(tnc_xy):
        idx, dist = shapely.STRtree(shapely.points(tnc_xy)).query_nearest(shapely.points(xy), return_distance=True, all_matches=False)
        ok = dist >= 0.8 * tnc_r[idx[1]]
        xy, w = xy[ok], w[ok]
    key = np.round(xy / 5).astype(np.int64)  # dedupe where offsets from crossing streets meet
    _, first = np.unique(key[:, 0] * 10**7 + key[:, 1], return_index=True)
    first.sort()
    xy, w = xy[first], w[first]
    near = R.sample(building_near, xy[:, 0], xy[:, 1])  # 0 none within 8 m, 1 within 8, 2 within 5, 3 within 3.5
    size = np.where(near >= 3, 0, np.where((near == 0) & (w >= 12), 2, 1))
    return xy, size


def lot_candidates(R: Raster, lot_idx, lot_cls_id, ok_mask, building_near, spacing, rng):
    g = R.grid
    xs = np.arange(g.x0 + spacing / 2, g.x0 + g.nx * g.cell, spacing)
    ys = np.arange(g.y0 + spacing / 2, g.y0 + g.ny * g.cell, spacing)
    X, Y = np.meshgrid(xs, ys)
    X = (X + rng.uniform(-1.5, 1.5, X.shape)).ravel()
    Y = (Y + rng.uniform(-1.5, 1.5, Y.shape)).ravel()
    keep = R.sample(ok_mask.astype(np.uint8), X, Y).astype(bool)
    X, Y = X[keep], Y[keep]
    lot = R.sample(lot_idx, X, Y, default=-1)
    near = R.sample(building_near, X, Y)
    size = np.where(near == 0, 2, np.where(near == 1, 1, 0))
    keep = (lot >= 0) & (near < 3)
    return np.stack([X[keep], Y[keep]], 1), size[keep], lot[keep], lot_cls_id[lot[keep]]


def read_sites_layer(path: Path, layer: str, crs: str) -> tuple[np.ndarray, dict, np.ndarray]:
    """One layer of a planting sites file: (xy in the file's feet, text columns, xy in crs)."""
    g = gpd.read_file(path, layer=layer)
    g = g[g.geometry.notna()]
    cols = {c: g[c].fillna("").astype(str).values for c in g.columns if c != "geometry"}
    return shapely.get_coordinates(g.geometry.values), cols, shapely.get_coordinates(g.to_crs(crs).geometry.values)


def planned_sites(cfg, cd: str, crs: str, lots, lot_cls_id, class_ids):
    """The planting sites file (canopy_pipeline.sites, docs/app/planting-sites-contract.md):
    NYC Parks' empty street spaces and the sites of the layout config siting.sites names.
    Returns street xy and size and how many of them (the first ones) are Parks' beds, then lot
    xy, size, lot index, land class and whether on paved ground. A site on a tax lot takes the
    lot's land class (canopy_pipeline.landclass), so trees and lots always agree; one off
    every lot is a street site or stands in a park."""
    sc = cfg["siting"]["sites"]
    path = ROOT / sc["dir"] / sites_format.file_name(cd)
    if not path.exists():
        raise SystemExit(f"missing {path}: run scripts/planting_land.py first")
    size_ids = [t["id"] for t in cfg["treeSizes"]]
    default_size = size_ids.index(sc["size"])

    def sizes(cols: dict, n: int) -> np.ndarray:  # per site, or the config's size where none is given
        given = cols.get("size", np.full(n, "", dtype=object))
        return np.array([size_ids.index(v) if v else default_size for v in given], np.uint8)

    _, sp_cols, sp_xy = read_sites_layer(path, sites_format.STREET_SPACES_LAYER, crs)
    layer = sites_format.layout_layer(sc["layout"])
    ft_xy, cols, xy = read_sites_layer(path, layer, crs)
    bad = sites_format.problems(cols, ft_xy[:, 0], ft_xy[:, 1], class_ids, size_ids)
    if bad:
        raise SystemExit(f"{path} layer {layer} is not a valid planting sites file:\n  " + "\n  ".join(bad))
    street = cols["land_class"] == sites_format.STREET
    lot_of = {str(b): i for i, b in enumerate(lots["BBL"].values)}
    lot = np.array([lot_of.get(b, -1) if b else -1 for b in cols["bbl"]], np.int64)
    in_park = (lot < 0) & (cols["land_class"] == "park")
    keep = ~street & ((lot >= 0) | in_park)
    cls = np.where(lot >= 0, lot_cls_id[np.maximum(lot, 0)], class_ids.index("park")).astype(np.uint8)
    paved = cols["ground"] == "paved"
    size = sizes(cols, len(xy))
    log(cd, f"planned sites ({sc['layout']}): {len(sp_xy)} Parks street spaces, {int(street.sum())} on medians, "
            f"{int(keep.sum())} on lots and parks ({int((paved & keep).sum())} on paved ground), "
            f"{int((~street & ~keep).sum())} dropped (their tax lot is not in the package)")
    return (np.concatenate([sp_xy, xy[street]]), np.concatenate([sizes(sp_cols, len(sp_xy)), size[street]]), len(sp_xy),
            xy[keep], size[keep], lot[keep].astype(np.int32), cls[keep], paved[keep])


PAVED_CLASS = 7  # land cover 2021: other impervious (parking lots, paved yards, driveways)
LANDCOVER_DECIMATE = 8  # read the 6 inch raster at 4 ft, from its overviews


def box_sum(a: np.ndarray, n: int, ending: bool) -> np.ndarray:
    """Sum of a over the n x n window that starts at each cell, or (ending) ends at it."""
    pad = ((n - 1, 0), (n - 1, 0)) if ending else ((0, n - 1), (0, n - 1))
    s = np.pad(np.pad(a.astype(np.int32), pad).cumsum(0).cumsum(1), ((1, 0), (1, 0)))
    return s[n:, n:] - s[:-n, n:] - s[n:, :-n] + s[:-n, :-n]


def on_paved_ground(path: Path, crs: str, x, y, min_width_m: float) -> np.ndarray:
    """Per point (district frame, meters), whether it stands on paved ground at least
    min_width_m wide: land cover class 7, opened with a square of that width so driveways,
    walks and slivers drop out."""
    with rasterio.open(path) as src:
        k = LANDCOVER_DECIMATE
        lc = src.read(1, out_shape=(src.height // k, src.width // k))
        tf = src.transform * src.transform.scale(src.width / lc.shape[1], src.height / lc.shape[0])
        to_src = Transformer.from_crs(crs, src.crs, always_xy=True)
        cell_m = abs(tf.a) * src.crs.linear_units_factor[1]
    paved = lc == PAVED_CLASS
    n = max(1, round(min_width_m / cell_m))
    fits = box_sum(paved, n, ending=False) == n * n  # an n x n square of pavement starts here
    wide = (box_sum(fits, n, ending=True) > 0) & paved  # the cell lies inside such a square
    px, py = to_src.transform(np.asarray(x, float), np.asarray(y, float))
    col, row = ~tf * (px, py)
    col, row = np.floor(col).astype(int), np.floor(row).astype(int)
    ok = (row >= 0) & (row < wide.shape[0]) & (col >= 0) & (col < wide.shape[1])
    out = np.zeros(len(col), bool)
    out[ok] = wide[row[ok], col[ok]]
    return out


# --- main build ----------------------------------------------------------------------------------
def building_heights(R: Raster, bld) -> tuple[np.ndarray, np.ndarray]:
    """(height of each building in meters, the same burned onto the grid, tallest on top)."""
    h = pd.to_numeric(bld["height_roof"], errors="coerce").fillna(0).values * FT
    h = np.where(h > 2, np.minimum(h, 250), 8.0)
    order = np.argsort(h)
    return h, R.burn(((g, float(v)) for g, v in zip(bld.geometry.values[order], h[order])), dtype="float32")


def trees_today(tnc, aoi) -> dict:
    """Today's trees inside the area of interest: x, y, height and crown radius in meters."""
    txy = shapely.get_coordinates(tnc.geometry.values)
    inside = shapely.contains_xy(aoi, txy[:, 0], txy[:, 1])
    tnc, txy = tnc[inside], txy[inside]
    return {
        "x": txy[:, 0], "y": txy[:, 1],
        "h": np.clip(tnc["Height"].values * FT, 2.5, 40), "r": np.clip(tnc["Radius"].values * FT, 0.8, 16),
    }


def tree_land_classes(R: Raster, trees: dict, parks, lots, lot_cls_id: np.ndarray, class_ids: list[str]) -> np.ndarray:
    """The kind of land each of today's trees stands on, as scripts/baseline_inputs.py sorts
    the canopy: the street unless the trunk is in a park or on a lot, a lot's class over a
    park's."""
    land = np.full(R.grid.shape, class_ids.index("street"), np.uint8)
    land[R.mask(parks.geometry.values)] = class_ids.index("park")
    lot_idx = R.burn(((g, i) for i, g in enumerate(lots.geometry.values)), fill=-1, dtype="int32")
    on_lot = lot_idx >= 0
    land[on_lot] = lot_cls_id[lot_idx[on_lot]]
    return R.sample(land, trees["x"], trees["y"], default=class_ids.index("street"))


def write_then(cfg: dict, store: LocalStore, cd: str, grid: Grid, height: np.ndarray, trees: dict,
               tree_cls: np.ndarray, class_ids: list[str], suns: list[dict], sw_cells: np.ndarray,
               in_district: np.ndarray):
    """Today's trees at their simulated size in the horizon year (canopy_pipeline.baseline_map)
    and the shade they and the buildings cast, stored beside today's. Written whatever
    config baseline.model says, so the model can be switched on without a rebuild.
    in_district: which trees stand inside the district line (the rest are in the buffer)."""
    b = baseline_mod.load_baseline()
    then, rows = baseline_map.crowns_then(grid, trees, tree_cls, class_ids, b, cd)
    for r in rows:
        how = (f"trunks +{r['trunkCmPerYear']:.2f} cm a year" if r["trunkCmPerYear"] is not None else "")
        how += (", " if how and r["crownRatio"] != 1 else "") + (f"crowns x{r['crownRatio']:.2f} wide" if r["crownRatio"] != 1 else "")
        log(cd, f"{b['horizonYear']} crowns {r['id']:<16} {r['trees']:>6} trees, canopy x{r['canopyFactor']:.2f}, "
                f"{how or 'as today'} (drawn x{r['drawnFactor']:.2f})")
    published = baseline_map.published_factors(grid, trees, tree_cls, class_ids, b, cd, inside=in_district)
    for r in published["rows"]:
        log(cd, f"{b['horizonYear']} by published rates, {100 * r['deathsPerYear']:.0f}% of trees dying a year: "
                f"canopy x{r['factor']:.2f} ({r['treesLost']:,} of {published['trees']:,} trees lost, "
                f"{r['treesReplaced']:,} replaced)")
    hours = cfg["hours"]
    win = [x for x in hours if cfg["heatWindow"]["from"] <= x <= cfg["heatWindow"]["to"]]

    def shade_log(s, sh):
        log(cd, f"{b['horizonYear']} shade {s['hour']:>2}:00 sidewalk shaded {sh.reshape(-1)[sw_cells].mean():.2f}")

    full = baseline_shade(grid, height, then, suns, cfg, log=shade_log)
    base_sw = full.reshape(len(hours), -1)[:, sw_cells]
    sig = baseline_map.signature(cfg, b, cd)
    v = cfg["dataVersion"]
    pp, dp = f"pipeline-data/{v}/{cd}/", f"data/{v}/{cd}/"
    write_npz(store, pp + baseline_map.FILE, base_sw=base_sw, base_win=full[[hours.index(x) for x in win]],
              signature=np.str_(sig))
    write_array(store, dp + "shade_then.u8", base_sw)
    write_json(store, dp + "trees_then.json", {k: np.round(then[k] * 10).astype(int).tolist() for k in ("h", "r")})
    return {"model": b["model"], "year": int(b["horizonYear"]), "signature": sig, "byClass": rows,
            "published": published}


def build_todays_trees(cfg: dict, dmeta: dict, store: LocalStore):
    """Rewrite one built district's files for today's trees in the horizon year (write_then)
    from the package, leaving every other file as it is. Before writing, today's shade is drawn
    again from the same layers and compared with the stored one, so a package that differs
    from the one the district was built with is caught."""
    cd = dmeta["id"]
    v = cfg["dataVersion"]
    pp = f"pipeline-data/{v}/{cd}/"
    meta = read_json(store, pp + "meta.json")
    vec = PACKAGE / cd / f"vectors_{cd}.gpkg"
    can = PACKAGE / cd / f"tree_canopy_2021_{cd}.gpkg"
    if not vec.exists() or not can.exists():
        raise SystemExit(f"missing {vec} or {can}: fetch the v1.1 package first (docs/fetch_all.sh)")
    crs = meta["crs"]

    def L(layer, path=vec):
        g = gpd.read_file(path, layer=layer)
        return g[g.geometry.notna()].to_crs(crs)

    grid = Grid.from_dict(meta["grid2"])
    R = Raster(grid)
    log(cd, "today's trees: reading layers")
    aoi = L("aoi_buffer300m").geometry.iloc[0]
    _h, height = building_heights(R, L("building_footprints"))
    trees = trees_today(L("tree_centroids", can), aoi)
    if len(trees["x"]) != meta["stats"]["treesToday"]:
        raise SystemExit(f"{cd}: the package has {len(trees['x'])} trees, the built district {meta['stats']['treesToday']}")
    lots = L("mappluto").reset_index(drop=True)
    class_ids = [c["id"] for c in cfg["landClasses"]]
    lot_cls_id = np.array([class_ids.index(c) for c in lot_classes(lots)], np.uint8)
    tree_cls = tree_land_classes(R, trees, L("parks_properties"), lots, lot_cls_id, class_ids)

    g = read_npz(store, pp + "grid.npz")
    sw_cells = g["sw_cells"]
    if "baseline" not in meta:  # today's shade is the build's own (not re-baselined from a drop)
        again = baseline_shade(grid, height, trees, meta["sun"], cfg).reshape(len(cfg["hours"]), -1)[:, sw_cells]
        off = float((again != g["base_sw"]).mean())
        log(cd, f"today's shade drawn again: {100 * off:.3f}% of sidewalk cell-hours differ from the stored one")
        if off > 0.001:
            raise SystemExit(f"{cd}: the package does not reproduce the district's shade today; rebuild the district")
    in_district = R.sample(g["cd"].astype(bool), trees["x"], trees["y"]).astype(bool)
    meta["then"] = write_then(cfg, store, cd, grid, height, trees, tree_cls, class_ids, meta["sun"], sw_cells,
                              in_district)
    for prefix in ("pipeline-data", "data"):
        write_json(store, f"{prefix}/{v}/{cd}/meta.json", meta)
    clear_cache()


def build_district(cfg: dict, dmeta: dict, store: LocalStore, rng_seed: int = 7):
    cd = dmeta["id"]
    rng = np.random.default_rng(rng_seed + int(cd))
    vec = PACKAGE / cd / f"vectors_{cd}.gpkg"
    can = PACKAGE / cd / f"tree_canopy_2021_{cd}.gpkg"
    if not vec.exists() or not can.exists():
        raise SystemExit(f"missing {vec} or {can}: fetch the v1.1 package first (docs/fetch_all.sh)")
    log(cd, "reading layers")
    aoi0 = gpd.read_file(vec, layer="aoi_buffer300m")
    c = aoi0.to_crs(4326).geometry.iloc[0].centroid
    lon0, lat0 = round(c.x, 6), round(c.y, 6)
    crs = f"+proj=tmerc +lat_0={lat0} +lon_0={lon0} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m +no_defs"

    def L(layer, path=vec):
        g = gpd.read_file(path, layer=layer)
        return g[g.geometry.notna()].to_crs(crs)

    aoi = L("aoi_buffer300m").geometry.iloc[0]
    cdb = L("cd_boundary").geometry.iloc[0]
    bld = L("building_footprints")
    sidewalk_g = L("planimetric_sidewalk")
    road_g = L("planimetric_roadbed")
    plaza_g = L("planimetric_public_plazas")
    parks = L("parks_properties")
    lots = L("mappluto")
    lion = L("lion_streets")
    ftrees = L("forestry_tree_points")
    canopy_g = L("canopy_polygons", can)
    tnc = L("tree_centroids", can)

    minx, miny, maxx, maxy = aoi.bounds
    x0, y0 = math.floor(minx / 10) * 10, math.floor(miny / 10) * 10
    nx = math.ceil((maxx - x0) / 10) * 5
    ny = math.ceil((maxy - y0) / 10) * 5
    grid = Grid(x0, y0, 2.0, nx, ny)
    grid10 = grid.coarsen(5)
    R = Raster(grid)
    log(cd, f"grid {nx}x{ny} @2m, frame origin {lon0},{lat0}")

    # rasters ---------------------------------------------------------------------------------
    h, height = building_heights(R, bld)
    in_aoi = R.mask([aoi])
    in_cd = R.mask([cdb])
    building = height > 0.5
    ground = ~building
    road = R.mask(road_g.geometry.values) & ground
    sidewalk = (R.mask(sidewalk_g.geometry.values) | R.mask(plaza_g.geometry.values)) & ground & in_aoi
    park = R.mask(parks.geometry.values) & ground
    canopy = R.mask(canopy_g.geometry.values)
    bnear = np.zeros(grid.shape, np.uint8)
    for lvl, dist in ((1, 8.0), (2, 5.0), (3, 3.5)):
        bnear[R.mask(bld.geometry.buffer(dist).values)] = lvl

    cd_cells = int(in_cd.sum())
    canopy_pct = 100.0 * float((canopy & in_cd).sum()) / cd_cells
    log(cd, f"canopy today {canopy_pct:.1f}% of {cd_cells * 4 / 1e6:.2f} km2; sidewalk {sidewalk.sum() * 4 / 1e6:.3f} km2")

    # today's trees and the sun -----------------------------------------------------------------
    trees = trees_today(tnc, aoi)
    suns = design_day_positions(cfg, lat0, lon0)

    # baseline shade ------------------------------------------------------------------------------
    hours = cfg["hours"]
    win = [x for x in hours if cfg["heatWindow"]["from"] <= x <= cfg["heatWindow"]["to"]]
    sw_cells = np.flatnonzero(sidewalk.reshape(-1)).astype(np.uint32)
    def shade_log(s, sh):
        log(cd, f"shade {s['hour']:>2}:00 sun {s['elevation']:5.1f} deg az {s['azimuth']:5.1f}  "
                f"sidewalk shaded {sh.reshape(-1)[sw_cells].mean():.2f}")

    base_full = baseline_shade(grid, height, trees, suns, cfg, log=shade_log)
    base_sw = base_full.reshape(len(hours), -1)[:, sw_cells]
    base_win = base_full[[hours.index(x) for x in win]]

    # heat grid features and baseline -----------------------------------------------------------
    heat = heat_inputs(grid, ground, road, sidewalk, park | canopy, in_aoi, base_win, seed=int(cd))
    cells10 = heat["cells"]

    # land control ----------------------------------------------------------------------------------
    lots = lots.reset_index(drop=True)
    cls = lot_classes(lots)
    class_ids = [c["id"] for c in cfg["landClasses"]]
    lot_cls_id = np.array([class_ids.index(c) for c in cls], np.uint8)
    nameable_cats = {w["id"] for w in cfg["whoPlants"] if w.get("nameOwners")}
    nameable = {c["id"] for c in cfg["landClasses"] if c["whoPlants"] in nameable_cats}
    owners: list[str] = []
    owner_of_lot = np.full(len(lots), -1, np.int32)
    for i, (c_, name) in enumerate(zip(cls, lots["OwnerName"].fillna(""))):
        if c_ in nameable and name.strip():  # never record a private owner's name
            if name not in owners:
                owners.append(name)
            owner_of_lot[i] = owners.index(name)
    lot_idx = R.burn(((g, i) for i, g in enumerate(lots.geometry.values)), fill=-1, dtype="int32")

    # priority places and components ----------------------------------------------------------------
    # A component reaches a sidewalk from the place layers that feed it (each with its own
    # radius) and, for the lot-based ones, from the lots that front it.
    places = build_places(cfg, lots, cls, lion, parks, aoi, cd_cells * 4 / 1e6, rng)
    place_sources = {p["id"]: p.get("source", "") for p in cfg["placeLayers"]}
    fetched, fetched_src = fetched_places(cfg, crs, aoi)
    places.update(fetched)
    place_sources.update(fetched_src)
    comp_ids = [c["id"] for c in cfg["priorityComponents"]]
    lot_comp = lot_components(cfg, lots, cls)
    frontage = float(cfg["lotComponents"]["frontageM"])
    reach: dict[str, list[tuple[list, float]]] = {c: [] for c in comp_ids}  # component -> [(geometries, radius)]
    for p in cfg["placeLayers"]:
        if p.get("component") and places[p["id"]]:
            reach[p["component"]].append((places[p["id"]], float(p["radiusM"])))
    for cid, on in lot_comp.items():
        if cid == "public_housing" and reach[cid]:
            continue  # the NYCHA place layer already covers it (and may be the fetched, real one)
        if on.any():
            reach[cid].append((list(lots.geometry.values[on]), frontage))
    sw_near = np.zeros(len(sw_cells), np.uint8)
    for k, cid in enumerate(comp_ids):
        for geoms, radius in reach[cid]:
            m = R.mask([shapely.union_all([g.buffer(radius) for g in geoms])])
            sw_near |= (m.reshape(-1)[sw_cells].astype(np.uint8) << k)
    lot_pc = np.zeros(len(lots), np.uint8)  # bit k = the lot itself belongs to component k
    for cid, on in lot_comp.items():
        lot_pc |= (on.astype(np.uint8) << comp_ids.index(cid))
    log(cd, "places " + ", ".join(f"{k} {len(v)}" for k, v in places.items()))
    log(cd, "components " + ", ".join(
        f"{cid} {((sw_near >> k) & 1).mean():.0%} of sidewalk" for k, cid in enumerate(comp_ids)))

    # candidate planting sites ------------------------------------------------------------------------
    planned = cfg["siting"].get("sites")
    if planned:
        s_xy, s_size, n_beds, l_xy, l_size, l_lot, l_cls, l_paved = planned_sites(cfg, cd, crs, lots, lot_cls_id, class_ids)
    else:
        s_xy, s_size = street_candidates(lion, R, sidewalk, bnear, ftrees.geometry.values, trees_xy(trees), trees["r"])
        n_beds = len(s_xy)
    ok = ground & ~sidewalk & ~road & ~canopy & in_aoi & (bnear < 3)
    rail_lots = lots["LandUse"].isin(["07"]).values  # rail yards, depots, utilities: no trees
    if rail_lots.any():
        ok &= ~R.mask(lots.geometry.values[rail_lots])
    if not planned:
        l_xy, l_size, l_lot, l_cls = lot_candidates(R, lot_idx, lot_cls_id, ok, bnear, 7.0, rng)
        keep = class_ids.index("street") != l_cls
        l_xy, l_size, l_lot, l_cls = l_xy[keep], l_size[keep], l_lot[keep], l_cls[keep]
    xy = np.concatenate([s_xy, l_xy])
    cand = {
        "x": xy[:, 0].astype(np.float32), "y": xy[:, 1].astype(np.float32),
        "cls": np.concatenate([np.full(len(s_xy), class_ids.index("street"), np.uint8), l_cls]).astype(np.uint8),
        "size": np.concatenate([s_size, l_size]).astype(np.uint8),
        "lot": np.concatenate([np.full(len(s_xy), -1, np.int32), l_lot]).astype(np.int32),
    }
    cand["owner"] = np.where(cand["lot"] >= 0, owner_of_lot[np.maximum(cand["lot"], 0)], -1).astype(np.int32)
    n = len(cand["x"])
    # lot sites on paved ground are the Paved ground switch's; the other switches plant open ground
    paved = np.zeros(n, bool)
    paved[len(s_xy):] = l_paved if planned else on_paved_ground(
        PACKAGE / cd / f"landcover_2021_6in_{cd}.tif", crs, l_xy[:, 0], l_xy[:, 1], cfg["siting"]["pavedMinWidthM"])
    cand["paved"] = paved.astype(np.uint8)
    # an existing street-tree bed is a fixed place; every other site is one of many spots
    cand["bed"] = (np.arange(n) < n_beds).astype(np.uint8)
    log(cd, f"candidates {n} ({len(s_xy)} street, {len(l_xy)} lots, {int(paved.sum())} of them on paved ground)")

    # closeness to each priority component per candidate (1 at the place, 0 at its radius)
    pts = shapely.points(np.stack([cand["x"], cand["y"]], 1))
    prox = np.zeros((n, len(comp_ids)), np.uint8)
    for k, cid in enumerate(comp_ids):
        for geoms, radius in reach[cid]:
            _, d = shapely.STRtree(geoms).query_nearest(pts, return_distance=True, all_matches=False)
            prox[:, k] = np.maximum(prox[:, k], np.round(np.clip(1 - d / radius, 0, 1) * 255))
    cand["prox"] = prox

    cand["gain"] = shade_gain(grid, cand, base_full, sidewalk, ground, suns, cfg)
    cand["heat"] = heat_at(grid, heat, cand["x"], cand["y"])

    # write pipeline data -----------------------------------------------------------------------------
    v = cfg["dataVersion"]
    pp, dp = f"pipeline-data/{v}/{cd}/", f"data/{v}/{cd}/"
    boundary = polys_dm(cdb, 1.0)
    meta = {
        "id": cd, "code": dmeta["code"], "name": dmeta["name"], "short": dmeta["short"],
        "neighborhoods": dmeta["neighborhoods"],
        "origin": {"lon": lon0, "lat": lat0}, "crs": crs,
        "grid2": grid.to_dict(), "grid10": grid10.to_dict(),
        "sun": suns,
        "stats": {
            "canopyPct": round(canopy_pct, 3), "cdCells": cd_cells, "cdAreaM2": cd_cells * grid.cell**2,
            "sidewalkM2": float(len(sw_cells) * grid.cell**2), "treesToday": len(trees["x"]),
            "candidates": int(n), "candidatesInDistrict": 0, "parts": {},
        },
        "canopyGoal": dmeta["canopyGoal"],
        "placeSources": place_sources,
        "componentSources": {c["id"]: c.get("source", "") for c in cfg["priorityComponents"]},
        "boundary": boundary,
        "units": "coordinates are decimeters east/north of origin in the frame given by crs",
    }
    write_npz(store, pp + "grid.npz", ground=ground.astype(np.uint8), cd=in_cd.astype(np.uint8),
              canopy=canopy.astype(np.uint8), sw_cells=sw_cells, sw_near=sw_near,
              base_sw=base_sw, base_win=base_win)
    write_npz(store, pp + "heat.npz", **heat)
    write_npz(store, pp + "candidates.npz", **cand)
    write_json(store, pp + "owners.json", owners)
    # today's trees in the horizon year: their crowns and shade, beside today's
    tree_cls = tree_land_classes(R, trees, parks, lots, lot_cls_id, class_ids)
    meta["then"] = write_then(cfg, store, cd, grid, height, trees, tree_cls, class_ids, suns, sw_cells,
                              R.sample(in_cd, trees["x"], trees["y"]).astype(bool))
    write_json(store, pp + "meta.json", meta)

    clear_cache()
    dd = load_district(store, cfg, cd)
    meta["stats"]["candidatesInDistrict"] = int(in_district(dd).sum())
    # what each switch adds on its own, and all together, against the 30% yardstick
    meta["stats"]["parts"] = stats_parts(cfg, dd, cd)
    write_json(store, pp + "meta.json", meta)
    clear_cache()

    # write browser data --------------------------------------------------------------------------------
    write_json(store, dp + "meta.json", meta)
    write_json(store, dp + "buildings.json", {
        "h": [round(float(x), 1) for x in h],
        "p": [polys_dm(g, 0.3) for g in bld.geometry.values],
        # 1 = inside the district line, 0 = in the 300 m buffer (drawn faded: context only)
        "in": shapely.contains(cdb, shapely.point_on_surface(bld.geometry.values)).astype(int).tolist(),
    })
    write_json(store, dp + "ground.json", {
        k: [polys_dm(g, 0.5) for g in gs] for k, gs in (
            ("road", road_g.geometry.values), ("sidewalk", sidewalk_g.geometry.values),
            ("plaza", plaza_g.geometry.values), ("park", parks.geometry.values),
        )
    })
    write_json(store, dp + "lots.json", {
        "classes": class_ids,
        "c": lot_cls_id.tolist(),
        "pc": lot_pc.tolist(),
        "p": [polys_dm(g, 0.8) for g in lots.geometry.values],
    })
    write_json(store, dp + "trees.json", {
        **{k: np.round(trees[k] * 10).astype(int).tolist() for k in ("x", "y", "h", "r")},
        "in": R.sample(in_cd, trees["x"], trees["y"]).astype(int).tolist(),  # as for buildings
    })
    write_json(store, dp + "places.json", places_json(cfg, places))
    write_array(store, dp + "sidewalk.u32", sw_cells)
    write_array(store, dp + "sidewalk_near.u8", sw_near)
    write_array(store, dp + "shade_base.u8", base_sw)
    write_array(store, dp + "heat_cells.u32", cells10)
    write_array(store, dp + "heat_base.u8", np.round(heat["base_value"].reshape(-1)[cells10] * 255).astype(np.uint8))
    log(cd, "done")


def stats_parts(cfg, dd, cd: str) -> dict:
    """What each switch adds on its own, and all together, against the 30% yardstick. It follows
    config growth.model, so it is rebuilt whenever that changes (refresh_stats)."""
    pt = parts(dd, cfg)
    for k, r in pt["switches"].items():
        log(cd, f"{k:<8} {r['trees']:>6} trees, +{r['canopyPts']:.1f} points of canopy")
    log(cd, f"all      {pt['all']['trees']:>6} trees, canopy {pt['todayPct']:.1f}% -> {pt['all']['canopyPct']:.1f}%")
    return {
        "goalPct": pt["goalPct"],
        "switches": {k: {"trees": r["trees"], "canopyPts": round(r["canopyPts"], 2)} for k, r in pt["switches"].items()},
        "all": {**pt["all"], "canopyPct": round(pt["all"]["canopyPct"], 2)},
    }


def refresh_stats(cfg: dict, cd: str, store: LocalStore):
    """Rewrite meta.stats.parts of a district already built, in both copies of meta.json."""
    v = cfg["dataVersion"]
    meta = read_json(store, f"pipeline-data/{v}/{cd}/meta.json")
    clear_cache()
    meta["stats"]["parts"] = stats_parts(cfg, load_district(store, cfg, cd), cd)
    clear_cache()
    for prefix in ("pipeline-data", "data"):
        write_json(store, f"{prefix}/{v}/{cd}/meta.json", meta)


def build_overview(cfg, store):
    """The opening map: the five boroughs and the pilot districts, lon/lat, simplified."""
    def rings(geom, tol):
        g = shapely.simplify(geom, tol, preserve_topology=True)
        polys = list(g.geoms) if g.geom_type == "MultiPolygon" else [g]
        return [[[[round(x, 5), round(y, 5)] for x, y in r.coords] for r in [p.exterior, *p.interiors]] for p in polys]

    boroughs = gpd.read_file(ROOT / "package" / "context" / "borough_boundaries.geojson").to_crs(4326)
    cds = gpd.read_file(ROOT / "data" / "generative-canopy-community-districts.geojson").to_crs(4326)
    districts = []
    for d in cfg["districts"]:
        row = cds[cds.boro_cd.astype(str) == d["id"]]
        if len(row):
            g = row.geometry.union_all()
            c = g.representative_point()
            districts.append({"id": d["id"], "label": d["short"], "at": [round(c.x, 5), round(c.y, 5)], "rings": rings(g, 0.00005)})
    out = {
        "boroughs": [r for g in boroughs.geometry for r in rings(g, 0.0004)],
        "districts": districts,
        "bounds": [round(v, 5) for v in cds.total_bounds],
    }
    write_json(store, f"data/{cfg['dataVersion']}/overview.json", out)
    log("overview:", len(out["boroughs"]), "borough parts,", len(districts), "districts")


def trees_xy(trees):
    return np.stack([trees["x"], trees["y"]], 1)


def main():
    global PACKAGE
    ap = argparse.ArgumentParser()
    ap.add_argument("--cd", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "build" / "app-data"))
    ap.add_argument("--shared-only", action="store_true", help="write config.json and overview.json only, no districts")
    ap.add_argument("--stats-only", action="store_true",
                    help="rewrite config.json and what each switch adds from the district files already built")
    ap.add_argument("--todays-trees", action="store_true",
                    help="redraw today's trees in the horizon year and their shade for districts already built")
    ap.add_argument("--package", default=str(PACKAGE), help="the data package folder (default: package/ in the repo)")
    a = ap.parse_args()
    PACKAGE = Path(a.package)
    cfg = load_config()
    reg = json.loads((ROOT / "config" / "datasets.json").read_text())
    known = {d["id"] for d in reg["datasets"]}
    missing = [u for u in USES if u not in known]
    if missing:
        raise SystemExit(f"register these datasets in config/datasets.json first: {missing}")
    store = LocalStore(a.out)
    for d in cfg["districts"]:
        if a.shared_only or (a.cd and d["id"] not in a.cd):
            continue
        if a.todays_trees:
            build_todays_trees(cfg, d, store)
        if a.stats_only or a.todays_trees:
            refresh_stats(cfg, d["id"], store)
        else:
            build_district(cfg, d, store)
    if not (a.stats_only or a.todays_trees):  # the overview does not depend on the config's results settings
        build_overview(cfg, store)
    # the "Jump to" places per district (scripts/build_jump_to.py), when they have been built
    jump = ROOT / "config" / "jump_to.json"
    jump_to = {k: v for k, v in json.loads(jump.read_text()).items() if not k.startswith("_")} if jump.exists() else {}
    write_json(store, f"data/{cfg['dataVersion']}/config.json", {**cfg, "datasets": reg["datasets"], "jumpTo": jump_to})
    log("wrote", a.out)


if __name__ == "__main__":
    main()
