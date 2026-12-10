"""The "Jump to" list: about a dozen places per pilot district the map can fly to.

For each district, from public data:
  - neighborhoods (2020 NTAs, residential only, mostly inside the district), with TNC's 2021
    tree cover and the city's Heat Vulnerability Index (1 to 5), carried from ZIP code areas
    (MODZCTA) to each neighborhood by area; lowest tree cover first;
  - subway stations inside the district, the most lines first (station complexes counted once);
  - DOT pedestrian plazas inside the district;
  - to fill the list, the largest parks inside the district.

Writes config/jump_to.json, which scripts/build_app_data.py adds to the browsers' config.json as
`jumpTo`. Inputs go in work/jump_to/ (gitignored); --fetch downloads them:

    uv run python scripts/build_jump_to.py --fetch
"""

from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import geopandas as gpd
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "work" / "jump_to"
OUT = ROOT / "config" / "jump_to.json"
TNC_NTA = (
    ROOT
    / "work"
    / "tnc_practical_canopy_2026"
    / "nyc_practicalcanopy_2026rel_nta2020.csv"
)
DISTRICTS = ["202", "305", "404"]
CRS = 2263  # NY State Plane Long Island, feet

SOURCES = {
    "nta2020.geojson": "https://data.cityofnewyork.us/resource/9nt8-h7nd.geojson?$limit=500",
    "modzcta.geojson": "https://data.cityofnewyork.us/resource/pri4-ifjk.geojson?$limit=500",
    "hvi_zcta.json": "https://data.cityofnewyork.us/resource/4mhf-duep.json?$limit=500",
    "stations.json": "https://data.ny.gov/resource/39hk-dx4f.json?$limit=1000",
}

MAX_PLACES = 12
MAX_STATIONS = 8
PARK_SKIP = {
    "Undeveloped",
    "Nature Area",
    "Cemetery",
    "Lot",
}  # typecategory: not places to go
MIN_NTA_SHARE = (
    0.3  # an NTA counts when at least this share of its area is in the district
)


def fetch() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        print("fetching", name)
        with urllib.request.urlopen(url, timeout=120) as r:
            (WORK / name).write_bytes(r.read())


def point(geom) -> tuple[float, float]:
    p = gpd.GeoSeries([geom], crs=CRS).to_crs(4326).iloc[0]
    return round(p.x, 6), round(p.y, 6)


def neighborhoods(cd_geom, nta, hvi_by_zip, zips, tnc) -> list[dict]:
    out = []
    for _, n in nta[nta.ntatype == "0"].iterrows():
        inter = n.geometry.intersection(cd_geom)
        if inter.is_empty or inter.area < MIN_NTA_SHARE * n.geometry.area:
            continue
        # heat vulnerability: area-weighted over the ZIP code areas the neighborhood overlaps
        z = zips[zips.intersects(inter)].copy()
        z["w"] = z.geometry.intersection(inter).area
        z = z[z.hvi.notna() & (z.w > 0)]
        hvi = round(float((z.hvi * z.w).sum() / z.w.sum())) if len(z) else None
        row = tnc[tnc.ntacode2020 == n.nta2020]
        canopy = float(row.canopy_2021_percent.iloc[0]) if len(row) else None
        lon, lat = point(inter.representative_point())
        note = []
        if canopy is not None:
            note.append(f"{canopy:.0f}% tree cover")
        if hvi is not None:
            note.append(f"heat vulnerability {hvi} of 5")
        out.append(
            {
                "kind": "neighborhood",
                "label": n.ntaname,
                "note": ", ".join(note),
                "lon": lon,
                "lat": lat,
                "zoom": 15.4,
                "canopyPct": None if canopy is None else round(canopy, 1),
                "hvi": hvi,
            }
        )
    # the places most in need first: least tree cover, then most heat-vulnerable
    out.sort(
        key=lambda x: (
            x["canopyPct"] if x["canopyPct"] is not None else 99,
            -(x["hvi"] or 0),
        )
    )
    return out


def stations(cd_geom, st) -> list[dict]:
    inside = st[st.within(cd_geom)].copy()
    rows = []
    for _, g in inside.groupby("complex_id"):
        routes = sorted({r for v in g.daytime_routes for r in str(v).split()})
        names = list(dict.fromkeys(g.stop_name))
        lon, lat = point(g.geometry.union_all().centroid)
        rows.append(
            {
                "kind": "station",
                "label": " / ".join(names),
                "note": f"{' '.join(routes)} {'train' if len(routes) == 1 else 'trains'}",
                "lon": lon,
                "lat": lat,
                "zoom": 16.6,
                "_lines": len(routes),
            }
        )
    rows.sort(key=lambda x: (-x["_lines"], x["label"]))
    for r in rows:
        del r["_lines"]
    return rows[:MAX_STATIONS]


