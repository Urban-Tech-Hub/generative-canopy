"""Build the light-gray surrounding city the tool draws around each district.

Without it a district floats in empty space. This adds, per district, the city's land, the
streets and the parks around the district, as flat context with no data behind it, and the
subway lines, for the district maps and the opening citywide map:

    data/v1/<cd>/context.json   land, focus (the district and its 300 m buffer), buffer (the
                                buffer alone, drawn pale), parks, streets, subway
    data/v1/subway.json         the subway lines citywide, lon/lat, for the opening map

Sources, NYC Open Data and data.ny.gov (MTA), fetched once and kept under package/context/ (gitignored):

    Borough Boundaries (gthc-hcne)   land, water areas excluded
    Centerline (inkn-q76z)           street centerlines
    Parks Properties (enfh-gkve)     parks
    MTA Subway Service Lines (data.ny.gov s692-irgq)   subway lines

Run it after scripts/build_app_data.py, which writes the frame each district is drawn in
(scripts/deploy_app.sh build-data does both):

    uv run python scripts/build_context.py [--cd 202 305 404] [--out build/app-data] [--refresh]
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import geopandas as gpd
import numpy as np
import requests
import shapely
from canopy_pipeline.config import load_config
from canopy_pipeline.store import LocalStore, write_json

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "package"
CACHE = PACKAGE / "context"
HOST = "data.cityofnewyork.us"
NY_HOST = "data.ny.gov"

# Every source used here must be in config/datasets.json.
USES = ["borough-boundaries", "street-centerline", "parks-properties", "subway-lines"]

LAND_MARGIN_M = (
    12000  # land reaches far enough that its edge is past the horizon in most views
)
STREET_MARGIN_M = 3500  # streets and parks are drawn this far out, fading with distance
FADE_FROM_M = 600  # full strength up to here
# Centerline rw_type: 1 street, 2 highway, 3 bridge, 9 ramp. Paths, alleys, driveways and ferry
# routes are left out.
ROADWAY_TYPES = (1, 2, 3, 9)
MAJOR_TYPES = (2, 3)
PAGE = 20000


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def session() -> requests.Session:
    s = requests.Session()
    s.headers["User-Agent"] = "generative-canopy-data-fetch"
    if tok := os.environ.get("SOCRATA_APP_TOKEN"):
        s.headers["X-App-Token"] = tok
    return s


def fetch(
    s: requests.Session,
    dataset: str,
    name: str,
    params: dict,
    refresh: bool,
    host: str = HOST,
) -> gpd.GeoDataFrame:
    """One GeoJSON query, paged, cached as package/context/<name>.geojson."""
    path = CACHE / f"{name}.geojson"
    if path.exists() and not refresh:
        return gpd.read_file(path)
    feats: list[dict] = []
    offset = 0
    while True:
        q = {**params, "$limit": PAGE, "$offset": offset, "$order": ":id"}
        for attempt in range(4):
            r = s.get(
                f"https://{host}/resource/{dataset}.geojson", params=q, timeout=180
            )
            if r.status_code < 500:
                break
            time.sleep(5 * (attempt + 1))  # the portal answers 503 when busy
        r.raise_for_status()
        page = r.json().get("features", [])
        feats += [f for f in page if f.get("geometry")]
        log(f"  {name}: {len(feats)} features")
        if len(page) < PAGE:
            break
        offset += PAGE
    CACHE.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    return gpd.read_file(path)


def box_where(column: str, bounds) -> str:
    w, s, e, n = bounds  # lon/lat
    return f"within_box({column}, {n:.5f}, {w:.5f}, {s:.5f}, {e:.5f})"


def ring_dm(coords) -> list[int]:
    return (
        np.round(np.asarray(coords)[:, :2] * 10).astype(np.int64).reshape(-1).tolist()
    )


def polys_dm(geom, tol: float, min_area: float = 0.0) -> list[list[list[int]]]:
    """Polygon or MultiPolygon -> [[outer, hole, ...], ...] in decimeters."""
    if geom is None or geom.is_empty:
        return []
    g = geom.simplify(tol, preserve_topology=True) if tol else geom
    out = []
    for p in shapely.get_parts(g):
        if p.geom_type != "Polygon" or p.is_empty or p.area <= min_area:
            continue
        holes = [
            ring_dm(r.coords) for r in p.interiors if shapely.Polygon(r).area > min_area
        ]
        out.append([ring_dm(p.exterior.coords), *holes])
    return out


SAME_TRACK_M = 35  # subway lines closer than this are drawn as one


def fetch_subway(s: requests.Session, refresh: bool) -> gpd.GeoDataFrame:
    """The subway network as single lines, in UTM meters.

    The source has one multi-line per service, and services on the same route run side by side a
    few meters apart. Longest first, each adds only what is not already drawn; its loose ends
    are joined to the line they left, so branches still meet.
    """
    params = {"$select": "geometry, service"}
    raw = fetch(s, "s692-irgq", "subway_lines", params, refresh, host=NY_HOST)
    routes = [shapely.line_merge(g) for g in raw.to_crs(32618).geometry.values]
    routes = [p.simplify(2.0) for g in routes for p in shapely.get_parts(g)]
    kept: list[shapely.LineString] = []
    for route in sorted(routes, key=lambda g: -g.length):
        drawn = shapely.MultiLineString(kept)
        new = route.difference(drawn.buffer(SAME_TRACK_M)) if kept else route
        for part in shapely.get_parts(new):
            if part.geom_type != "LineString" or part.length < 3 * SAME_TRACK_M:
                continue
            pts = list(part.coords)
            for i in (0, -1):
                end = shapely.Point(pts[i])
                if kept and end.distance(drawn) < SAME_TRACK_M + 5:
                    joint = shapely.shortest_line(end, drawn).coords[-1]
                    pts.insert(0 if i == 0 else len(pts), joint)
            kept.append(shapely.LineString(pts))
    return gpd.GeoDataFrame(geometry=kept, crs=32618)


def line_parts(geom, tol: float) -> list:
    """The simplified single lines of a geometry, crumbs left out."""
    parts = shapely.get_parts(geom)
    return [
        p.simplify(tol) for p in parts if p.geom_type == "LineString" and p.length >= 20
    ]


def build_subway(store: LocalStore, version: str, subway: gpd.GeoDataFrame) -> None:
    """The opening map's subway lines: citywide, simplified to 15 m."""
    lines = [p for g in subway.geometry.values for p in line_parts(g, 15.0)]
    ll = gpd.GeoSeries(lines, crs=subway.crs).to_crs(4326)
    out = {"l": [np.round(np.asarray(g.coords)[:, :2], 5).tolist() for g in ll]}
    write_json(store, f"data/{version}/subway.json", out)
    size = (Path(store.root) / f"data/{version}/subway.json").stat().st_size
    log(f"subway: {len(lines)} lines, {size / 1e6:.2f} MB")


