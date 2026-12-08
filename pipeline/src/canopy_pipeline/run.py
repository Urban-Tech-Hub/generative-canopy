"""The pipeline for one setting, as four resumable steps that talk through the store.

Every setting is built ahead by an operator (`canopy precompute`, `canopy prebuild`); the public
tool only reads the files below. Locally run_all() calls the steps in order; in AWS each is a Lambda task in
the Step Functions state machine (infra/app/template.yaml), so a slow real engine can replace a
step without touching the others.

    results/<hash>/scenario.json   normalized request
    results/<hash>/status.json     queued | running | ready | failed   (no-store)
    results/<hash>/sites.json      new trees                           (immutable)
    results/<hash>/shade_pos.u32   sidewalk cells whose shade changes  (immutable)
    results/<hash>/shade_after.u8  their shade after, [hour][cell]     (immutable)
    results/<hash>/heat_after.u8   felt heat after, per heat cell      (immutable)
                                   0..255 over heatDisplay.standinRangeC while heat is a stand-in
    results/<hash>/summary.json    totals; written last = the result is complete
    pipeline-data/work/<hash>/     intermediates and surrogate training data
"""

from __future__ import annotations

import time
from datetime import UTC, datetime

import numpy as np

from . import heat as heat_mod
from . import shade as shade_mod
from .config import planting_level, preset_of, slider_components, strategy
from .district import load_district
from .scenario import normalize, scenario_hash
from .select import Selection, select_sites, site_table
from .store import (
    IMMUTABLE,
    NO_STORE,
    Store,
    read_json,
    read_npz,
    write_array,
    write_json,
    write_npz,
)
from .whoplants import who_groups, who_plants

STEPS = ("select", "shade", "heat", "summarize")


def rkey(h: str, name: str) -> str:
    return f"results/{h}/{name}"


def wkey(h: str, name: str) -> str:
    return f"pipeline-data/work/{h}/{name}"


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def is_ready(store: Store, h: str) -> bool:
    return store.exists(rkey(h, "summary.json"))


def read_status(store: Store, h: str) -> dict | None:
    k = rkey(h, "status.json")
    return read_json(store, k) if store.exists(k) else None


def set_status(store: Store, h: str, state: str, **extra) -> dict:
    st = {"hash": h, "state": state, "updated": now(), **extra}
    write_json(store, rkey(h, "status.json"), st, cache_control=NO_STORE)
    return st


def engines_for(cfg: dict, mode: str) -> dict:
    return {"shade": cfg["engines"]["shade"][mode], "heat": cfg["engines"]["heat"][mode]}


def prepare(store: Store, cfg: dict, raw: dict, mode: str = "interactive") -> tuple[str, dict, dict]:
    """Normalize, hash, and record the request. Returns (hash, scenario, job input)."""
    sc = normalize(raw, cfg)
    h = scenario_hash(sc)
    if not is_ready(store, h):
        write_json(store, rkey(h, "scenario.json"), sc, cache_control=IMMUTABLE)
    job = {"hash": h, "mode": mode, "engines": engines_for(cfg, mode), "allowPaid": mode == "precompute"}
    return h, sc, job


# --- steps --------------------------------------------------------------------------------------
def step_select(store: Store, cfg: dict, h: str, **_) -> dict:
    t = time.perf_counter()
    sc = read_json(store, rkey(h, "scenario.json"))
    set_status(store, h, "running", step="select")
    dd = load_district(store, cfg, sc["district"])
    sel = select_sites(dd, cfg, strategy(cfg, sc["strategy"]), sc["priorities"], sc["level"])
    write_json(store, rkey(h, "sites.json"), site_table(dd, cfg, sel), cache_control=IMMUTABLE)
    write_npz(
        store, wkey(h, "select.npz"),
        idx=sel.idx, added=np.int64(sel.added_cells), after=np.float64(sel.canopy_after_pct),
        full_trees=np.int64(sel.full_trees), full_after=np.float64(sel.full_after_pct),
        goal=np.float64(sel.goal_pct), goal_reached=np.bool_(sel.goal_reached),
    )
    return {"trees": len(sel.idx), "seconds": round(time.perf_counter() - t, 3)}


def _selection(store: Store, h: str) -> Selection:
    z = read_npz(store, wkey(h, "select.npz"))
    return Selection(z["idx"], int(z["added"]), float(z["after"]), int(z["full_trees"]), float(z["full_after"]),
                     float(z["goal"]), bool(z["goal_reached"]))


def near_masks(dd, cfg: dict) -> list[tuple[dict, np.ndarray]]:
    """For each priority slider, the sidewalk cells near any of the components it gathers."""
    out = []
    for p, members in zip(cfg["priorities"], slider_components(cfg), strict=True):
        bits = sum(1 << k for k in members)
        out.append((p, (dd.sw_near & bits) != 0))
    return out


# Engines whose heat counts as a simulated run (the stand-in stands in for one); anything else
# is an estimate from simulated runs and is labelled so in the interface.
SIMULATED_HEAT = {"standin", "infrared"}


