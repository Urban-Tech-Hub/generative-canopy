"""Today's trees on the map in the horizon year (canopy_pipeline.baseline_map): the crowns
made wider or narrower to cover the area the model gives, and the shade and heat that follow."""

import numpy as np
import pytest
from canopy_pipeline import baseline as B
from canopy_pipeline import baseline_map as M
from canopy_pipeline.district import clear_cache, load_district
from canopy_pipeline.grid import Grid
from canopy_pipeline.run import rkey, run_all, sidewalk_in_district
from canopy_pipeline.store import LocalStore, read_array

from .conftest import DID, add_then, make_mini, scenario

GRID = Grid(0.0, 0.0, 2.0, 200, 200)


@pytest.fixture
def on_cfg(cfg):
    return {**B.with_model(cfg), "resultsVersion": cfg["resultsVersion"] + "-baseline"}


def test_crowns_are_widened_to_cover_the_area_asked_for():
    rng = np.random.default_rng(1)
    x, y = rng.uniform(40, 360, 300), rng.uniform(40, 360, 300)
    r = rng.uniform(2, 6, 300)
    now = M.covered_cells(GRID, x, y, r)
    for factor in (0.7, 1.0, 1.3, 1.6):
        s = M.crown_scale(GRID, x, y, r, factor, 0.8, 16)
        assert M.covered_cells(GRID, x, y, np.clip(r * s, 0.8, 16)) == pytest.approx(factor * now, rel=0.02)
    # crowns that overlap have to widen by more than crowns that stand apart
    five = np.array([5.0, 5.0])
    apart = M.crown_scale(GRID, np.array([100.0, 300.0]), np.array([100.0, 300.0]), five, 2.0, 0.8, 16)
    touching = M.crown_scale(GRID, np.array([100.0, 110.0]), np.array([100.0, 100.0]), five, 2.0, 0.8, 16)
    assert apart == pytest.approx(2**0.5, abs=0.06) and touching > apart + 0.04
    assert M.crown_scale(GRID, x[:0], y[:0], r[:0], 1.5, 0.8, 16) == 1.0
    # a target out of reach of the widest crown drawn gives the widest
    assert M.crown_scale(GRID, np.array([100.0]), np.array([100.0]), np.array([15.0]), 3.0, 0.8, 16) > 1.06


def test_each_kind_of_land_gets_its_own_change(cfg, on_cfg):
    b = B.active(on_cfg)
    classes = [c["id"] for c in cfg["landClasses"]]
    factors = M.class_factors(b, DID)
    assert set(factors) == set(b["measured"]["districts"][DID])
    grows = max(factors, key=factors.get)
    shrinks = min(factors, key=factors.get)
    assert factors[grows] > 1 > factors[shrinks]
    rng = np.random.default_rng(2)
    n = 200
    trees = {"x": rng.uniform(40, 360, n), "y": rng.uniform(40, 360, n), "r": rng.uniform(2, 5, n),
             "h": np.concatenate([rng.uniform(6, 15, n - 1), [30.0]])}
    cls = np.where(np.arange(n) % 2 == 0, classes.index(grows), classes.index(shrinks)).astype(np.uint8)
    then, rows = M.crowns_then(GRID, trees, cls, classes, b, DID)
    by = {r["id"]: r for r in rows}
    assert set(by) == {grows, shrinks}
    for cid in (grows, shrinks):
        assert by[cid]["drawnFactor"] == pytest.approx(factors[cid], rel=0.03)
    g, s = cls == classes.index(grows), cls == classes.index(shrinks)
    assert (then["r"][g] > trees["r"][g]).all() and (then["r"][s] < trees["r"][s]).all()
    # taller with a wider crown, up to the cap; a narrower crown keeps its height
    cap = b["map"]["heightCapM"]
    low = g & (trees["h"] * by[grows]["crownRatio"] <= cap)
    assert then["h"][low] == pytest.approx(trees["h"][low] * by[grows]["crownRatio"])
    assert (then["h"][g] <= np.maximum(trees["h"][g], cap) + 1e-9).all()
    assert (then["h"][s] == trees["h"][s]).all() and then["h"][-1] == 30.0
    assert (then["x"] == trees["x"]).all() and (trees["r"] <= 5).all()  # today's trees are left alone


