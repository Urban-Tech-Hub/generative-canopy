"""Check a planting sites file before the tool ingests it.

    uv run python -I scripts/check_planting_sites.py [202 305 404] [--dir DIR] [--layout all]

Reads <dir>/<cd>_tree_sites.gpkg (default: the folder and layout config siting.sites names) and
the district's packaged vectors (package/<cd>/vectors_<cd>.gpkg). It tests the rules of
planting sites format 1 (canopy_pipeline.sites, docs/app/planting-sites-contract.md), then the
ones that need the map: the CRS, that every tax lot named exists, and where sites stand.
Problems fail the check (exit 1); notes do not. scripts/build_app_data.py applies the format
rules again when it reads the file.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyogrio
import shapely
from canopy_pipeline import sites as sites_format
from canopy_pipeline.config import class_tiers, load_config, tier_ids
from canopy_pipeline.landclass import lot_classes

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package"


def read_points(path: Path, layer: str) -> tuple[gpd.GeoDataFrame, list[str]]:
    g = gpd.read_file(path, layer=layer)
    bad = []
    if g.crs is None or g.crs.to_string() != sites_format.CRS:
        bad.append(f"layer {layer}: CRS is {g.crs.to_string() if g.crs else 'missing'}, not {sites_format.CRS}")
    odd = g.geometry.isna() | (g.geometry.geom_type != "Point")
    if odd.any():
        bad.append(f"layer {layer}: {int(odd.sum()):,} features are not points")
    return g[~odd], bad


def check(cfg: dict, cd: str, folder: Path, layout: str) -> tuple[list[str], list[str]]:
    """(problems, notes) for one district, after printing its table."""
    path = folder / sites_format.file_name(cd)
    if not path.exists():
        return [f"{path} does not exist"], []
    layers = {name for name, _ in pyogrio.list_layers(path)}
    wanted = [sites_format.STREET_SPACES_LAYER, sites_format.layout_layer(layout)]
    missing = [name for name in wanted if name not in layers]
    if missing:
        return [f"{path.name} has no layer {', '.join(missing)} (it has: {', '.join(sorted(layers))})"], []

    class_ids = [c["id"] for c in cfg["landClasses"]]
    size_ids = [s["id"] for s in cfg["treeSizes"]]
    spaces, bad = read_points(path, wanted[0])
    lay, more = read_points(path, wanted[1])
    bad += more
    if bad:
        return bad, []
    notes = []
    xy = shapely.get_coordinates(lay.geometry.values)
    cols = {c: lay[c].fillna("").astype(str).values for c in lay.columns if c != "geometry"}
    bad += [f"layer {wanted[1]}: {p}" for p in sites_format.problems(cols, xy[:, 0], xy[:, 1], class_ids, size_ids)]
    if "size" in spaces.columns:
        odd = ~np.isin(spaces["size"].fillna("").astype(str).values, ["", *size_ids])
        if odd.any():
            bad.append(f"layer {wanted[0]}: {int(odd.sum()):,} sites have a size that is not in config treeSizes")
    if bad:
        return bad, notes

    # --- against the map -----------------------------------------------------------------------
    vec = PACKAGE / cd / f"vectors_{cd}.gpkg"
    if not vec.exists():
        return bad, [f"{vec} is missing, so the checks against the map were skipped (scripts/deploy_app.sh inputs)"]
    line = shapely.union_all(gpd.read_file(vec, layer="cd_boundary").to_crs(sites_format.CRS).geometry.values)
    lots = gpd.read_file(vec, layer="mappluto", columns=["BBL", "OwnerName", "OwnerType", "LandUse", "BldgClass"],
                         ignore_geometry=True)
    lot_class = dict(zip(lots["BBL"].astype(str), lot_classes(lots), strict=True))
    land, ground, bbl = cols["land_class"], cols["ground"], cols["bbl"]
    on_lot = bbl != ""
    unknown = on_lot & ~np.isin(bbl, list(lot_class))
    if unknown.any():
        bad.append(f"layer {wanted[1]}: {int(unknown.sum()):,} sites name a tax lot that is not in "
                   f"{vec.name} (for example {bbl[unknown][0]}); the tool would drop them")
    known = on_lot & ~unknown
    differs = np.zeros(len(land), bool)
    differs[known] = land[known] != np.array([lot_class[b] for b in bbl[known]], dtype=object)
    if differs.any():
        notes.append(f"{int(differs.sum()):,} sites give a land_class other than their tax lot's "
                     f"(for example {bbl[differs][0]}: {land[differs][0]}); the tool uses the lot's")
    for name, pts in ((wanted[1], xy), (wanted[0], shapely.get_coordinates(spaces.geometry.values))):
        outside = ~shapely.contains_xy(line, pts[:, 0], pts[:, 1])
        if outside.any():
            notes.append(f"layer {name}: {int(outside.sum()):,} of {len(pts):,} sites are outside the district "
                         "line; the tool plants none of them")
    bld = gpd.read_file(vec, layer="building_footprints").to_crs(sites_format.CRS).geometry.values
    inside = shapely.STRtree(bld).query(shapely.points(xy), predicate="within")[0]
    if len(inside):
        notes.append(f"{len(np.unique(inside)):,} sites stand inside a building footprint")
    _, dist = shapely.STRtree(shapely.points(xy)).query_nearest(shapely.points(xy), exclusive=True, return_distance=True)

    # --- the table ---------------------------------------------------------------------------------
    tiers = tier_ids(cfg)
    tier_of = dict(zip(class_ids, class_tiers(cfg), strict=True))
    print(f"\n{cd}: {path}")
    print(f"  {wanted[0]}: {len(spaces):,} street spaces")
    print(f"  {wanted[1]}: {len(xy):,} sites; closest two {dist.min():.1f} ft apart, median nearest neighbor "
          f"{np.median(dist):.1f} ft")
    print(f"  {'land class':<20}{'land tier':<12}{'open':>9}{'paved':>9}")
    for c in class_ids:
        m = land == c
        if m.any():
            print(f"  {c:<20}{tiers[tier_of[c]]:<12}{int((m & (ground == 'open')).sum()):>9,}"
                  f"{int((m & (ground == 'paved')).sum()):>9,}")
    return bad, notes


def main() -> None:
    cfg = load_config()
    planned = cfg["siting"]["sites"]
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("districts", nargs="*", metavar="CD", default=[d["id"] for d in cfg["districts"]])
    ap.add_argument("--dir", default=planned["dir"], help="folder holding the files (default: config siting.sites.dir)")
    ap.add_argument("--layout", default=planned["layout"], help="layout to check (default: config siting.sites.layout)")
    a = ap.parse_args()
    folder = (ROOT / a.dir).resolve()
    failed = 0
    for cd in a.districts:
        bad, notes = check(cfg, cd, folder, a.layout)
        for n in notes:
            print(f"  note: {n}")
        for b in bad:
            print(f"  PROBLEM: {b}")
        failed += bool(bad)
        if not bad:
            print(f"  {cd} layout {a.layout}: valid planting sites format {sites_format.FORMAT}")
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
