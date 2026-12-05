"""Fetch real priority places (and Forestry planting spaces) to replace the synthetic ones.

Run from a laptop: NYC Open Data and data.ny.gov are not reachable from the cloud session.

    uv run python scripts/fetch_priority_places.py            # all sources
    uv run python scripts/fetch_priority_places.py bus_stop   # one type
    uv run python scripts/build_app_data.py                   # rebuild with what was fetched
    scripts/deploy_app.sh precompute && scripts/deploy_app.sh data

Writes package/places/<type>.geojson (EPSG:4326, clipped to the three districts' 300 m buffers)
and package/places/_report.json. build_app_data.py uses a fetched file in place of the synthetic
or approximate places of that type, and records the source in each district's meta.json, which
the app shows. Files whose names start with "_" are not priority places (planting spaces).

Dataset IDs come from the data.gov catalog mirrors and have not been opened from here: the
report prints each source's columns and row count so they can be checked. Set SOCRATA_APP_TOKEN
to avoid throttling. Older adult centers need coordinates in the source; if the dataset has only
addresses, the script says so and leaves the synthetic ones in place (geocoding is a next step).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
import shapely

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package"
OUT = PACKAGE / "places"
CDS = ["202", "305", "404"]
PAGE = 50_000


@dataclass
class Source:
    type: str  # priority type id from config/app.json, or "_name" for non-place layers
    host: str
    dataset: str
    name: str
    row_filter: str | None = None  # regex matched against every text column (any match keeps the row)
    dedupe_m: float = 0.0  # merge points closer than this (bus stops repeat per route)
    notes: list[str] = field(default_factory=list)


SOURCES = [
    Source("bus_stop", "data.ny.gov", "2ucp-7wg5", "MTA Bus Stops", dedupe_m=8),
    Source("subway_entrance", "data.ny.gov", "i9wp-a4ja", "MTA Subway Entrances and Exits"),
    Source("school", "data.cityofnewyork.us", "jfju-ynrr", "School Point Locations (DOE)"),
    Source("older_adult_center", "data.cityofnewyork.us", "cqc8-am9x", "NYC Aging contracted providers",
           row_filter=r"older adult center|senior center"),
    Source("public_housing", "data.cityofnewyork.us", "phvi-damg", "NYCHA Public Housing Developments"),
    Source("_planting_spaces", "data.cityofnewyork.us", "82zj-84is", "Forestry Planting Spaces"),
]


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = "generative-canopy-data-fetch"
    if tok := os.environ.get("SOCRATA_APP_TOKEN"):
        s.headers["X-App-Token"] = tok
    return s


def area_of_interest() -> tuple[shapely.Geometry, gpd.GeoSeries]:
    parts = []
    for cd in CDS:
        vec = PACKAGE / cd / f"vectors_{cd}.gpkg"
        if not vec.exists():
            sys.exit(f"missing {vec}: fetch the v1.1 package first")
        parts.append(gpd.read_file(vec, layer="aoi_buffer300m").to_crs(4326).geometry.iloc[0])
    aois = gpd.GeoSeries(parts, crs=4326)
    return shapely.union_all(aois.values), aois


def geometry_column(s: requests.Session, src: Source) -> str | None:
    meta = s.get(f"https://{src.host}/api/views/{src.dataset}.json", timeout=60)
    meta.raise_for_status()
    cols = meta.json().get("columns", [])
    src.notes.append("columns: " + ", ".join(c["fieldName"] for c in cols if not c["fieldName"].startswith(":")))
    for c in cols:
        if c.get("dataTypeName") in ("point", "location", "multipoint", "polygon", "multipolygon", "line", "multiline"):
            return c["fieldName"]
    return None


def fetch(s: requests.Session, src: Source, aoi: shapely.Geometry) -> gpd.GeoDataFrame:
    geom_col = geometry_column(s, src)
    params = {"$limit": PAGE, "$order": ":id"}
    if geom_col:
        # only rows near the three districts: keeps the citywide layers (planting spaces) small
        minx, miny, maxx, maxy = aoi.bounds
        params["$where"] = (
            f"intersects({geom_col}, 'POLYGON(({minx} {miny}, {maxx} {miny}, {maxx} {maxy}, {minx} {maxy}, {minx} {miny}))')"
        )
    frames, offset = [], 0
    while True:
        r = s.get(f"https://{src.host}/resource/{src.dataset}.geojson", params={**params, "$offset": offset}, timeout=300)
        r.raise_for_status()
        feats = r.json().get("features", [])
        if not feats:
            break
        frames.append(gpd.GeoDataFrame.from_features(feats, crs=4326))
        offset += len(feats)
        print(f"  {src.type}: {offset} rows", flush=True)
        if len(feats) < PAGE:
            break
        time.sleep(0.5)
    if not frames:
        return gpd.GeoDataFrame(geometry=[], crs=4326)
    g = pd.concat(frames, ignore_index=True)
    g = g[g.geometry.notna() & ~g.geometry.is_empty]
    if g.empty:
        src.notes.append("no geometry in the GeoJSON rows: the dataset may hold addresses only")
    return gpd.GeoDataFrame(g, crs=4326)


def clean(g: gpd.GeoDataFrame, src: Source, aoi: shapely.Geometry) -> gpd.GeoDataFrame:
    if src.row_filter and len(g):
        rx = re.compile(src.row_filter, re.IGNORECASE)
        text = g.drop(columns="geometry").astype(str)
        g = g[text.apply(lambda row: any(rx.search(v) for v in row.values), axis=1)]
    g = g[g.intersects(aoi)]
    if src.dedupe_m and len(g):
        # drop any point within dedupe_m of an earlier one (bus stops are listed once per route)
        pts = g.to_crs(32618).geometry.values
        i, j = shapely.STRtree(pts).query(pts, predicate="dwithin", distance=src.dedupe_m)
        g = g.iloc[sorted(set(range(len(g))) - set(j[j > i].tolist()))]
    keep = [c for c in g.columns if c != "geometry" and re.search(r"name|id$|type|program|borough", c, re.IGNORECASE)]
    return g[[*keep[:11], "geometry"]]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("types", nargs="*", help="limit to these types (default: all)")
    args = ap.parse_args()
    aoi, aois = area_of_interest()
    OUT.mkdir(parents=True, exist_ok=True)
    s = session()
    report_path = OUT / "_report.json"
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    for src in SOURCES:
        if args.types and src.type not in args.types:
            continue
        print(f"{src.type}: {src.name} ({src.host} {src.dataset})", flush=True)
        try:
            raw = fetch(s, src, aoi)
            g = clean(raw, src, aoi)
        except requests.HTTPError as e:
            src.notes.append(f"HTTP error: {e}")
            g, raw = None, None
        entry = {
            "name": src.name, "source": f"https://{src.host}/d/{src.dataset}",
            "fetched": time.strftime("%Y-%m-%d"), "rowsNearDistricts": None if raw is None else len(raw),
            "kept": None if g is None else len(g), "notes": src.notes,
        }
        if g is not None and len(g):
            per_cd = {cd: int(g.intersects(a).sum()) for cd, a in zip(CDS, aois.values, strict=True)}
            entry["perDistrict"] = per_cd
            g.to_file(OUT / f"{src.type}.geojson", driver="GeoJSON")
            print(f"  kept {len(g)}: {per_cd}")
        else:
            print(f"  nothing kept; synthetic or approximate places stay in use. {'; '.join(src.notes[-1:])}")
        report[src.type] = entry
    report_path.write_text(json.dumps(report, indent=1) + "\n")
    print(f"report: {os.path.relpath(report_path, ROOT)}")


if __name__ == "__main__":
    main()