def build(
    cd: str,
    store: LocalStore,
    version: str,
    s: requests.Session,
    subway: gpd.GeoDataFrame,
    refresh: bool,
) -> None:
    dp = f"data/{version}/{cd}/"
    meta_path = Path(store.root) / dp / "meta.json"
    if not meta_path.exists():
        raise SystemExit(f"missing {meta_path}: run scripts/build_app_data.py first")
    crs = json.loads(meta_path.read_text())["crs"]
    aoi_ll = gpd.read_file(PACKAGE / cd / f"vectors_{cd}.gpkg", layer="aoi_buffer300m")
    aoi = aoi_ll.to_crs(crs).geometry.iloc[0]
    district = (
        gpd.read_file(PACKAGE / cd / f"vectors_{cd}.gpkg", layer="cd_boundary")
        .to_crs(crs)
        .geometry.iloc[0]
    )
    near = aoi.buffer(STREET_MARGIN_M)
    far = shapely.box(*aoi.buffer(LAND_MARGIN_M).bounds)
    near_ll = gpd.GeoSeries([near], crs=crs).to_crs(4326).total_bounds

    boroughs = fetch(
        s, "gthc-hcne", "borough_boundaries", {"$select": "the_geom"}, refresh
    ).to_crs(crs)
    land = shapely.union_all(shapely.make_valid(boroughs.geometry.values)).intersection(
        far
    )

    parks = fetch(
        s,
        "enfh-gkve",
        f"parks_{cd}",
        {"$select": "multipolygon", "$where": box_where("multipolygon", near_ll)},
        refresh,
    ).to_crs(crs)
    park = (
        shapely.union_all(shapely.make_valid(parks.geometry.values))
        .intersection(near)
        .difference(aoi)
    )

    types = ", ".join(str(t) for t in ROADWAY_TYPES)
    streets = fetch(
        s,
        "inkn-q76z",
        f"centerline_{cd}",
        {
            "$select": "the_geom, rw_type",
            "$where": f"{box_where('the_geom', near_ll)} AND rw_type in ({types})",
        },
        refresh,
    ).to_crs(crs)

    lines, strength, major = [], [], []
    rw = streets["rw_type"].astype(float).astype(int).values
    for geom, t in zip(streets.geometry.values, rw, strict=True):
        g = geom.intersection(near).difference(aoi)
        if g.is_empty:
            continue
        for part in shapely.get_parts(g):
            if part.geom_type != "LineString" or part.length < 8:
                continue
            part = part.simplify(2.0)
            d = part.distance(aoi)
            fade = 1.0 - min(
                1.0, max(0.0, (d - FADE_FROM_M) / (STREET_MARGIN_M - FADE_FROM_M))
            )
            lines.append(ring_dm(part.coords))
            strength.append(round(40 + 215 * fade))
            major.append(1 if t in MAJOR_TYPES else 0)

    # Inside the district the lines go under the sidewalks and the heat; outside, over the pale
    # wash on the buffer.
    sub_in, sub_out = [], []
    for geom in subway.to_crs(crs).geometry.values:
        g = geom.intersection(far)
        sub_in += line_parts(g.intersection(district), 2.0)
        sub_out += line_parts(g.difference(district), 4.0)

    out = {
        "land": polys_dm(land, 10.0, min_area=2000),
        "focus": polys_dm(aoi, 2.0),
        "buffer": polys_dm(aoi.difference(district), 1.0, min_area=50),
        "parks": polys_dm(park, 5.0, min_area=400),
        "streets": {"l": lines, "a": strength, "m": major},
        "subway": {
            "in": [ring_dm(p.coords) for p in sub_in],
            "out": [ring_dm(p.coords) for p in sub_out],
        },
    }
    write_json(store, dp + "context.json", out)
    size = (Path(store.root) / dp / "context.json").stat().st_size
    log(
        cd,
        f"context: {len(out['land'])} land parts, {len(out['parks'])} park parts, "
        f"{len(lines)} street lines, {len(sub_in)}+{len(sub_out)} subway lines, {size / 1e6:.1f} MB",
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cd", nargs="*")
    ap.add_argument("--out", default=str(ROOT / "build" / "app-data"))
    ap.add_argument("--refresh", action="store_true", help="fetch again even if cached")
    a = ap.parse_args()
    cfg = load_config()
    reg = json.loads((ROOT / "config" / "datasets.json").read_text())
    known = {d["id"] for d in reg["datasets"]}
    missing = [u for u in USES if u not in known]
    if missing:
        raise SystemExit(
            f"register these datasets in config/datasets.json first: {missing}"
        )
    store = LocalStore(a.out)
    s = session()
    subway = fetch_subway(s, a.refresh)
    build_subway(store, cfg["dataVersion"], subway)
    for d in cfg["districts"]:
        if a.cd and d["id"] not in a.cd:
            continue
        build(d["id"], store, cfg["dataVersion"], s, subway, a.refresh)


if __name__ == "__main__":
    main()
