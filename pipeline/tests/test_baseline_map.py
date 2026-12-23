"""Today's trees on the map in the horizon year (canopy_pipeline.baseline_map): the crowns
grown along the published curves, or narrowed, to cover the area the model gives, and the shade
and heat that follow."""

import numpy as np
import pytest
from canopy_pipeline import baseline as B
from canopy_pipeline import baseline_map as M
from canopy_pipeline import growth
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
    # where the land gains canopy every trunk adds the same growth: no crown is scaled, and
    # the trees grow taller, up to the cap; a narrower crown keeps its height
    cap = b["map"]["heightCapM"]
    assert by[grows]["trunkCmPerYear"] > 0 and by[grows]["crownRatio"] == 1.0
    assert by[shrinks]["trunkCmPerYear"] is None and by[shrinks]["crownRatio"] < 1
    assert (then["h"][g] >= trees["h"][g]).all() and (then["h"][g] > trees["h"][g]).any()
    assert (then["h"][g] <= np.maximum(trees["h"][g], cap) + 1e-9).all()
    assert (then["h"][s] == trees["h"][s]).all() and then["h"][-1] == 30.0
    assert (then["x"] == trees["x"]).all() and (trees["r"] <= 5).all()  # today's trees are left alone
    # with one ratio for all (results r14), a wider crown is taller by the same ratio
    scaled = B.active(B.with_model(on_cfg, map={"crowns": "scaled"}))
    then2, rows2 = M.crowns_then(GRID, trees, cls, classes, scaled, DID)
    ratio = {r["id"]: r for r in rows2}[grows]["crownRatio"]
    low = g & (trees["h"] * ratio <= cap)
    assert ratio > 1 and then2["h"][low] == pytest.approx(trees["h"][low] * ratio)
    assert then2["r"][g] == pytest.approx(np.clip(trees["r"][g] * ratio, 0.8, 16))
    with pytest.raises(B.BaselineError):
        M.crowns_then(GRID, trees, cls, classes, {**b, "map": {**b["map"], "crowns": "guess"}}, DID)


def test_a_young_tree_gains_more_than_an_old_one():
    """Grown along the published curves, the same trunk growth widens a small crown by a
    larger share than a wide one, and a tree at the end of its curve gains nothing."""
    g = growth.load_growth()
    curves = M.class_curves(g)
    ids = growth.class_ids(g)
    assert len(curves) == len(ids)
    for d, crown, height in curves:
        assert (np.diff(d) > 0).all() and (np.diff(crown) >= 0).all() and (np.diff(height) >= 0).all()
    k = ids.index("medium")
    top = curves[k][1][-1] / 2
    r = np.array([1.5, 3.0, 6.0, top])
    r2, h2 = M.grow_by_trunk(r, np.full(4, 8.0), np.full(4, k), curves, 0.7 * 19)
    gain = r2 / r
    assert gain[0] > gain[1] > gain[2] > gain[3] == 1.0
    assert (h2[:3] > 8.0).all() and h2[3] == 8.0
    same, _ = M.grow_by_trunk(r, np.full(4, 8.0), np.full(4, k), curves, 0.0)
    assert (same == r).all()
    # every tree takes a class whose curve reaches its crown, and keeps it between builds
    rng = np.random.default_rng(4)
    x, y = rng.uniform(0, 400, 500), rng.uniform(0, 400, 500)
    radii = rng.uniform(0.8, 12, 500)
    cls = M.tree_classes(g, "202", x, y, radii, curves)
    tops = np.array([c[1][-1] for c in curves])
    fits = 2 * radii <= tops.max()
    assert (2 * radii[fits] <= tops[cls[fits]]).all() and (cls[~fits] == np.argmax(tops)).all()
    assert len(set(cls.tolist())) == len(ids)
    assert (M.tree_classes(g, "202", x, y, radii) == cls).all()
    # the trunk growth that covers the area asked for
    grid_r = rng.uniform(1.5, 4, 500)
    now = M.covered_cells(GRID, x, y, grid_r)
    gcls = M.tree_classes(g, "202", x, y, grid_r, curves)
    cm = M.trunk_growth(GRID, x, y, grid_r, gcls, curves, 1.4, 0.8, 16)
    grown = np.clip(M.grow_by_trunk(grid_r, np.zeros(500), gcls, curves, cm)[0], 0.8, 16)
    assert 0 < cm < M.TRUNK_MAX_CM and M.covered_cells(GRID, x, y, grown) == pytest.approx(1.4 * now, rel=0.02)
    assert M.trunk_growth(GRID, x, y, grid_r, gcls, curves, 1.0, 0.8, 16) == 0.0
    assert M.trunk_growth(GRID, x, y, grid_r, gcls, curves, 50.0, 0.8, 16) == M.TRUNK_MAX_CM


def test_what_published_rates_would_give(cfg, on_cfg):
    """The comparison beside the model's figure: more trees dying leaves less canopy, trees
    are only replaced on the land named, and no deaths leaves every tree to grow."""
    b = B.active(on_cfg)
    classes = [c["id"] for c in cfg["landClasses"]]
    rng = np.random.default_rng(3)
    n = 600
    trees = {"x": rng.uniform(20, 380, n), "y": rng.uniform(20, 380, n), "r": rng.uniform(1.5, 5, n)}
    cls = np.where(np.arange(n) % 2 == 0, classes.index("street"), classes.index("home")).astype(np.uint8)
    out = M.published_factors(GRID, trees, cls, classes, b, DID)
    rows = out["rows"]
    assert out["trunkCmPerYear"] == 0.7 and out["trees"] == n
    assert [r["deathsPerYear"] for r in rows] == b["published"]["deathsPerYear"]
    assert rows[0]["factor"] > rows[1]["factor"] > rows[2]["factor"]
    for r in rows:
        dead = 1 - (1 - r["deathsPerYear"]) ** 19
        assert r["treesLost"] == pytest.approx(n * dead, rel=0.2)
        assert 0 < r["treesReplaced"] < r["treesLost"] * 0.62  # about half the trees stand on the street
    none = {**b, "published": {**b["published"], "deathsPerYear": [0.0], "replacedOn": []}}
    grow_only = M.published_factors(GRID, trees, cls, classes, none, DID)["rows"][0]
    assert grow_only["treesLost"] == 0 and grow_only["factor"] > rows[0]["factor"]
    nowhere = {**b, "published": {**b["published"], "replacedOn": []}}
    assert M.published_factors(GRID, trees, cls, classes, nowhere, DID)["rows"][1]["factor"] < rows[1]["factor"]
    half = M.published_factors(GRID, trees, cls, classes, b, DID, inside=np.arange(n) < n // 2)
    assert half["trees"] == n // 2
    assert M.published_factors(GRID, trees, cls, classes, b, DID)["rows"] == rows  # the same every time


def test_the_stored_shade_must_match_the_settings(mini, cfg, on_cfg):
    store, info = mini
    dd = load_district(store, cfg, DID)
    assert M.then_base(store, cfg, dd) is None  # the model is off
    with pytest.raises(B.BaselineError, match="--todays-trees"):
        M.then_base(store, on_cfg, dd)
    add_then(store, on_cfg, info)
    sw, win = M.then_base(store, on_cfg, dd)
    assert sw.shape == dd.base_sw.shape and win.shape == dd.base_win.shape
    mine = M.signature(on_cfg, B.active(on_cfg), DID)
    for change in ({"gain": {"planted": "share"}}, {"map": {"crowns": "scaled"}}):
        other = B.with_model(on_cfg, **change)
        assert M.signature(other, B.active(other), DID) != mine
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
