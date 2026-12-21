"""Planting land from TNC's Practical Canopy 2026 release, for the three pilot districts.

For each district this clips TNC's polygons to the district line, splits the area by land type
(MapPLUTO lots, Parks properties, everything else as right of way), marks every spot a tree
could stand on TNC's plantable ground, counts TNC's simulated street trees, and measures paved
ground on lots that TNC leaves out (the depaving question). Street trees come from NYC Parks'
empty street planting spaces (NYC Open Data 82zj-84is, fetched into work/planting_land/parks/).

This script says where a tree could stand and what kind of ground that is. It does not say how
far apart trees go or which spots get one: that is the placement engine's job
(docs/app/placement-api.md), and the sites file is the only thing the two share. The tree
counts this script prints, at three spacings, are its own quick estimate of what the land
could hold, so the land rules can be judged without running the tool.

Run from the repo root:
    uv run python -I scripts/planting_land.py --fetch   # Parks' planting spaces, once
    uv run python -I scripts/planting_land.py [202 305 404] [--out DIR]
Everything is read from package/, work/tnc_practical_canopy_2026/ (TNC's release, Zenodo
22117856) and work/planting_land/parks/; outputs go to work/planting_land/out/ unless --out
names another folder. Nothing tracked by git is written.

Outputs, per district:
    <cd>_tree_sites.gpkg            the planting sites file the tool ingests (format 1:
                                    canopy_pipeline.sites, docs/app/planting-sites-contract.md).
                                    Parks' empty street spaces, and every other spot a tree
                                    could stand (layer sites_all: one every 4 ft, none closer
                                    to a building than SITE_SETBACK_FT). No spacing is applied.
    <cd>_lots.csv                   one row per tax lot: land class, tier, areas and site counts
    <cd>_tnc_practical_canopy.gpkg  TNC's polygons clipped to the district line
and summary.json, the figures behind the README's planting sites section. Check a sites file
with scripts/check_planting_sites.py.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import pyogrio
import rasterio
import shapely
from canopy_pipeline import sites as sites_format
from canopy_pipeline.landclass import lot_classes
from rasterio import features
from rasterio.enums import Resampling
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package"
TNC_DIR = ROOT / "work" / "tnc_practical_canopy_2026"
TNC = TNC_DIR / "datalayer" / "nyc_practicalcanopy_datalayer_2026release.gpkg"
TNC_CD = TNC_DIR / "nyc_practicalcanopy_2026rel_communitydist.csv"
WORK = ROOT / "work" / "planting_land"
OUT = WORK / "out"

DISTRICTS = {"202": "Bronx CD2", "305": "Brooklyn CD5", "404": "Queens CD4"}
SQFT_ACRE = 43560.0
DECIMATE = 4  # land cover is 0.5 ft; work on a 2 ft grid
TNC_CROWN_RADIUS_FT = 13.5  # TNC grows canopy 13.5 ft out from plantable ground
# The scenarios are this script's estimate only; the sites file is not spaced.
# Every scenario draws a 27 ft crown (TNC's figure, the average of existing NYC trees of all ages).
# What changes is how far apart new trees stand and how far they keep from buildings, in feet.
#   A: crowns just touch, no setback: the closest a tree layout comes to TNC's own assumption.
#   B: published guidance for medium trees: 30 ft in parks and yards, 35 ft on lots and in parking
#      (Arbor Day Foundation 30-40 ft; NYC Parks street trees 20-30 ft; ZR 37-922 25 ft minimum),
#      10 ft from buildings (Northeast Community Tree Guide).
#   C: the wide end of the same guidance: 40 and 45 ft, 15 ft from buildings.
SCENARIOS = [
    {"label": "A", "name": "crowns touch", "spacing": {"public": 27, "yards": 27, "other": 27, "depave": 27}, "setback": 0},
    {"label": "B", "name": "guidance", "spacing": {"public": 30, "yards": 30, "other": 35, "depave": 35}, "setback": 10},
    {"label": "C", "name": "wide", "spacing": {"public": 40, "yards": 40, "other": 45, "depave": 45}, "setback": 15},
]
CROWN_RADIUS_FT = 13.5
ALL_LAYOUT = "all"  # the sites file's layer of every spot: sites_all
SITE_SETBACK_FT = 10  # no spot closer to a building than this (Northeast Community Tree Guide)
MIN_PATCH_SQFT = 25.0  # smallest plantable patch that takes a tree: a 5 x 5 ft bed
PAVED_MIN_WIDTH_CELLS = 7  # depaving counts paved ground at least 14 ft wide (drops driveways, walks, slivers)
PARKS = WORK / "parks"
PARKS_API = "https://data.cityofnewyork.us/resource/82zj-84is.json"

# "row" (right of way: anything outside a tax lot and outside a park) is written to the sites
# file as land class "street", the id config landClasses uses.
LAND_CLASSES = [
    "row", "park", "public_housing", "public_school", "other_public", "state_federal",
    "home", "apartment", "institution", "commercial", "industrial_other",
]
TIERS = {
    "Streets and rights of way": ["row"],
    "Public land": ["park", "public_housing", "public_school", "other_public", "state_federal"],
    "Residential yards": ["home", "apartment"],
    "Other private land": ["institution", "commercial", "industrial_other"],
}
TIER_OF = {c: t for t, cs in TIERS.items() for c in cs}
LC = {1: "canopy", 2: "grass_shrub", 3: "bare_soil", 4: "water", 5: "building", 6: "road",
      7: "other_paved", 8: "railroad"}
TNC_TYPES = {"plantable": 1, "buffer": 2, "street tree": 3}


def log(cd: str, msg: str) -> None:
    print(f"[{cd}] {msg}", flush=True)


def greedy_sites(xy: np.ndarray, spacing: np.ndarray) -> np.ndarray:
    """Indices of points kept, taken in the order given. A point is kept when no point already
    kept lies within its own spacing. Buckets are (smallest spacing) / sqrt(2) wide, so each
    holds at most one kept point."""
    if not len(xy):
        return np.zeros(0, np.int64)
    b = float(spacing.min()) / math.sqrt(2.0)
    reach = math.ceil(float(spacing.max()) / b)
    x0, y0 = xy[:, 0].min(), xy[:, 1].min()
    bx = ((xy[:, 0] - x0) / b).astype(np.int64) + reach
    by = ((xy[:, 1] - y0) / b).astype(np.int64) + reach
    gx = np.full((int(bx.max()) + reach + 2, int(by.max()) + reach + 2), np.nan)
    gy = np.full(gx.shape, np.nan)
    keep: list[int] = []
    xs, ys, bxs, bys, s2 = xy[:, 0].tolist(), xy[:, 1].tolist(), bx.tolist(), by.tolist(), (spacing**2).tolist()
    for i in range(len(xs)):
        cx, cy = bxs[i], bys[i]
        d2 = (gx[cx - reach:cx + reach + 1, cy - reach:cy + reach + 1] - xs[i]) ** 2 \
            + (gy[cx - reach:cx + reach + 1, cy - reach:cy + reach + 1] - ys[i]) ** 2
        if np.nanmin(d2, initial=np.inf) < s2[i]:
            continue
        gx[cx, cy], gy[cx, cy] = xs[i], ys[i]
        keep.append(i)
    return np.array(keep, dtype=np.int64)


def boxsum(a: np.ndarray, k: int) -> np.ndarray:
    """Sum of a over the k x k window centred on each cell (k odd)."""
    r = k // 2
    ii = np.pad(np.pad(a.astype(np.int32), r), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    return ii[k:, k:] - ii[:-k, k:] - ii[k:, :-k] + ii[:-k, :-k]


def opened(mask: np.ndarray, k: int) -> np.ndarray:
    """The parts of mask that a k x k square fits inside."""
    return boxsum(boxsum(mask, k) == k * k, k) > 0


def parks_street_spaces(cd: str, cdb) -> dict:
    """NYC Parks Forestry Planting Spaces tagged to the community board (NYC Open Data 82zj-84is):
    street spaces that are empty. The geometry column carries one placeholder point far to the
    west for about a third of the rows; the latitude and longitude columns fill those."""
    df = pd.DataFrame(json.loads((PARKS / f"forestry_planting_spaces_{cd}.json").read_text()))
    xy = shapely.get_coordinates(shapely.from_wkt(df["geometry"].values))
    bad = xy[:, 0] < -75
    for k, col in enumerate(("longitude", "latitude")):
        if col in df:
            v = pd.to_numeric(df[col], errors="coerce").values
            xy[:, k] = np.where(bad & np.isfinite(v), v, xy[:, k])
    located = xy[:, 0] > -75
    street = (df["pssite"] == "Street").values
    status = df["psstatus"].values
    empty = street & (status == "Empty")
    pts = gpd.GeoSeries(gpd.points_from_xy(xy[empty & located, 0], xy[empty & located, 1]), crs=4326).to_crs(2263)
    pts = pts[shapely.distance(pts.values, cdb) <= 50]
    return {"empty": int(empty.sum()), "empty_exact": len(pts),
            "populated": int((street & (status == "Populated")).sum()),
            "do_not_plant": int((street & np.isin(status, ["Empty - DNP", "Retired - DNP"])).sum()),
            "points": shapely.get_coordinates(pts.values)}


def district(cd: str, tnc_summary: dict) -> dict:
    t0 = time.time()
    name = DISTRICTS[cd]
    vec = PACKAGE / cd / f"vectors_{cd}.gpkg"

    def layer(n: str) -> gpd.GeoDataFrame:
        g = gpd.read_file(vec, layer=n)
        return g[g.geometry.notna()]

    cdb = shapely.union_all(layer("cd_boundary").geometry.values)
    land_sqft = cdb.area
    lots = layer("mappluto").reset_index(drop=True)
    lots = lots[lots.intersects(cdb)].reset_index(drop=True)
    lots["cls"] = lot_classes(lots)
    parks = layer("parks_properties")
    log(cd, f"{name}: land {land_sqft / SQFT_ACRE:,.0f} ac, {len(lots):,} lots")

    # --- TNC polygons, clipped to the district line ---------------------------------------------
    tnc = pyogrio.read_dataframe(TNC, bbox=cdb.bounds)
    tnc = tnc[tnc.intersects(cdb)].copy()
    tnc["geometry"] = shapely.intersection(tnc.geometry.values, cdb)
    tnc = tnc[~tnc.geometry.is_empty]
    tnc["sqft"] = tnc.geometry.area
    by_type = (tnc.groupby("canopy_type")["sqft"].sum() / SQFT_ACRE).to_dict()
    OUT.mkdir(parents=True, exist_ok=True)
    tnc[["canopy_type", "sqft", "geometry"]].to_file(
        OUT / f"{cd}_tnc_practical_canopy.gpkg", layer="practical_canopy", driver="GPKG")

    # --- 2 ft grid, aligned to the land cover raster -----------------------------------------------
    with rasterio.open(PACKAGE / cd / f"landcover_2021_6in_{cd}.tif") as src:
        h, w = src.height // DECIMATE, src.width // DECIMATE
        win = Window(0, 0, w * DECIMATE, h * DECIMATE)
        lc = src.read(1, window=win, out_shape=(h, w), resampling=Resampling.nearest)
        tf = src.window_transform(win) * rasterio.Affine.scale(DECIMATE)
    cell = abs(tf.a)
    cell_sqft = cell * cell
    shape = (h, w)

    def burn(shapes, fill=0, dtype="uint8"):
        shapes = list(shapes)
        if not shapes:
            return np.full(shape, fill, dtype)
        return features.rasterize(shapes, out_shape=shape, transform=tf, fill=fill, dtype=dtype)

    def acres(mask) -> float:
        return float(mask.sum()) * cell_sqft / SQFT_ACRE

    def cells_of(xy):
        col = np.clip(((xy[:, 0] - tf.c) / tf.a).astype(np.int64), 0, w - 1)
        row = np.clip(((xy[:, 1] - tf.f) / tf.e).astype(np.int64), 0, h - 1)
        return row, col

    def grid_points(mask, step=2):  # one candidate every 4 ft
        rr, cc = np.nonzero(mask[::step, ::step])
        return np.stack([tf.c + (cc * step + 0.5) * tf.a, tf.f + (rr * step + 0.5) * tf.e], 1)

    in_cd = burn([(cdb, 1)]).astype(bool)
    lot_r = burn(((g, i + 1) for i, g in enumerate(lots.geometry.values)), dtype="int32")
    park_r = burn((g, 1) for g in parks.geometry.values).astype(bool)
    cls_id = np.array([0] + [LAND_CLASSES.index(c) for c in lots["cls"]], np.uint8)
    land = cls_id[lot_r]  # 0 = row (anything outside a tax lot)
    land[(lot_r == 0) & park_r] = LAND_CLASSES.index("park")
    # buffer first, then plantable, then street trees, so the smaller types win where they touch
    tnc_r = burn(
        (g, TNC_TYPES[t])
        for t in ("buffer", "plantable", "street tree")
        for g in tnc.geometry.values[(tnc["canopy_type"] == t).values]
    )
    # where a new crown counts as new canopy: not over today's canopy, water, buildings or rail
    allowed = in_cd & ~np.isin(lc, (1, 4, 5, 8))
    # paved ground on tax lots that TNC puts no canopy over, and the part of it wide enough to use
    paved = in_cd & (lot_r > 0) & (lc == 7) & (tnc_r == 0)
    paved_wide = opened(paved, PAVED_MIN_WIDTH_CELLS) & paved
    log(cd, f"grid {w}x{h} at {cell:g} ft; paved on lots outside TNC canopy {acres(paved):,.0f} ac, "
            f"{acres(paved_wide):,.0f} ac of it at least {PAVED_MIN_WIDTH_CELLS * cell:g} ft wide")

    # --- TNC's area by land class ----------------------------------------------------------------
    rows = {}
    for k, c in enumerate(LAND_CLASSES):
        m = in_cd & (land == k)
        rows[c] = {
            "land_ac": acres(m),
            "canopy_2021_ac": acres(m & (lc == 1)),
            "tnc_plantable_ac": acres(m & (tnc_r == 1)),
            "tnc_street_tree_ac": acres(m & (tnc_r == 3)),
            "practical_ac": acres(m & (tnc_r > 0)),
            "other_paved_ac": acres(m & (lc == 7)),
            "paved_not_in_tnc_ac": acres(m & paved),
            "paved_wide_ac": acres(m & paved_wide),
        }

    # --- candidate points: TNC's plantable ground, then wide paved ground --------------------------
    plant = shapely.union_all(tnc.geometry.values[(tnc["canopy_type"] == "plantable").values])
    parts = shapely.get_parts(plant)
    parts = parts[shapely.get_type_id(parts) == 3]
    big = parts[shapely.area(parts) >= MIN_PATCH_SQFT]
    cand = grid_points(burn((g, 1) for g in big).astype(bool) & in_cd)
    # a patch too small to catch a grid candidate still gets one, at a point inside it
    reps = shapely.get_coordinates(shapely.point_on_surface(big))
    cand = np.concatenate([cand, reps[shapely.contains_xy(cdb, reps[:, 0], reps[:, 1])]])
    pcand = grid_points(paved_wide)
    allc = np.concatenate([cand, pcand])
    r_, c_ = cells_of(allc)
    c_land, c_lot = land[r_, c_], lot_r[r_, c_] - 1
    is_paved = np.arange(len(allc)) >= len(cand)
    log(cd, f"candidates: {len(cand):,} on plantable ground, {len(pcand):,} on paved ground")

    sp = parks_street_spaces(cd, cdb)
    sites_path = OUT / sites_format.file_name(cd)
    sites_path.unlink(missing_ok=True)  # so no layer of an earlier run is left in the file
    gpd.GeoDataFrame(geometry=shapely.points(sp["points"]), crs=tnc.crs).to_file(
        sites_path, layer=sites_format.STREET_SPACES_LAYER, driver="GPKG")
    # every spot a tree could stand, for the placement engine to space and choose from
    building = lc == 5
    k = 2 * round(SITE_SETBACK_FT / cell) + 1
    spot = np.flatnonzero(~(boxsum(building, k) > 0)[r_, c_])
    spot = spot[np.unique(np.round(allc[spot], 2), axis=0, return_index=True)[1]]  # no two on one point
    spot.sort()
    bbl_of = np.append(lots["BBL"].astype(str).values.astype(object), "")  # -1 (off every lot) reads ""
    gpd.GeoDataFrame(
        {"land_class": np.array([sites_format.STREET] + LAND_CLASSES[1:], dtype=object)[c_land[spot]],
         "ground": np.where(is_paved[spot], "paved", "open"),
         "bbl": bbl_of[c_lot[spot]]},
        geometry=shapely.points(allc[spot]), crs=tnc.crs,
    ).to_file(sites_path, layer=sites_format.layout_layer(ALL_LAYOUT), driver="GPKG")
    log(cd, f"sites file: {sp['empty_exact']:,} street spaces, {len(spot):,} other spots "
            f"({int(is_paved[spot].sum()):,} on paved ground)")
    ids = {t: [LAND_CLASSES.index(c) for c in cs] for t, cs in TIERS.items()}
    public_ids = ids["Public land"]
    private_ids = ids["Residential yards"] + ids["Other private land"]
    groups = [  # (step, class ids, on paved ground)
        ("Medians and other rights of way", ids["Streets and rights of way"], False),
        ("Public land", public_ids, False),
        ("Residential yards", ids["Residential yards"], False),
        ("Other private land", ids["Other private land"], False),
        ("Depave: public land", public_ids, True),
        ("Depave: private land", private_ids, True),
    ]
    n_lots = len(lots)
    per_lot = {
        "land_sqft": np.bincount(lot_r[in_cd], minlength=n_lots + 1)[1:] * cell_sqft,
        "canopy_2021_sqft": np.bincount(lot_r[in_cd & (lc == 1)], minlength=n_lots + 1)[1:] * cell_sqft,
        "tnc_plantable_sqft": np.bincount(lot_r[in_cd & (tnc_r == 1)], minlength=n_lots + 1)[1:] * cell_sqft,
        "tnc_practical_sqft": np.bincount(lot_r[in_cd & (tnc_r > 0)], minlength=n_lots + 1)[1:] * cell_sqft,
        "paved_sqft": np.bincount(lot_r[paved], minlength=n_lots + 1)[1:] * cell_sqft,
        "paved_wide_sqft": np.bincount(lot_r[paved_wide], minlength=n_lots + 1)[1:] * cell_sqft,
    }
    # which spacing a candidate uses
    key_of = np.array(["public"] * len(LAND_CLASSES), dtype=object)
    key_of[ids["Residential yards"]] = "yards"
    key_of[ids["Other private land"]] = "other"
    c_key = np.where(is_paved, "depave", key_of[c_land])
    scen_out = {}  # the estimate: trees that fit at each spacing, taken in grid order
    radius = CROWN_RADIUS_FT
    for sc in SCENARIOS:
        label = sc["label"]
        ok = np.ones(len(allc), bool)
        if sc["setback"]:
            k = 2 * round(sc["setback"] / cell) + 1
            ok = ~(boxsum(building, k) > 0)[r_, c_]
        use = np.flatnonzero(ok)
        spacing = np.array([sc["spacing"][x] for x in c_key[use]], float)
        keep = use[greedy_sites(allc[use], spacing)]
        k_land, k_lot, k_paved = c_land[keep], c_lot[keep], is_paved[keep]
        made = np.zeros(shape, bool)

        def add(points, made=made):  # this scenario's canopy so far
            if not len(points):
                return 0.0
            crowns = burn((g, 1) for g in shapely.buffer(shapely.points(points), radius, quad_segs=6)).astype(bool)
            new = crowns & allowed & ~made
            made[new] = True
            return acres(new)

        # street trees: crowns drawn at the spaces with an exact location, scaled to all empty spaces
        a = add(sp["points"]) * (sp["empty"] / max(sp["empty_exact"], 1))
        steps = [{"step": "Street trees (Parks' empty spaces)", "trees": sp["empty"], "canopy_ac": a}]
        for step, cls, on_paved in groups:
            sel = np.isin(k_land, cls) & (k_paved == on_paved)
            steps.append({"step": step, "trees": int(sel.sum()), "canopy_ac": add(allc[keep][sel])})
        tag = label
        for key, sel in (("sites_", ~k_paved), ("depave_sites_", k_paved)):
            lot = k_lot[sel & (k_lot >= 0)]
            per_lot[key + tag] = np.bincount(lot, minlength=n_lots)[:n_lots]
        scen_out[label] = {"name": sc["name"], "spacing_ft": sc["spacing"], "setback_ft": sc["setback"],
                           "crown_radius_ft": radius, "steps": steps}
        log(cd, f"{label}: {sum(x['trees'] for x in steps):,} trees, canopy {sum(x['canopy_ac'] for x in steps):,.0f} ac")

    # one row per tax lot: no owner names, so private owners are never recorded
    pd.DataFrame({"bbl": lots["BBL"].astype(str), "land_class": lots["cls"],
                  "tier": [TIER_OF[c] for c in lots["cls"]], "owner_type": lots["OwnerType"].fillna(""),
                  "land_use": lots["LandUse"].fillna(""), **per_lot}).round(1).to_csv(OUT / f"{cd}_lots.csv", index=False)

    st = tnc[tnc["canopy_type"] == "street tree"]
    s = tnc_summary[cd]
    return {
        "cd": cd, "name": name,
        "land_ac": land_sqft / SQFT_ACRE,
        "tnc_table_land_ac": s["land_area_acres"],
        "canopy_2021_ac": acres(in_cd & (lc == 1)),
        "practical_ac_by_type": by_type,
        "practical_ac_tnc_table": {"plantable": s["practcanopy_source_plantable_acres"],
                                   "buffer": s["practcanopy_source_grown_acres"],
                                   "street tree": s["practcanopy_source_streettree_acres"]},
        "tnc_table_owner_ac": {
            "rights_of_way": s["practcanopy_city_rightsofway_total_acres"],
            "nyc_parks": s["practcanopy_nycparks_total_acres"],
            "other_city": s["practcanopy_city_other_total_acres"],
            "state": s["practcanopy_state_total_acres"],
            "federal": s["practcanopy_fed_total_acres"],
            "private": s["practcanopy_private_total_acres"],
        },
        "by_class": rows,
        "parks_street_spaces": {k: v for k, v in sp.items() if k != "points"},
        "tnc_street_trees": {"polygons": len(st), "acres": float(st["sqft"].sum() / SQFT_ACRE)},
        "paved_not_in_tnc_ac": acres(paved), "paved_wide_ac": acres(paved_wide),
        "scenarios": scen_out,
        "seconds": round(time.time() - t0, 1),
    }


def report(r: dict) -> None:
    land = r["land_ac"]
    pct = lambda a: 100.0 * a / land
    today = pct(r["canopy_2021_ac"])
    print(f"\n=== {r['name']} ({r['cd']}): land {land:,.0f} ac; canopy 2021 {r['canopy_2021_ac']:,.0f} ac = {today:.1f}%")
    a, b = r["practical_ac_by_type"], r["practical_ac_tnc_table"]
    print("check against TNC's table, acres:  " + "   ".join(
        f"{k}: ours {a.get(k, 0):.1f} / TNC {b[k]:.1f}" for k in ("plantable", "buffer", "street tree")))
    print("TNC's area by tier (ours) | TNC table by owner: "
          + ", ".join(f"{t} {sum(r['by_class'][c]['practical_ac'] for c in cs):.1f}" for t, cs in TIERS.items())
          + " | " + ", ".join(f"{k} {v:.1f}" for k, v in r["tnc_table_owner_ac"].items()))
    ceiling = today + pct(sum(x["practical_ac"] for x in r["by_class"].values()))
    ps, ts = r["parks_street_spaces"], r["tnc_street_trees"]
    print(f"TNC ceiling {ceiling:.1f}%. Parks street spaces: {ps['empty']:,} empty ({ps['empty_exact']:,} located in the district), "
          f"{ps['populated']:,} populated, {ps['do_not_plant']:,} do-not-plant. TNC simulated street trees: {ts['polygons']:,}.")
    print(f"paved ground on lots outside TNC's canopy: {r['paved_not_in_tnc_ac']:,.0f} ac; at least 14 ft wide: {r['paved_wide_ac']:,.0f} ac")
    labels = list(r["scenarios"])
    print(f"{'step':<36}" + "".join(f"{'trees ' + lb:>13}{'pts':>6}{'cum%':>7}" for lb in labels))
    cum = {lb: today for lb in labels}
    for i in range(len(r["scenarios"][labels[0]]["steps"])):
        line = f"{r['scenarios'][labels[0]]['steps'][i]['step']:<36}"
        for lb in labels:
            x = r["scenarios"][lb]["steps"][i]
            cum[lb] += pct(x["canopy_ac"])
            line += f"{x['trees']:>13,}{pct(x['canopy_ac']):>6.1f}{cum[lb]:>7.1f}"
        print(line)


def fetch_parks() -> None:
    """NYC Parks Forestry Planting Spaces for each district's community board, every status."""
    import urllib.parse
    import urllib.request

    PARKS.mkdir(parents=True, exist_ok=True)
    for cd in DISTRICTS:
        rows: list = []
        while True:
            q = urllib.parse.urlencode({"$where": f"communityboard in ('{cd}', '{cd}.0')", "$order": "objectid",
                                        "$limit": 50000, "$offset": len(rows)})
            with urllib.request.urlopen(f"{PARKS_API}?{q}", timeout=120) as r:
                page = json.loads(r.read())
            rows += page
            if len(page) < 50000:
                break
        (PARKS / f"forestry_planting_spaces_{cd}.json").write_text(json.dumps(rows))
        print(f"[{cd}] {len(rows):,} planting spaces")


