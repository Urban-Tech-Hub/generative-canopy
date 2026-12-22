"""A tiny made-up district (240 m square) built with the same prep code as the real ones."""

from __future__ import annotations

import dataclasses

import numpy as np
import pytest
from canopy_pipeline import baseline as baseline_mod
from canopy_pipeline import baseline_map
from canopy_pipeline.config import load_config
from canopy_pipeline.district import clear_cache
from canopy_pipeline.grid import Grid
from canopy_pipeline.prep import baseline_shade, heat_at, heat_inputs, shade_gain
from canopy_pipeline.store import LocalStore, write_array, write_json, write_npz
from canopy_pipeline.sun import design_day_positions

DID = "202"  # reuse a configured district id
ALL_ON = {"street": 1, "public": 1, "private": 1, "paved": 1}


def make_mini(store: LocalStore, cfg: dict, tree: tuple[float, float] = (70.0, 70.0)) -> dict:
    """tree: where the district's one tree stands. The usual place is on a roof, where its
    shade hardly counts; (100, 80) is open ground in the park."""
    grid = Grid(-120.0, -120.0, 2.0, 120, 120)
    _ny, _nx = grid.shape
    xs, ys = grid.centers()
    X, Y = np.meshgrid(xs, ys)
    # a street grid every 80 m: 12 m roadbed, 4 m sidewalks each side
    def street(v):
        m = np.mod(v + 40, 80)
        return np.minimum(m, 80 - m)
    dist = np.minimum(street(X), street(Y))
    road = dist < 6
    sidewalk = (dist >= 6) & (dist < 10)
    height = np.zeros(grid.shape, np.float32)
    height[(dist >= 14) & (np.mod(X + 40, 80) < 40)] = 18.0  # rows of 18 m buildings
    ground = height <= 0.5
    park = ground & ~road & ~sidewalk & (X > 40) & (Y > 40)
    canopy = np.zeros(grid.shape, bool)
    canopy[(X - tree[0]) ** 2 + (Y - tree[1]) ** 2 < 8**2] = True
    in_aoi = np.ones(grid.shape, bool)
    trees = {"x": np.array([tree[0]]), "y": np.array([tree[1]]), "h": np.array([12.0]), "r": np.array([8.0])}
    suns = design_day_positions(cfg, 40.81, -73.89)

    base_full = baseline_shade(grid, height, trees, suns, cfg)
    hours = cfg["hours"]
    win = [h for h in hours if cfg["heatWindow"]["from"] <= h <= cfg["heatWindow"]["to"]]
    sw_cells = np.flatnonzero(sidewalk.reshape(-1)).astype(np.uint32)
    base_sw = base_full.reshape(len(hours), -1)[:, sw_cells]
    base_win = base_full[[hours.index(h) for h in win]]
    heat = heat_inputs(grid, ground, road, sidewalk, park | canopy, in_aoi, base_win, seed=1)

    # candidates: street sites on sidewalks, and park / home lot sites, some of them on pavement
    classes = [c["id"] for c in cfg["landClasses"]]
    rng = np.random.default_rng(3)
    sw_idx = rng.choice(len(sw_cells), 260, replace=False)
    sx, sy = X.reshape(-1)[sw_cells[sw_idx]], Y.reshape(-1)[sw_cells[sw_idx]]
    open_lot = ground & ~road & ~sidewalk & ~canopy
    lo = np.flatnonzero(open_lot.reshape(-1))
    lo = rng.choice(lo, 220, replace=False)
    lx, ly = X.reshape(-1)[lo], Y.reshape(-1)[lo]
    lcls = np.where(lx > 40, classes.index("park"), classes.index("home"))
    lot = (np.floor(lx / 20) * 100 + np.floor(ly / 20)).astype(np.int32) + 1000
    cand = {
        "x": np.concatenate([sx, lx]).astype(np.float32),
        "y": np.concatenate([sy, ly]).astype(np.float32),
        "cls": np.concatenate([np.full(len(sx), classes.index("street")), lcls]).astype(np.uint8),
        "size": rng.integers(0, 3, len(sx) + len(lx)).astype(np.uint8),
        "lot": np.concatenate([np.full(len(sx), -1), lot]).astype(np.int32),
    }
    cand["owner"] = np.where(cand["cls"] == classes.index("park"), 0, -1).astype(np.int32)
    # the south half of the lots is paved: those sites belong to the paved tier, park or home
    cand["paved"] = np.concatenate([np.zeros(len(sx), bool), ly < -20]).astype(np.uint8)
    n = len(cand["x"])
    comps = [c["id"] for c in cfg["priorityComponents"]]
    prox = np.zeros((n, len(comps)), np.uint8)
    te = comps.index("time_exposed")
    prox[:, te] = np.clip(255 - np.hypot(cand["x"] + 40, cand["y"] + 40) * 3, 0, 255)  # a "bus stop" at (-40,-40)
    cand["prox"] = prox
    cand["gain"] = shade_gain(grid, cand, base_full, sidewalk, ground, suns, cfg)
    cand["heat"] = heat_at(grid, heat, cand["x"], cand["y"])
    sw_near = ((np.hypot(X.reshape(-1)[sw_cells] + 40, Y.reshape(-1)[sw_cells] + 40) < 60).astype(np.uint8) << te).astype(np.uint8)

    v = cfg["dataVersion"]
    pp, dp = f"pipeline-data/{v}/{DID}/", f"data/{v}/{DID}/"
    meta = {
        "id": DID, "code": "Mini", "name": "Mini district", "short": "Mini", "neighborhoods": "",
        "origin": {"lon": -73.89, "lat": 40.81},
        "crs": "+proj=tmerc +lat_0=40.81 +lon_0=-73.89 +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m +no_defs",
        "grid2": grid.to_dict(), "grid10": grid.coarsen(5).to_dict(), "sun": suns,
        "stats": {
            "canopyPct": 100 * canopy.sum() / canopy.size, "cdCells": int(canopy.size),
            "cdAreaM2": canopy.size * 4.0, "sidewalkM2": len(sw_cells) * 4.0, "treesToday": 1,
            "candidates": n, "candidatesInDistrict": n, "parts": {},
        },
        "canopyGoal": {"pct": 30}, "boundary": [],
    }
    write_npz(store, pp + "grid.npz", ground=ground.astype(np.uint8), cd=in_aoi.astype(np.uint8),
              canopy=canopy.astype(np.uint8), sw_cells=sw_cells, sw_near=sw_near, base_sw=base_sw, base_win=base_win)
    write_npz(store, pp + "heat.npz", **heat)
    write_npz(store, pp + "candidates.npz", **cand)
    write_json(store, pp + "owners.json", ["NYC DEPARTMENT OF PARKS AND RECREATION"])
    write_json(store, pp + "meta.json", meta)
    write_json(store, dp + "meta.json", meta)
    write_array(store, dp + "shade_base.u8", base_sw)
    return {"grid": grid, "meta": meta, "sw_cells": sw_cells, "base_full": base_full, "height": height,
            "trees": trees, "suns": suns}


