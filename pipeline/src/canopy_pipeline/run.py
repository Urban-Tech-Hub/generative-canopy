"""The pipeline for one setting, as four resumable steps that talk through the store.

Every setting is built ahead, fully simulated, by an operator (`canopy precompute`, or
`canopy prebuild` to fill gaps); the public tool only reads the files below. run_all() calls the steps in order (CLI and dev server); keeping
them separate lets a slow real engine replace a step without touching the others.

    results/<hash>/scenario.json   normalized request
    results/<hash>/status.json     queued | running | ready | failed   (no-store)
    results/<hash>/sites.json      new trees                           (immutable)
    results/<hash>/shade_pos.u32   sidewalk cells whose shade changes  (immutable)
    results/<hash>/shade_after.u8  their shade after, [hour][cell]     (immutable)
    results/<hash>/heat_after.u8   felt heat after, per heat cell      (immutable)
                                   0..255 over heatDisplay.standinRangeC while heat is a stand-in
    results/<hash>/summary.json    totals; written last = the result is complete
    pipeline-data/work/<hash>/     intermediates
"""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime

import numpy as np

from . import baseline as baseline_mod
from . import baseline_map
from . import cost as cost_mod
from . import growth as growth_mod
from . import heat as heat_mod
from . import shade as shade_mod
from .config import candidate_tiers, slider_components, tier_ids
from .district import load_district
from .grid import block_mean
from .placement import DEFAULT_ENGINE
from .placement import engine_name as placement_engine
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
    return {"placement": placement_engine(cfg, mode), "shade": cfg["engines"]["shade"][mode], "heat": cfg["engines"]["heat"][mode]}


def prepare(store: Store, cfg: dict, raw: dict, mode: str = "interactive") -> tuple[str, dict, dict]:
    """Normalize, hash, and record the request. Returns (hash, scenario, job input)."""
    sc = normalize(raw, cfg)
    h = scenario_hash(sc)
    if not is_ready(store, h):
        write_json(store, rkey(h, "scenario.json"), sc, cache_control=IMMUTABLE)
    job = {"hash": h, "mode": mode, "engines": engines_for(cfg, mode), "allowPaid": mode == "precompute"}
    return h, sc, job


# --- steps --------------------------------------------------------------------------------------
def step_select(store: Store, cfg: dict, h: str, engine: str | None = None, **_) -> dict:
    t = time.perf_counter()
    sc = read_json(store, rkey(h, "scenario.json"))
    set_status(store, h, "running", step="select")
    dd = load_district(store, cfg, sc["district"])
    sel = select_sites(dd, cfg, sc["strategies"], engine)
    write_json(store, rkey(h, "sites.json"), site_table(dd, cfg, sel), cache_control=IMMUTABLE)
    write_npz(
        store, wkey(h, "select.npz"),
        idx=sel.idx, added=np.float64(sel.added_cells), after=np.float64(sel.canopy_after_pct),
        goal=np.float64(sel.goal_pct), goal_reached=np.bool_(sel.goal_reached), parts=np.str_(json.dumps(sel.parts)),
        engine=np.str_(sel.engine),
    )
    return {"engine": sel.engine, "trees": len(sel.idx), "seconds": round(time.perf_counter() - t, 3)}


def _selection(store: Store, h: str) -> Selection:
    z = read_npz(store, wkey(h, "select.npz"))
    return Selection(z["idx"], float(z["added"]), float(z["after"]), float(z["goal"]), bool(z["goal_reached"]),
                     json.loads(str(z["parts"])), str(z["engine"]) if "engine" in z else DEFAULT_ENGINE)


def sidewalk_in_district(dd) -> np.ndarray:
    """Per sidewalk cell, whether it lies inside the district line. Summaries count only these;
    the arrays the map draws still cover the 300 m buffer."""
    return dd.cd.reshape(-1)[dd.sw_cells.astype(np.int64)]


def heat_in_district(dd) -> np.ndarray:
    """Per heat cell (dd.heat["cells"] order), whether most of its 10 m square is in the district."""
    f = round(dd.grid10.cell / dd.grid.cell)
    cd10 = block_mean(dd.cd.astype(np.float32), f).reshape(-1) >= 0.5
    return cd10[dd.heat["cells"].astype(np.int64)]