def test_the_stored_shade_must_match_the_settings(mini, cfg, on_cfg):
    store, info = mini
    dd = load_district(store, cfg, DID)
    assert M.then_base(store, cfg, dd) is None  # the model is off
    with pytest.raises(B.BaselineError, match="--todays-trees"):
        M.then_base(store, on_cfg, dd)
    add_then(store, on_cfg, info)
    sw, win = M.then_base(store, on_cfg, dd)
    assert sw.shape == dd.base_sw.shape and win.shape == dd.base_win.shape
    other = B.with_model(on_cfg, gain={"plantedShare": 0.0})
    assert M.signature(other, B.active(other), DID) != M.signature(on_cfg, B.active(on_cfg), DID)
    with pytest.raises(B.BaselineError, match="other settings"):
        M.then_base(store, other, dd)


def test_shade_and_heat_follow_todays_trees(tmp_path, cfg, on_cfg):
    """With the model on, the shade a setting starts from is that of today's trees in the
    horizon year, new trees are added to it, and the heat step sees both."""
    clear_cache()
    store = LocalStore(tmp_path / "store")
    info = make_mini(store, cfg, tree=(100.0, 80.0))  # a tree on open ground, not on a roof
    then = add_then(store, on_cfg, info)
    assert then["trees"]["r"][0] > info["trees"]["r"][0] and then["trees"]["h"][0] > info["trees"]["h"][0]
    dd = load_district(store, on_cfg, DID)
    inside = sidewalk_in_district(dd)
    win = [dd.hours.index(h) for h in dd.win_hours]
    then_sw = M.then_base(store, on_cfg, dd)[0].astype(np.float32) / 255
    assert then["full"].sum() > info["base_full"].sum()  # a bigger crown shades more ground

    off_none = run_all(store, cfg, scenario(strategies={}), mode="precompute")
    none = run_all(store, on_cfg, scenario(strategies={}), mode="precompute")
    assert none["trees"]["new"] == 0 and none["engines"]["shade"] != "baseline"
    assert none["shade"]["windowToday"] == off_none["shade"]["windowToday"]
    assert none["shade"]["windowAfter"] == pytest.approx(float(then_sw[win][:, inside].mean()))
    assert none["shade"]["windowAfter"] == none["shade"]["windowTodaysTrees"] >= none["shade"]["windowToday"]
    assert none["shade"]["afterByHour"] == none["shade"]["todaysTreesByHour"]
    # the bigger crown shades more ground, so it is cooler with no new tree at all
    assert off_none["heat"]["meanChangeC"] == 0.0 and none["heat"]["meanChangeC"] < 0
    assert "windowTodaysTrees" not in off_none["shade"]

    off = run_all(store, cfg, scenario(), mode="precompute")
    on = run_all(store, on_cfg, scenario(), mode="precompute")
    assert on["shade"]["windowTodaysTrees"] == none["shade"]["windowTodaysTrees"]
    assert on["shade"]["windowAfter"] > on["shade"]["windowTodaysTrees"]
    assert on["shade"]["windowAfter"] >= off["shade"]["windowAfter"]
    assert on["heat"]["meanChangeC"] < off["heat"]["meanChangeC"] < 0
    # the stored cells are the ones the new trees change, and each is the two shades combined
    pos = read_array(store, rkey(on["hash"], "shade_pos.u32"), np.uint32).astype(np.int64)
    pos_off = read_array(store, rkey(off["hash"], "shade_pos.u32"), np.uint32).astype(np.int64)
    assert (pos == pos_off).all() and len(pos)
    after = read_array(store, rkey(on["hash"], "shade_after.u8"), np.uint8).reshape(len(dd.hours), -1) / 255
    after_off = read_array(store, rkey(off["hash"], "shade_after.u8"), np.uint8).reshape(len(dd.hours), -1) / 255
    base = dd.base_sw.astype(np.float32) / 255
    new = 1 - (1 - after_off) / np.maximum(1 - base[:, pos], 1e-6)  # what the new trees alone shade
    ok = base[:, pos] < 0.9
    assert after[ok] == pytest.approx((1 - (1 - then_sw[:, pos]) * (1 - new))[ok], abs=0.02)
    clear_cache()
