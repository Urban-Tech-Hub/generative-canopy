import io
import json

import numpy as np
from canopy_pipeline.district import load_district
from canopy_pipeline.run import run_all
from canopy_pipeline.shade.technion import ingest_drop
from canopy_pipeline.store import read_array

from .conftest import DID, scenario


def _drop(store, cfg, grid, value=0.5, **overrides):
    prefix = "inbox/technion/test-drop/"
    files = {}
    for h in cfg["hours"]:
        a = np.full(grid.shape, value, np.float32)  # row 0 = north, as the contract says
        buf = io.BytesIO()
        np.save(buf, a)
        name = f"baseline_h{h:02d}.npy"
        store.write_bytes(prefix + name, buf.getvalue())
        files[str(h)] = name
    manifest = {
        "contract": "gc-shade-drop/0", "district": DID, "designDay": cfg["designDay"]["date"],
        "hours": cfg["hours"], "model": {"name": "test", "version": "0"},
        "baseline": {"format": "npy", "files": files}, **overrides,
    }
    store.write_bytes(prefix + "manifest.json", json.dumps(manifest).encode())
    return prefix


def test_ingest_replaces_baseline_and_engine_uses_it(mini, cfg):
    store, info = mini
    prefix = _drop(store, cfg, info["grid"], 0.5)
    rep = ingest_drop(store, cfg, prefix)
    assert rep["ok"], rep
    browser = read_array(store, f"data/{cfg['dataVersion']}/{DID}/shade_base.u8", np.uint8)
    assert abs(browser.mean() - 128) < 1  # the browser's "today" now matches the drop
    assert store.exists(f"data/{cfg['dataVersion']}/{DID}/shade_base.prev.u8")
    assert store.exists(f"pipeline-data/{cfg['dataVersion']}/{DID}/grid.prev.npz")

    tcfg = {**cfg, "engines": {**cfg["engines"], "shade": {"interactive": "technion-drop", "precompute": "technion-drop"}}}
    summ = run_all(store, tcfg, scenario(), mode="precompute")
    assert summ["engines"]["shade"] == "technion-drop"
    assert abs(summ["shade"]["todayByHour"][0] - 128 / 255) < 0.01
    assert summ["shade"]["windowAfter"] > summ["shade"]["windowToday"]


def test_ingest_rejects_wrong_manifest(mini, cfg):
    store, info = mini
    prefix = _drop(store, cfg, info["grid"], designDay="2026-06-21", hours=[12])
    rep = ingest_drop(store, cfg, prefix)
    assert not rep["ok"] and len(rep["problems"]) == 2
    assert store.exists(prefix + "_ingest_report.json")
    assert load_district(store, cfg, DID).base_sw.mean() != 128


def test_ingest_reports_wrong_grid_shape(mini, cfg):
    store, info = mini
    ny, nx = info["grid"].shape
    prefix = _drop(store, cfg, np.zeros((ny + 1, nx)), 0.5)
    rep = ingest_drop(store, cfg, prefix)
    assert not rep["ok"] and len(rep["problems"]) == len(cfg["hours"])
    assert "grid.json" in rep["problems"][0]


def test_kit_describes_the_grid_and_candidates(mini, cfg):
    from canopy_pipeline.shade.technion import write_kit

    store, info = mini
    out = write_kit(store, cfg, DID)
    grid = json.loads(store.read_bytes(out["kit"] + "grid.json"))
    assert [grid["grid"]["ny"], grid["grid"]["nx"]] == list(info["grid"].shape)
    assert grid["hours"] == cfg["hours"] and len(grid["sun"]) == len(cfg["hours"])
    rows = store.read_bytes(out["kit"] + "candidates.csv").decode().strip().split("\n")
    assert rows[0].startswith("id,x_m,y_m") and len(rows) - 1 == out["candidates"]


def test_stamps_are_validated_and_flipped_to_package_rows(mini, cfg):
    store, info = mini
    dd = load_district(store, cfg, DID)
    ny, nx = dd.grid.shape
    n = len(dd.cand["x"])
    # candidate 0 shades the top-left cell of the delivered (north-up) grid at every hour
    arrays = {}
    for hi in range(len(cfg["hours"])):
        ptr = np.zeros(n + 1, np.int64)
        ptr[1:] = 1
        arrays |= {f"ptr_{hi}": ptr, f"cell_{hi}": np.array([0]), f"val_{hi}": np.array([200], np.uint8)}
    buf = io.BytesIO()
    np.savez(buf, **arrays)
    store.write_bytes("inbox/technion/test-drop/stamps.npz", buf.getvalue())
    prefix = _drop(store, cfg, info["grid"], 0.2, stamps={"file": "stamps.npz"})
    assert ingest_drop(store, cfg, prefix)["ok"]
    with np.load(io.BytesIO(store.read_bytes(f"pipeline-data/{cfg['dataVersion']}/{DID}/shade/technion/stamps.npz"))) as z:
        assert z["cell_0"].tolist() == [(ny - 1) * nx]  # north-west corner, in row-0-south order

    bad = {**arrays, "ptr_0": np.zeros(3, np.int64)}
    buf = io.BytesIO()
    np.savez(buf, **bad)
    store.write_bytes("inbox/technion/test-drop/stamps.npz", buf.getvalue())
    rep = ingest_drop(store, cfg, prefix)
    assert not rep["ok"] and "ptr_0" in rep["problems"][0]
