"""`canopy place`: run placement engines on stored districts and compare what they deliver.

Nothing is stored and no setting is built, so it is safe to run at any time. An engine that
breaks a hard rule is reported with the rules it broke, and the command exits 1.
"""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np

from ..config import candidate_tiers, land_class_ids, size_ids, tier_ids
from ..district import load_district
from .check import metrics, problems
from .common import eligible, scores
from .engines import ENGINES, get_engine

if TYPE_CHECKING:
    from ..district import DistrictData
    from ..store import Store


def to_geojson(dd: DistrictData, cfg: dict, idx: np.ndarray, engine: str) -> dict:
    """A layout as GeoJSON points in longitude and latitude, for QGIS or geojson.io. Carries the
    candidate index, land tier, land class, size, the paved flag and the site score; no owner."""
    try:
        from pyproj import Transformer
    except ImportError:  # the pipeline itself needs only numpy
        raise SystemExit("--geojson needs pyproj: run `uv sync` at the repository root") from None
    c = dd.cand
    lon, lat = Transformer.from_crs(dd.meta["crs"], "EPSG:4326", always_xy=True).transform(
        c["x"][idx].astype(np.float64), c["y"][idx].astype(np.float64))
    tiers, classes, sizes = tier_ids(cfg), land_class_ids(cfg), size_ids(cfg)
    tier = candidate_tiers(cfg, c)[idx]
    sc = scores(dd, cfg, eligible(dd, cfg))[idx]
    paved = c["paved"][idx] if "paved" in c else np.zeros(len(idx), np.uint8)
    feats = [
        {"type": "Feature",
         "geometry": {"type": "Point", "coordinates": [round(float(lon[k]), 7), round(float(lat[k]), 7)]},
         "properties": {"candidate": int(i), "tier": tiers[int(tier[k])], "land_class": classes[int(c["cls"][i])],
                        "size": sizes[int(c["size"][i])], "paved": int(paved[k]), "score": round(float(sc[k]), 4)}}
        for k, i in enumerate(idx)
    ]
    return {"type": "FeatureCollection", "name": f"{dd.id}_{engine}", "features": feats}


def compare(store: Store, cfg: dict, districts: list[str] | None, engines: list[str] | None,
            geojson_dir: str | None = None) -> int:
    """Print one table per district, one row per engine. Returns 1 if any engine broke a rule."""
    names = engines or sorted(ENGINES)
    tiers = tier_ids(cfg)
    failed = 0
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        dd = load_district(store, cfg, d["id"])
        ok = eligible(dd, cfg)
        print(f"\n{d['id']} {d['short']}: {len(ok):,} candidate sites, {int(ok.sum()):,} eligible; "
              f"canopy today {dd.canopy_today_pct:.1f}%")
        print(f"{'engine':<16}{'trees':>8}" + "".join(f"{t:>9}" for t in tiers)
              + f"{'canopy':>8}{'+pts':>7}{'shade gain':>12}{'score':>7}{'min m':>7}{'sec':>7}  rules")
        for name in names:
            t0 = time.perf_counter()
            idx = np.asarray(get_engine(name, cfg).place(dd))
            sec = time.perf_counter() - t0
            bad = problems(dd, cfg, idx)
            if bad:
                failed += 1
                print(f"{name:<16}{len(idx):>8,}  BROKEN: " + "; ".join(bad))
                continue
            m = metrics(dd, cfg, idx)
            least = "" if m["minSpacingM"] is None else f"{m['minSpacingM']:.1f}"
            print(f"{name:<16}{m['trees']:>8,}" + "".join(f"{m['byTier'][t]:>9,}" for t in tiers)
                  + f"{m['canopyPct']:>7.1f}%{m['canopyPts']:>7.1f}{m['shadeGain']:>12,.0f}{m['meanScore']:>7.3f}"
                  + f"{least:>7}{sec:>7.1f}  ok")
            if geojson_dir:
                out = Path(geojson_dir) / f"{dd.id}_{name}.geojson"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(to_geojson(dd, cfg, idx.astype(np.int64), name)))
                print(f"{'':<16}wrote {out}")
    print("\ncanopy = district canopy with every switch on and every tree at the crown it is spaced for "
          "(27 ft), all alive; the app's 2040 figure is lower; +pts = points added; shade gain = m2-hours of "
          "new shade on sunny ground, summed per tree (an upper bound); score = mean site score; "
          "min m = closest two new trees.")
    return 1 if failed else 0
