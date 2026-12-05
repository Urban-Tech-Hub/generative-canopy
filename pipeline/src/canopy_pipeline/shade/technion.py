"""Ingest a shade drop from the Technion lab (format: docs/app/shade-drop-contract.md).

A drop is a folder under inbox/technion/<drop-id>/ with manifest.json uploaded last:

    {
      "contract": "gc-shade-drop/0",
      "district": "202",
      "designDay": "2026-07-21",
      "hours": [9, 10, ..., 19],
      "model": {"name": "...", "version": "..."},
      "baseline": {"format": "geotiff" | "npy", "files": {"9": "baseline_h09.tif", ...}},
      "stamps": {"file": "stamps.npz"}            (optional)
    }

GeoTIFFs may be in any CRS and resolution (EPSG:2263 at 0.5 m is expected); they are averaged
onto the district's 2 m grid. NPY files must already be on that grid ([ny, nx], row 0 = NORTH,
values 0..1 shade fraction). The ingest re-baselines the district (prep.rebaseline): sidewalk
shade, baseline heat, site scores and the browser's "today" files all move to the new shade,
with the previous files kept as *.prev.*.
"""

from __future__ import annotations

import io

import numpy as np

from ..district import load_district
from ..prep import rebaseline
from ..store import Store, read_json, read_npz, write_json, write_npz

CONTRACT = "gc-shade-drop/0"


class DropError(ValueError):
    pass


def _read_grid(store: Store, key: str, fmt: str, dd, meta: dict) -> np.ndarray:
    raw = store.read_bytes(key)
    if fmt == "npy":
        a = np.load(io.BytesIO(raw)).astype(np.float32)
        if a.shape != dd.grid.shape:
            raise DropError(f"{key}: shape {a.shape}, expected {dd.grid.shape} (see the kit's grid.json)")
        return a[::-1]  # row 0 = north in the file, south here
    if fmt == "geotiff":
        import rasterio
        from rasterio.io import MemoryFile
        from rasterio.transform import from_origin
        from rasterio.warp import Resampling, reproject

        g = dd.grid
        dst = np.zeros(g.shape, np.float32)
        with MemoryFile(raw) as mf, mf.open() as src:
            reproject(
                source=rasterio.band(src, 1),
                destination=dst,
                src_nodata=src.nodata,
                dst_transform=from_origin(g.x0, g.y0 + g.ny * g.cell, g.cell, g.cell),
                dst_crs=meta["crs"],
                dst_nodata=np.nan,
                resampling=Resampling.average,
            )
        dst = np.nan_to_num(dst, nan=0.0)
        if dst.max() > 1.5:  # delivered as 0..255 or 0..100
            dst = dst / (255.0 if dst.max() > 100.5 else 100.0)
        return dst[::-1]
    raise DropError(f"unknown baseline format {fmt!r}")


def _read_stamps(store: Store, key: str, dd, problems: list[str]) -> dict[str, np.ndarray] | None:
    """Per-candidate shadow footprints, CSR per hour index h: ptr_<h> (n_candidates + 1, int),
    cell_<h> (flat cell = row * nx + col, row 0 = NORTH as in every delivered file), val_<h>
    (uint8 shade 0..255). Returned with cells flipped to this package's row 0 = south."""
    lib = read_npz(store, key)
    ny, nx = dd.grid.shape
    n_cand = len(dd.cand["x"])
    out = {}
    for hi in range(len(dd.hours)):
        try:
            ptr, cell, val = (lib[f"{k}_{hi}"] for k in ("ptr", "cell", "val"))
        except KeyError as e:
            problems.append(f"stamps: missing {e.args[0]}")
            continue
        ptr, cell = ptr.astype(np.int64), cell.astype(np.int64)
        if len(ptr) != n_cand + 1 or ptr[0] != 0 or np.any(np.diff(ptr) < 0) or ptr[-1] != len(cell):
            problems.append(f"stamps: ptr_{hi} must be {n_cand + 1} non-decreasing offsets from 0 to len(cell_{hi})")
            continue
        if len(val) != len(cell) or val.dtype != np.uint8:
            problems.append(f"stamps: val_{hi} must be uint8 with one value per cell")
            continue
        if len(cell) and (cell.min() < 0 or cell.max() >= ny * nx):
            problems.append(f"stamps: cell_{hi} outside the {ny} x {nx} grid")
            continue
        row, col = np.divmod(cell, nx)
        out |= {f"ptr_{hi}": ptr, f"cell_{hi}": ((ny - 1 - row) * nx + col).astype(np.int64), f"val_{hi}": val}
    return out