def near_masks(dd, cfg: dict) -> list[tuple[dict, np.ndarray]]:
    """For each priority, the sidewalk cells inside the district near any of the components it
    gathers."""
    inside = sidewalk_in_district(dd)
    out = []
    for p, members in zip(cfg["priorities"], slider_components(cfg), strict=True):
        bits = sum(1 << k for k in members)
        out.append((p, ((dd.sw_near & bits) != 0) & inside))
    return out


def heat_stats(dd, cfg: dict, heat_today: np.ndarray, heat_after: np.ndarray, sw_changed: np.ndarray) -> dict:
    """Felt heat in degrees of UTCI. While the engine is a stand-in its 0..1 values are spread
    over heatDisplay.standinRangeC, a made-up scale that lets the interface be judged."""
    hd = cfg["heatDisplay"]
    lo, hi = (float(x) for x in hd["standinRangeC"])
    today_all = lo + heat_today * (hi - lo)
    change_all = lo + heat_after * (hi - lo) - today_all
    inside = heat_in_district(dd)
    today_c, change = today_all[inside], change_all[inside]
    after_c = today_c + change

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
    full[dd.heat["cells"].astype(np.int64)] = change_all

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
        "heatCells": int(inside.sum()),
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
    baseline = baseline_mod.active(cfg)
    if len(sel.idx) == 0 and baseline is not None:
        # nothing switched on, but today's trees have changed by the horizon year: no new shadow
        # to add, and a shade change for the heat step all the same
        res = shade_mod.get_engine(engine, store, cfg).scenario(dd, None)
        write_array(store, rkey(h, "shade_pos.u32"), res.sw_pos.astype(np.uint32), cache_control=IMMUTABLE)
        write_array(store, rkey(h, "shade_after.u8"), res.sw_after.astype(np.uint8), cache_control=IMMUTABLE)
        write_npz(store, wkey(h, "shade.npz"), win_cells=res.win_cells, win_delta=res.win_delta, engine=np.str_(res.engine))
        return {"engine": res.engine, "changedSidewalkCells": 0, "seconds": round(time.perf_counter() - t, 3)}
    if len(sel.idx) == 0:  # nothing switched on: the district today, no engine to run
        n_hours = len(dd.hours)
        write_array(store, rkey(h, "shade_pos.u32"), np.zeros(0, np.uint32), cache_control=IMMUTABLE)
        write_array(store, rkey(h, "shade_after.u8"), np.zeros((n_hours, 0), np.uint8), cache_control=IMMUTABLE)
        write_npz(store, wkey(h, "shade.npz"), win_cells=np.zeros(0, np.int64), win_delta=np.zeros(0, np.float32),
                  engine=np.str_("baseline"))
        return {"engine": "baseline", "changedSidewalkCells": 0, "seconds": round(time.perf_counter() - t, 3)}
    c = dd.cand
    g = growth_mod.active(cfg)
    if g is None:
        sizes = cfg["treeSizes"]
        r = np.array([s["crownDiameterM"] / 2 for s in sizes])[c["size"][sel.idx]]
        hh = np.array([s["heightM"] for s in sizes])[c["size"][sel.idx]]
        sites = {"x": c["x"][sel.idx], "y": c["y"][sel.idx], "r": r, "h": hh, "cand": sel.idx}
    else:
        # the growth model: each tree at its crown and height in the horizon year, its shadow
        # counted by the chance the tree stands. No "cand": shadow footprints computed ahead for
        # one fixed crown (a Technion stamp library) do not apply to these crowns.
        sites = {"x": c["x"][sel.idx], "y": c["y"][sel.idx],
                 "stands": [(st.pos, st.states) for st in growth_mod.stands(dd, cfg, g, sel.idx)]}
    res = shade_mod.get_engine(engine, store, cfg).scenario(dd, sites)
    write_array(store, rkey(h, "shade_pos.u32"), res.sw_pos.astype(np.uint32), cache_control=IMMUTABLE)
    write_array(store, rkey(h, "shade_after.u8"), res.sw_after.astype(np.uint8), cache_control=IMMUTABLE)
    write_npz(store, wkey(h, "shade.npz"), win_cells=res.win_cells, win_delta=res.win_delta, engine=np.str_(res.engine))
    return {"engine": res.engine, "changedSidewalkCells": len(res.sw_pos), "seconds": round(time.perf_counter() - t, 3)}


