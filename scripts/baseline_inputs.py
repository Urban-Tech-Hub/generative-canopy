"""Write the measured block of config/baseline.json: canopy gained and lost, 2017 to 2021.

    uv run python scripts/baseline_inputs.py [--package package] [--cd 202 305 404] [--step 4]

For each district and each kind of land (config landClasses) it counts, inside the district
line, the cells of the TNC / UVM canopy change raster (canopy_change_2017_2021_6in_<cd>.tif:
1 canopy in both years, 2 gained, 3 lost) and writes the areas in acres:

    acres        land of this kind
    canopy2017   canopy in 2017 (no change + lost)
    canopy2021   canopy in 2021 (no change + gained)
    gained       canopy in 2021 that was not canopy in 2017
    gainedNew    the part of gained that is on a patch of 2021 canopy holding no canopy of
                 2017: a tree that was not there in 2017 (or was too small to be seen)
    lost         canopy in 2017 that was not canopy in 2021

gainedNew is how The Nature Conservancy separates new trees from the growth of existing ones
(State of the Urban Forest in New York City, 2021; Growing Greener, 2026): gain that touches
earlier canopy counts as growth. A tree planted beside an older crown is therefore counted as
growth. Patches are joined across cell corners, on the cells as read (--step).

The kind of land is the tax lot's land class (canopy_pipeline.landclass.lot_classes, the same
split the rest of the tool uses), a Parks property where there is no lot, and street everywhere
else. The raster is read at every --step-th cell each way (2 ft cells for the default 4), which
moves a district's canopy by less than 0.1%.

Everything else in config/baseline.json is edited by hand and is kept as it is.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
import rasterio.features
from affine import Affine
from canopy_pipeline.config import load_config
from canopy_pipeline.landclass import lot_classes
from scipy import ndimage

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "config" / "baseline.json"
SAME, GAINED, LOST = 1, 2, 3
SQFT_PER_ACRE = 43560.0
SOURCE = (
    "TNC / UVM tree canopy change 2017-2021, 6 in (Zenodo 10.5281/zenodo.14053441), as packaged in "
    "canopy_change_2017_2021_6in_<cd>.tif; counted by scripts/baseline_inputs.py"
)


def measure(package: Path, cd: str, class_ids: list[str], step: int) -> dict[str, dict[str, float]]:
    """Acres of land, canopy, gain and loss per land class inside one district."""
    with rasterio.open(package / cd / f"canopy_change_2017_2021_6in_{cd}.tif") as r:
        h, w = r.height // step, r.width // step
        change = r.read(1, out_shape=(h, w))  # nearest cell: a sample, not an average
        tf = r.transform * Affine.scale(r.width / w, r.height / h)
        crs = r.crs
    vectors = package / cd / f"vectors_{cd}.gpkg"
    line = gpd.read_file(vectors, layer="cd_boundary").to_crs(crs)
    lots = gpd.read_file(vectors, layer="mappluto").to_crs(crs)
    parks = gpd.read_file(vectors, layer="parks_properties").to_crs(crs)
    inside = rasterio.features.rasterize(
        [(g, 1) for g in line.geometry], out_shape=(h, w), transform=tf, fill=0, dtype="uint8"
    ).astype(bool)
    land = np.full((h, w), class_ids.index("street"), np.uint8)
    rasterio.features.rasterize(
        [(g, class_ids.index("park")) for g in parks.geometry if g is not None], out=land, transform=tf
    )
    rasterio.features.rasterize(
        [(g, class_ids.index(c)) for g, c in zip(lots.geometry, lot_classes(lots), strict=True) if g is not None],
        out=land, transform=tf,
    )  # fmt: skip
    # gain on patches of 2021 canopy with no 2017 canopy in them: trees new since 2017
    patch, n = ndimage.label((change == SAME) | (change == GAINED), np.ones((3, 3), bool))
    had_2017 = np.bincount(patch.ravel(), weights=(change == SAME).ravel(), minlength=n + 1) > 0
    new_tree = (change == GAINED) & ~had_2017[patch]
    del patch
    acre = abs(tf.a * tf.e) / SQFT_PER_ACRE
    out = {}
    for k, cid in enumerate(class_ids):
        here = inside & (land == k)
        cells = change[here]
        if not len(cells):
            continue
        same, gained, lost = (int((cells == v).sum()) for v in (SAME, GAINED, LOST))
        out[cid] = {
            "acres": round(len(cells) * acre, 2),
            "canopy2017": round((same + lost) * acre, 2),
            "canopy2021": round((same + gained) * acre, 2),
            "gained": round(gained * acre, 2),
            "gainedNew": round(int(new_tree[here].sum()) * acre, 2),
            "lost": round(lost * acre, 2),
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", default=str(ROOT / "package"))
    ap.add_argument("--cd", nargs="*")
    ap.add_argument("--step", type=int, default=4, help="read every step-th cell each way (default 4: 2 ft cells)")
    a = ap.parse_args()
    cfg = load_config()
    class_ids = [c["id"] for c in cfg["landClasses"]]
    b = json.loads(BASELINE.read_text())
    measured = b.setdefault("measured", {})
    districts = measured.setdefault("districts", {})
    for d in cfg["districts"]:
        cd = d["id"]
        if a.cd and cd not in a.cd:
            continue
        districts[cd] = measure(Path(a.package), cd, class_ids, a.step)
        c17, c21 = (sum(r[k] for r in districts[cd].values()) for k in ("canopy2017", "canopy2021"))
        land = sum(r["acres"] for r in districts[cd].values())
        g, gn = (sum(r[k] for r in districts[cd].values()) for k in ("gained", "gainedNew"))
        print(f"{cd}: canopy {100 * c17 / land:.1f}% in 2017, {100 * c21 / land:.1f}% in 2021, {land:,.0f} acres; "
              f"{100 * gn / g:.0f}% of the gain is on new patches")
    measured["source"] = SOURCE
    measured["cellFt"] = 0.5 * a.step
    BASELINE.write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n")
    print(f"wrote {BASELINE}")


if __name__ == "__main__":
    main()