def add_then(store: LocalStore, cfg: dict, info: dict) -> dict:
    """Give the mini district its shade for today's trees in the horizon year, as the district
    build does (scripts/build_app_data.py write_then), for a config with baseline.model on. Its
    one tree stands in the park."""
    b = baseline_mod.active(cfg)
    classes = [c["id"] for c in cfg["landClasses"]]
    cls = np.full(len(info["trees"]["x"]), classes.index("park"), np.uint8)
    then, rows = baseline_map.crowns_then(info["grid"], info["trees"], cls, classes, b, DID)
    full = baseline_shade(info["grid"], info["height"], then, info["suns"], cfg)
    hours = cfg["hours"]
    win = [hours.index(h) for h in hours if cfg["heatWindow"]["from"] <= h <= cfg["heatWindow"]["to"]]
    write_npz(store, baseline_map.key(cfg, DID), base_sw=full.reshape(len(hours), -1)[:, info["sw_cells"]],
              base_win=full[win], signature=np.str_(baseline_map.signature(cfg, b, DID)))
    return {"trees": then, "rows": rows, "full": full}


@pytest.fixture()
def cfg():
    """The config with the fixed rules (one 27 ft crown, every tree alive, today's trees as
    they are), which most tests reason from. The growth model, on in config/app.json since r10,
    and the model for today's trees, on since r14, are turned on by the tests about them
    (growth.with_model, baseline.with_model)."""
    c = load_config()
    return {**c, "growth": {**c.get("growth", {}), "model": "fixed"}, "baseline": {**c.get("baseline", {}), "model": "fixed"},
            "cost": {**c.get("cost", {}), "model": "off"}}


def with_goal(cfg: dict, pct: float) -> dict:
    """The config with every district's canopy goal set to pct."""
    return {**cfg, "districts": [{**d, "canopyGoal": {**d["canopyGoal"], "pct": pct}} for d in cfg["districts"]]}


def keep_candidates(dd, keep: np.ndarray):
    """A copy of the district with only some candidate sites."""
    return dataclasses.replace(dd, cand={k: v[keep] for k, v in dd.cand.items()}, extra={})


@pytest.fixture()
def mini(tmp_path, cfg):
    clear_cache()
    store = LocalStore(tmp_path / "store")
    info = make_mini(store, cfg)
    yield store, info
    clear_cache()


def scenario(**kw):
    base = {"district": DID, "strategies": dict(ALL_ON)}
    base.update(kw)
    return base