def step_heat(store: Store, cfg: dict, h: str, engine: str = "standin", allowPaid: bool = False, **_) -> dict:
    t = time.perf_counter()
    sc = read_json(store, rkey(h, "scenario.json"))
    set_status(store, h, "running", step="heat")
    dd = load_district(store, cfg, sc["district"])
    z = read_npz(store, wkey(h, "shade.npz"))
    if str(z["engine"]) == "baseline":  # no trees: felt heat is today's, and no (paid) run is made
        today = dd.heat["base_value"].reshape(-1)[dd.heat["cells"].astype(np.int64)]
        write_array(store, rkey(h, "heat_after.u8"), np.round(today * 255).astype(np.uint8), cache_control=IMMUTABLE)
        write_npz(store, wkey(h, "heat.npz"), district=np.str_(dd.id), engine=np.str_("baseline"),
                  resultsVersion=np.str_(cfg["resultsVersion"]), note=np.str_("No trees added: today's felt heat."))
        return {"engine": "baseline", "note": "no trees", "seconds": round(time.perf_counter() - t, 3)}
    sun_exp = heat_mod.sun_exposure(dd, z["win_cells"], z["win_delta"])
    res = heat_mod.get_engine(engine, store, cfg).run(dd, sun_exp, allow_paid=allowPaid)
    write_array(store, rkey(h, "heat_after.u8"), np.round(res.values * 255).astype(np.uint8), cache_control=IMMUTABLE)
    write_npz(
        store, wkey(h, "heat.npz"),
        district=np.str_(dd.id), engine=np.str_(res.engine), resultsVersion=np.str_(cfg["resultsVersion"]),
        note=np.str_(res.note),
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
    # the shade the new trees were added to: today's, or with config baseline.model on that of
    # today's trees in the horizon year
    then = baseline_map.then_base(store, cfg, dd)
    start = base if then is None else then[0].astype(np.float32) / 255
    after = start.copy()
    after[:, pos] = after_vals.astype(np.float32) / 255
    win = [dd.hours.index(x) for x in dd.win_hours]
    ca = dd.cell_area

    inside = sidewalk_in_district(dd)  # summaries count the district only, not the buffer
    base_in, after_in = base[:, inside], after[:, inside]
    near = []
    for p, m in near_masks(dd, cfg):
        if m.any():
            near.append({
                "id": p["id"], "label": p["label"], "sidewalkM2": float(m.sum() * ca),
                "today": float(base[win][:, m].mean()), "after": float(after[win][:, m].mean()),
            })
        else:
            near.append({"id": p["id"], "label": p["label"], "sidewalkM2": 0.0, "today": None, "after": None})

    # the headline of the Priorities step: sidewalk near any priority place, all priorities together
    any_near = np.zeros(len(dd.sw_cells), bool)
    for _p, m in near_masks(dd, cfg):
        any_near |= m
    near_any = {
        "sidewalkM2": float(any_near.sum() * ca),
        "today": float(base[win][:, any_near].mean()) if any_near.any() else None,
        "after": float(after[win][:, any_near].mean()) if any_near.any() else None,
    }

    cells = dd.heat["cells"].astype(np.int64)
    heat_today = dd.heat["base_value"].reshape(-1)[cells]
    heat_after = read_array(store, rkey(h, "heat_after.u8"), np.uint8).astype(np.float32) / 255
    if str(heat_w["engine"]) == "baseline":
        heat_after = heat_today  # nothing changes: exactly today's, not today's rounded to a byte
    if then is None:
        sw_changed = np.zeros(len(dd.sw_cells), bool)
        sw_changed[pos] = True
    else:  # shade changes wherever a tree of today's stands near a sidewalk
        sw_changed = (np.abs(after - base) > 0.5 / 255).any(axis=0)
    sw_changed &= inside
    cand = dd.cand
    sizes = np.bincount(cand["size"][sel.idx], minlength=len(cfg["treeSizes"]))
    by_tier = np.bincount(candidate_tiers(cfg, cand)[sel.idx], minlength=len(cfg["landTiers"]))
    parts = sel.parts
    on = [s for s in cfg["strategies"] if sc["strategies"][s["id"]]]
    growth = growth_mod.active(cfg)
    costs = cost_mod.active(cfg) if growth is not None and len(sel.idx) else None
    baseline = baseline_mod.active(cfg)
    start_in = start[:, inside]
    summary = {
        "hash": h,
        "scenario": sc,
        "synthetic": cfg["synthetic"],
        "createdAt": now(),
        "district": {"id": dd.id, "name": dd.meta["name"]},
        "strategies": {"on": [s["id"] for s in on], "labels": [s["label"] for s in on]},
        "trees": {
            "new": len(sel.idx),
            "byTier": {t: int(n) for t, n in zip(tier_ids(cfg), by_tier, strict=True)},
            "bySize": {s["id"]: int(n) for s, n in zip(cfg["treeSizes"], sizes)},
        },
        "canopy": {
            "todayPct": dd.canopy_today_pct,
            "afterPct": sel.canopy_after_pct,
            "addedM2": sel.added_cells * ca,
            "allPct": parts["all"]["canopyPct"],  # with every switch on
        },
        # the yardstick: the citywide goal, how far this setting gets, and whether any could reach it
        "goal": {
            "pct": sel.goal_pct,
            "reached": sel.goal_reached,
            "shortByPts": max(0.0, sel.goal_pct - sel.canopy_after_pct),
            "allReaches": bool(parts["all"]["reached"]),
        },
        "parts": parts,
        "shade": {
            "hours": dd.hours,
            "window": cfg["heatWindow"]["label"],
            "sidewalkM2": float(inside.sum() * ca),
            "todayByHour": [float(v) for v in base_in.mean(axis=1)],
            "afterByHour": [float(v) for v in after_in.mean(axis=1)],
            "windowToday": float(base_in[win].mean()),
            "windowAfter": float(after_in[win].mean()),
            "newlyShadedM2ByHour": [float(v) for v in ((after_in - base_in).sum(axis=1) * ca)],
            # with config baseline.model on: today's trees in the horizon year, with no new tree
            **({"windowTodaysTrees": float(start_in[win].mean()),
                "todaysTreesByHour": [float(v) for v in start_in.mean(axis=1)]} if then is not None else {}),
            "nearPriority": near,
            "nearAnyPriority": near_any,
        },
        "heat": {
            "window": cfg["heatWindow"]["label"],
            "basis": "simulated",  # every stored setting is a full run of the heat engine
            "cellM2": dd.grid10.cell**2,
            **heat_stats(dd, cfg, heat_today, heat_after, sw_changed),
        },
        "whoPlants": (rows := who_plants(dd, cfg, sel.idx)),
        "whoGroups": who_groups(cfg, rows),
        # the growth model's assumptions and what it makes of these trees; absent under the
        # fixed rule (one crown, every tree alive)
        **({"growth": growth_mod.summary_block(dd, cfg, growth, sel.idx)} if growth is not None else {}),
        # today's trees in the horizon year; absent while today's canopy is held as it is
        **({"baseline": baseline_mod.summary_block(cfg, baseline, dd.id, dd.canopy_today_pct, dd.meta.get("then"))}
           if baseline is not None else {}),
        # what these trees would cost and who would pay; absent with the cost model off, the
        # growth model off (it gives the planting years and the deaths) or no trees
        **({"cost": cost_mod.summary_block(dd, cfg, costs, sel.idx)} if costs is not None else {}),
        "engines": {
            "select": sel.engine,  # the placement engine
            "growth": growth_mod.model_name(cfg),
            "baseline": baseline_mod.model_name(cfg),
            "shade": str(shade_w["engine"]),
            "heat": str(heat_w["engine"]),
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
        timings["select"] = step_select(store, cfg, h, engine=job["engines"]["placement"])
        timings["shade"] = step_shade(store, cfg, h, engine=job["engines"]["shade"])
        timings["heat"] = step_heat(store, cfg, h, engine=job["engines"]["heat"], allowPaid=job["allowPaid"])
        step_summarize(store, cfg, h, timings=timings)
    except Exception as e:
        set_status(store, h, "failed", error=f"{type(e).__name__}: {e}")
        raise
    return read_json(store, rkey(h, "summary.json"))