def main() -> None:
    global OUT
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("districts", nargs="*", metavar="CD", help=f"community districts (default: {' '.join(DISTRICTS)})")
    ap.add_argument("--fetch", action="store_true", help="fetch NYC Parks' planting spaces and stop")
    ap.add_argument("--out", default=None, metavar="DIR", help="write outputs here instead of work/planting_land/out")
    a = ap.parse_args()
    if a.fetch:
        fetch_parks()
        return
    if a.out:
        OUT = Path(a.out).resolve()
    only = a.districts or list(DISTRICTS)
    f = lambda v: float(v) if v not in ("", None) else 0.0
    with TNC_CD.open(newline="") as fh:
        tnc_summary = {r["borocd"]: {k: (f(v) if k.endswith(("acres", "percent")) else v) for k, v in r.items()}
                       for r in csv.DictReader(fh)}
    results = []
    for cd in only:
        r = district(cd, tnc_summary)
        results.append(r)
        report(r)
    OUT.mkdir(parents=True, exist_ok=True)
    name = "summary.json" if len(only) == len(DISTRICTS) else f"summary_{'_'.join(only)}.json"
    (OUT / name).write_text(json.dumps(results, indent=1))
    print(f"\nwrote {OUT / name}")


if __name__ == "__main__":
    main()