def ingest_drop(store: Store, cfg: dict, drop: str) -> dict:
    m = read_json(store, drop + "manifest.json")
    problems = []
    if m.get("contract") != CONTRACT:
        problems.append(f"contract must be {CONTRACT}")
    if m.get("designDay") != cfg["designDay"]["date"]:
        problems.append(f"designDay must be {cfg['designDay']['date']}")
    if [int(h) for h in m.get("hours", [])] != cfg["hours"]:
        problems.append(f"hours must be {cfg['hours']}")
    district = str(m.get("district", ""))
    if district not in {d["id"] for d in cfg["districts"]}:
        problems.append(f"unknown district {district!r}")
    if problems:
        report = {"ok": False, "drop": drop, "problems": problems}
        write_json(store, drop + "_ingest_report.json", report)
        return report

    dd = load_district(store, cfg, district)
    meta = dd.meta
    fmt = m["baseline"]["format"]
    files = m["baseline"]["files"]
    base_full = np.zeros((len(dd.hours),) + dd.grid.shape, np.uint8)
    for hi, hour in enumerate(dd.hours):
        name = files.get(str(hour))
        if not name:
            problems.append(f"missing baseline for hour {hour}")
            continue
        try:
            a = np.clip(_read_grid(store, drop + name, fmt, dd, meta), 0, 1)
        except DropError as e:
            problems.append(str(e))
            continue
        base_full[hi] = np.round(a * 255).astype(np.uint8)
    if problems:
        report = {"ok": False, "drop": drop, "problems": problems}
        write_json(store, drop + "_ingest_report.json", report)
        return report

    stamps = None
    if m.get("stamps"):
        stamps = _read_stamps(store, drop + m["stamps"]["file"], dd, problems)
    if problems:
        report = {"ok": False, "drop": drop, "problems": problems}
        write_json(store, drop + "_ingest_report.json", report)
        return report

    out = f"pipeline-data/{cfg['dataVersion']}/{district}/shade/technion/"
    if stamps is not None:
        write_npz(store, out + "stamps.npz", **stamps)
    source = {"engine": "technion-drop", "model": m.get("model", {}), "drop": drop}
    write_json(store, out + "model.json", source)
    stats = rebaseline(store, cfg, district, base_full, source)
    report = {
        "ok": True,
        "drop": drop,
        "district": district,
        "sidewalkShadeByHour": stats["sidewalkShadeByHour"],
        "next": "set engines.shade to technion-drop in config/app.json, bump resultsVersion, redeploy",
    }
    write_json(store, drop + "_ingest_report.json", report)
    return report


def write_kit(store: Store, cfg: dict, district: str) -> dict:
    """outbox/technion/<district>/: what the lab needs to compute a drop for this district.

    grid.json       frame (PROJ string), 2 m grid, design day, hours and sun positions
    candidates.csv  every candidate planting site (id, x_m, y_m, crown diameter, height): the
                    rows a stamps.npz is indexed by. Ids are stable for a dataVersion.
    """
    dd = load_district(store, cfg, district)
    m = dd.meta
    out = f"outbox/technion/{district}/"
    g = m["grid2"]
    write_json(store, out + "grid.json", {
        "contract": CONTRACT,
        "district": district,
        "dataVersion": cfg["dataVersion"],
        "crs": m["crs"],
        "origin": m["origin"],
        "grid": {**g, "rows": "row 0 is the NORTH edge in delivered files", "extent": [
            g["x0"], g["y0"], g["x0"] + g["nx"] * g["cell"], g["y0"] + g["ny"] * g["cell"]]},
        "designDay": cfg["designDay"],
        "hours": cfg["hours"],
        "sun": m["sun"],
        "treeSizes": cfg["treeSizes"],
    })
    c = dd.cand
    sizes = cfg["treeSizes"]
    lines = ["id,x_m,y_m,crown_diameter_m,height_m"]
    for i, (x, y, s) in enumerate(zip(c["x"], c["y"], c["size"], strict=True)):
        lines.append(f"{i},{x:.2f},{y:.2f},{sizes[s]['crownDiameterM']},{sizes[s]['heightM']}")
    store.write_bytes(out + "candidates.csv", ("\n".join(lines) + "\n").encode())
    return {"district": district, "kit": out, "candidates": len(c["x"]), "grid": [g["ny"], g["nx"]]}
