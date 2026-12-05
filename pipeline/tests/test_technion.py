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