def heat_stats(dd, cfg: dict, heat_today: np.ndarray, heat_after: np.ndarray, sw_changed: np.ndarray) -> dict:
    """Felt heat in degrees of UTCI. While the engine is a stand-in its 0..1 values are spread
    over heatDisplay.standinRangeC, a made-up scale that lets the interface be judged."""
    hd = cfg["heatDisplay"]
    lo, hi = (float(x) for x in hd["standinRangeC"])
    today_c = lo + heat_today * (hi - lo)
    after_c = lo + heat_after * (hi - lo)
    change = after_c - today_c

    def band_shares(c: np.ndarray) -> dict:
        out = {}
        for b in hd["bands"]:
            m = np.ones(len(c), bool)
            if b["fromC"] is not None:
                m &= c >= b["fromC"]
            if b["toC"] is not None and b is not hd["bands"][-1]:
                m &= c < b["toC"]
            out[b["id"]] = float(m.mean())
        return out

    # 10 m heat cell of every sidewalk cell, to read heat near priority places and new shade
    g, g10 = dd.grid, dd.grid10
    f = round(g10.cell / g.cell)
    sw = dd.sw_cells.astype(np.int64)
    sw10 = (sw // g.nx // f) * g10.nx + (sw % g.nx) // f
    full = np.full(g10.size, np.nan, np.float32)
    full[dd.heat["cells"].astype(np.int64)] = change

    def mean_change(mask: np.ndarray) -> float | None:
        v = full[np.unique(sw10[mask])]
        v = v[~np.isnan(v)]
        return float(v.mean()) if len(v) else None

    near = []
    for p, m in near_masks(dd, cfg):
        near.append({"id": p["id"], "label": p["label"], "changeC": mean_change(m) if m.any() else None})
    return {
        "index": hd["index"],
        "scale": "standin",
        "rangeC": [lo, hi],
        "meanTodayC": float(today_c.mean()),
        "meanAfterC": float(after_c.mean()),
        "meanChangeC": float(change.mean()),
        "newShadeChangeC": mean_change(sw_changed) if sw_changed.any() else None,
        "nearPriority": near,
        "bandsToday": band_shares(today_c),
        "bandsAfter": band_shares(after_c),
        "shareCooler": float((change < -float(hd["aboutTheSameC"])).mean()),
    }


def step_shade(store: Store, cfg: dict, h: str, engine: str = "geometric", **_) -> dict:
    t = time.perf_counter()
    sc = read_json(store, rkey(h, "scenario.json"))
    set_status(store, h, "running", step="shade")
    dd = load_district(store, cfg, sc["district"])
    sel = _selection(store, h)
    c = dd.cand
    sizes = cfg["treeSizes"]
    r = np.array([s["crownDiameterM"] / 2 for s in sizes])[c["size"][sel.idx]]
    hh = np.array([s["heightM"] for s in sizes])[c["size"][sel.idx]]
    sites = {"x": c["x"][sel.idx], "y": c["y"][sel.idx], "r": r, "h": hh, "cand": sel.idx}
    res = shade_mod.get_engine(engine, store, cfg).scenario(dd, sites)
    write_array(store, rkey(h, "shade_pos.u32"), res.sw_pos.astype(np.uint32), cache_control=IMMUTABLE)
    write_array(store, rkey(h, "shade_after.u8"), res.sw_after.astype(np.uint8), cache_control=IMMUTABLE)
    write_npz(store, wkey(h, "shade.npz"), win_cells=res.win_cells, win_delta=res.win_delta, engine=np.str_(res.engine))
    return {"engine": res.engine, "changedSidewalkCells": len(res.sw_pos), "seconds": round(time.perf_counter() - t, 3)}


def step_heat(store: Store, cfg: dict, h: str, engine: str = "surrogate", allowPaid: bool = False, **_) -> dict:
    t = time.perf_counter()
    sc = read_json(store, rkey(h, "scenario.json"))
    set_status(store, h, "running", step="heat")
    dd = load_district(store, cfg, sc["district"])
    z = read_npz(store, wkey(h, "shade.npz"))
    sun_exp = heat_mod.sun_exposure(dd, z["win_cells"], z["win_delta"])
    res = heat_mod.get_engine(engine, store, cfg).run(dd, sun_exp, allow_paid=allowPaid)
    write_array(store, rkey(h, "heat_after.u8"), np.round(res.values * 255).astype(np.uint8), cache_control=IMMUTABLE)
    write_npz(
        store, wkey(h, "heat.npz"),
        district=np.str_(dd.id), engine=np.str_(res.engine), resultsVersion=np.str_(cfg["resultsVersion"]),
        sun_exp=res.sun_exp.astype(np.float16), full=res.full.astype(np.float16), note=np.str_(res.note),
    )
    return {"engine": res.engine, "note": res.note, "seconds": round(time.perf_counter() - t, 3)}


def step_summarize(store: Store, cfg: dict, h: str, timings: dict | None = None, **_) -> dict:
    sc = read_json(store, rkey(h, "scenario.json"))
    dd = load_district(store, cfg, sc["district"])
    sel = _selection(store, h)
    shade_w = read_npz(store, wkey(h, "shade.npz"))
    heat_w = read_npz(store, wkey(h, "heat.npz"))
    from .store import read_array

    pos = read_array(store, rkey(h, "shade_pos.u32"), np.uint32).astype(np.int64)
    after_vals = read_array(store, rkey(h, "shade_after.u8"), np.uint8).reshape(len(dd.hours), -1)
    base = dd.base_sw.astype(np.float32) / 255
    after = base.copy()
    after[:, pos] = after_vals.astype(np.float32) / 255
    win = [dd.hours.index(x) for x in dd.win_hours]
    ca = dd.cell_area

    near = []
    for p, m in near_masks(dd, cfg):
        if m.any():
            near.append({
                "id": p["id"], "label": p["label"], "sidewalkM2": float(m.sum() * ca),
                "today": float(base[win][:, m].mean()), "after": float(after[win][:, m].mean()),
            })
        else:
            near.append({"id": p["id"], "label": p["label"], "sidewalkM2": 0.0, "today": None, "after": None})

    cells = dd.heat["cells"].astype(np.int64)
    heat_today = dd.heat["base_value"].reshape(-1)[cells]
    heat_after = read_array(store, rkey(h, "heat_after.u8"), np.uint8).astype(np.float32) / 255
    sw_changed = np.zeros(len(dd.sw_cells), bool)
    sw_changed[pos] = True
    st = strategy(cfg, sc["strategy"])
    lv = planting_level(cfg, sc["level"])
    heat_engine = str(heat_w["engine"])
    cand = dd.cand
    sizes = np.bincount(cand["size"][sel.idx], minlength=len(cfg["treeSizes"]))
    summary = {
        "hash": h,
        "scenario": sc,
        "synthetic": cfg["synthetic"],
        "createdAt": now(),
        "district": {"id": dd.id, "name": dd.meta["name"]},
        "strategy": {"id": st["id"], "label": st["label"]},
        "level": {"id": lv["id"], "label": lv["label"], "fullTrees": sel.full_trees,
                  "goalPct": sel.goal_pct, "goalReached": sel.goal_reached},
        "preset": preset_of(cfg, sc["priorities"]),
        "trees": {
            "new": len(sel.idx),
            "bySize": {s["id"]: int(n) for s, n in zip(cfg["treeSizes"], sizes)},
        },
        "canopy": {
            "todayPct": dd.canopy_today_pct,
            "afterPct": sel.canopy_after_pct,
            "addedM2": sel.added_cells * ca,
            "fullPct": sel.full_after_pct,
        },
        "shade": {
            "hours": dd.hours,
            "window": cfg["heatWindow"]["label"],
            "sidewalkM2": float(len(dd.sw_cells) * ca),
            "todayByHour": [float(v) for v in base.mean(axis=1)],
            "afterByHour": [float(v) for v in after.mean(axis=1)],
            "windowToday": float(base[win].mean()),
            "windowAfter": float(after[win].mean()),
            "newlyShadedM2ByHour": [float(v) for v in ((after - base).sum(axis=1) * ca)],
            "nearPriority": near,
        },
        "heat": {
            "window": cfg["heatWindow"]["label"],
            "basis": "simulated" if heat_engine in SIMULATED_HEAT else "estimated",
            "cellM2": dd.grid10.cell**2,
            **heat_stats(dd, cfg, heat_today, heat_after, sw_changed),
        },
        "whoPlants": (rows := who_plants(dd, cfg, sel.idx)),
        "whoGroups": who_groups(cfg, rows),
        "engines": {
            "select": "ranked-v3",
            "shade": str(shade_w["engine"]),
            "heat": heat_engine,
            "heatNote": str(heat_w["note"]),
        },
        "timings": timings or {},
    }
    write_json(store, rkey(h, "summary.json"), summary, cache_control=IMMUTABLE)
    set_status(store, h, "ready")
    return {"ready": True}


def run_all(store: Store, cfg: dict, raw: dict, mode: str = "interactive", force: bool = False) -> dict:
    """Run every step in-process. Returns the summary."""
    h, _sc, job = prepare(store, cfg, raw, mode)
    if is_ready(store, h) and not force:
        return read_json(store, rkey(h, "summary.json"))
    try:
        timings = {}
        timings["select"] = step_select(store, cfg, h)
        timings["shade"] = step_shade(store, cfg, h, engine=job["engines"]["shade"])
        timings["heat"] = step_heat(store, cfg, h, engine=job["engines"]["heat"], allowPaid=job["allowPaid"])
        step_summarize(store, cfg, h, timings=timings)
    except Exception as e:
        set_status(store, h, "failed", error=f"{type(e).__name__}: {e}")
        raise
    return read_json(store, rkey(h, "summary.json"))