def parks(cd: str, cd_geom) -> list[dict]:
    pk = gpd.read_file(
        ROOT / "package" / cd / f"vectors_{cd}.gpkg", layer="parks_properties"
    ).to_crs(CRS)
    pk["a"] = pd.to_numeric(pk.acres, errors="coerce").fillna(0)
    out = []
    for _, p in pk.sort_values("a", ascending=False).iterrows():
        rp = p.geometry.representative_point()
        if (
            p.typecategory in PARK_SKIP
            or not cd_geom.contains(rp)
            or "Island" in str(p.signname)
        ):
            continue
        lon, lat = point(rp)
        out.append(
            {
                "kind": "park",
                "label": p.signname,
                "note": f"Park, {p.a:.0f} acres",
                "lon": lon,
                "lat": lat,
                "zoom": 16.4,
            }
        )
    return out


def plazas(cd: str, cd_geom) -> list[dict]:
    pl = gpd.read_file(
        ROOT / "package" / cd / f"vectors_{cd}.gpkg", layer="dot_pedestrian_plazas"
    ).to_crs(CRS)
    out = []
    for _, p in pl.iterrows():
        if not cd_geom.contains(p.geometry.representative_point()):
            continue
        lon, lat = point(p.geometry.representative_point())
        out.append(
            {
                "kind": "plaza",
                "label": p.plazaname,
                "note": f"Pedestrian plaza on {p.onstreet}",
                "lon": lon,
                "lat": lat,
                "zoom": 17.2,
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--fetch",
        action="store_true",
        help="download the inputs to work/jump_to/ first",
    )
    args = ap.parse_args()
    if args.fetch:
        fetch()

    nta = gpd.read_file(WORK / "nta2020.geojson").to_crs(CRS)
    zips = gpd.read_file(WORK / "modzcta.geojson").to_crs(CRS)
    hvi = pd.DataFrame(json.loads((WORK / "hvi_zcta.json").read_text()))
    hvi_by_zip = dict(zip(hvi.zcta20, hvi.hvi.astype(float), strict=True))
    zips["hvi"] = zips.modzcta.map(hvi_by_zip)
    st_raw = pd.DataFrame(json.loads((WORK / "stations.json").read_text()))
    st = gpd.GeoDataFrame(
        st_raw,
        geometry=gpd.points_from_xy(
            st_raw.gtfs_longitude.astype(float), st_raw.gtfs_latitude.astype(float)
        ),
        crs=4326,
    ).to_crs(CRS)
    tnc = pd.read_csv(TNC_NTA)

    out: dict[str, list[dict]] = {}
    for cd in DISTRICTS:
        cd_geom = (
            gpd.read_file(
                ROOT / "package" / cd / f"vectors_{cd}.gpkg", layer="cd_boundary"
            )
            .to_crs(CRS)
            .union_all()
        )
        hoods = neighborhoods(cd_geom, nta, hvi_by_zip, zips, tnc)
        stops = stations(cd_geom, st)
        sq = plazas(cd, cd_geom)
        # neighborhoods and plazas always; stations, then the largest parks, fill up to a dozen
        room = max(0, MAX_PLACES - len(hoods) - len(sq))
        stops = stops[: max(3, min(len(stops), room - 2))]
        pk = parks(cd, cd_geom)[
            : max(0, MAX_PLACES - len(hoods) - len(sq) - len(stops))
        ]
        out[cd] = (hoods + stops + sq + pk)[:MAX_PLACES]
        print(
            cd,
            len(hoods),
            "neighborhoods,",
            len(stops),
            "stations,",
            len(sq),
            "plazas,",
            len(pk),
            "parks",
        )
        for p in out[cd]:
            print("   ", p["kind"], "|", p["label"], "|", p["note"])

    OUT.write_text(
        json.dumps(
            {
                "_about": "Written by scripts/build_jump_to.py: places per district the map can fly to. Neighborhoods are 2020 NTAs with TNC 2021 tree cover and the Heat Vulnerability Index (ZIP code areas, by area); stations from MTA Subway Stations; plazas from DOT Pedestrian Plazas.",
                **out,
            },
            indent=1,
        )
        + "\n"
    )
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
