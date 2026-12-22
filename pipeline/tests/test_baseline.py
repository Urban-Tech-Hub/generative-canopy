"""Today's trees in the horizon year (docs/app/todays-trees-model.md): the measured change in
config/baseline.json, the projection made from it, and what it does to a build."""

import pytest
from canopy_pipeline import baseline as B
from canopy_pipeline.config import load_config
from canopy_pipeline.district import load_district
from canopy_pipeline.run import run_all
from canopy_pipeline.select import parts

from .conftest import DID, add_then, scenario

ROW = {"acres": 100.0, "canopy2017": 20.0, "canopy2021": 22.0, "gained": 6.0, "gainedNew": 0.72, "lost": 4.0}


@pytest.fixture
def b(cfg):
    return B.active(B.with_model(cfg))


def setting(b, **changes):
    return {**b, **{k: {**b[k], **v} for k, v in changes.items()}}


def test_named_in_the_config_and_can_be_switched_off(cfg):
    assert B.model_name(load_config()) == "trend-2040-v1" and B.active(cfg) is None
    on = B.with_model(cfg)
    assert B.active(on)["model"] == B.load_baseline()["model"] == "trend-2040-v1"
    assert B.active(B.with_model(on, on=False)) is None
    with pytest.raises(B.BaselineError):
        B.active({**cfg, "baseline": {"model": "something-else"}})


def test_the_measured_areas_are_whole(cfg, b):
    """Every configured district is measured, by the tool's kinds of land, and each row adds up:
    canopy in 2021 is canopy in 2017, less what was lost, plus what was gained."""
    classes = {c["id"] for c in cfg["landClasses"]}
    assert b["measured"]["toYear"] - b["measured"]["fromYear"] == 4 and B.years_ahead(b) == 19
    assert b["horizonYear"] == 2040
    for d in cfg["districts"]:
        rows = b["measured"]["districts"][d["id"]]
        assert set(rows) <= classes and "street" in rows and "home" in rows
        for r in rows.values():
            assert r["canopy2017"] - r["lost"] + r["gained"] == pytest.approx(r["canopy2021"], abs=0.03)
            assert 0 <= r["lost"] <= r["canopy2017"] <= r["acres"] and 0 <= r["gained"] <= r["canopy2021"] <= r["acres"]
        p = B.project(b, d["id"])
        # canopy today, from the change raster, is the tool's own figure for the district
        assert 100 * p["today"] / p["acres"] == pytest.approx({"202": 10.0, "305": 18.6, "404": 15.3}[d["id"]], abs=0.06)
    with pytest.raises(B.BaselineError):
        B.project(b, "999")


def test_the_yearly_rates_reproduce_the_second_flight(cfg, b):
    """Losing the fitted share and gaining the fitted area each year, from the 2017 canopy,
    gives the 2021 canopy, and the canopy that was there in 2017 and still is."""
    rows = [ROW, *[r for d in b["measured"]["districts"].values() for r in d.values()]]
    for r in rows:
        rate, gain = B.yearly(r, 4)
        c, old = r["canopy2017"], r["canopy2017"]
        for _ in range(4):
            c, old = c * (1 - rate) + gain, old * (1 - rate)
        assert c == pytest.approx(r["canopy2017"] - r["lost"] + r["gained"], abs=1e-9)
        assert old == pytest.approx(r["canopy2017"] - r["lost"], abs=1e-9)
    assert B.yearly({**ROW, "lost": 0.0}, 4) == (0.0, 1.5)
    assert B.yearly({**ROW, "canopy2017": 0.0, "lost": 0.0}, 4) == (0.0, 1.5)


def test_carrying_canopy_forward(b):
    all_gain = setting(b, gain={"planted": "share", "plantedShare": 0.0})
    rate, gain = B.yearly(ROW, 4)
    # no years ahead, or the hold method: today's canopy
    assert B.carry(ROW, b, years=0) == B.carry(ROW, b, method="hold") == 22.0
    # the trend heads for the canopy where yearly loss and gain balance, and never passes it
    level = gain / rate
    steps = [B.carry(ROW, all_gain, years=n, method="trend") for n in (1, 5, 19, 100, 1000)]
    assert steps == sorted(steps) and 22.0 < steps[0] and steps[-1] == pytest.approx(level, rel=1e-6)
    assert B.carry(ROW, all_gain, years=4, method="trend") == pytest.approx(22.0 * (1 - rate) ** 4 + gain * (1 - (1 - rate) ** 4) / rate)
    # the straight line: the net change per year, unchanged
    assert B.carry(ROW, all_gain, years=19, method="line") == pytest.approx(22.0 + 19 * (6.0 - 4.0) / 4)
    assert B.carry(ROW, all_gain, method="line") > B.carry(ROW, all_gain, method="trend")
    # leaving out the gain from trees new since the first flight (12% of this row's) lowers both
    for method in ("trend", "line"):
        assert B.carry(ROW, b, method=method) < B.carry(ROW, all_gain, method=method)
    assert B.carry(ROW, b, years=19, method="line") == pytest.approx(22.0 + 19 * (0.88 * 6.0 - 4.0) / 4)
    # halving the loss leaves more canopy; canopy stays within the land and above nothing
    assert B.carry(ROW, b, loss_factor=0.5) > B.carry(ROW, b)
    assert B.carry({**ROW, "gained": 0.5, "lost": 19.0}, b, method="line") == 0.0
    assert B.carry({**ROW, "acres": 23.0}, all_gain, method="line") == 23.0
    with pytest.raises(B.BaselineError):
        B.carry(ROW, b, method="guess")
    with pytest.raises(B.BaselineError):
        B.years_ahead({**b, "horizonYear": 2020})


def test_trees_new_since_the_first_flight_are_left_out_as_measured(cfg, b):
    """Each kind of land leaves out its own measured share of gain: the gain on patches of
    canopy that hold none of the first flight's."""
    assert b["gain"]["planted"] == "measured"
    assert B.planted_share(ROW, b) == pytest.approx(0.12)
    assert B.planted_share({**ROW, "gainedNew": 3.0}, b) == pytest.approx(0.5)
    assert B.planted_share({**ROW, "gained": 0.0, "gainedNew": 0.0}, b) == 0.0
    flat = setting(b, gain={"planted": "share", "plantedShare": 0.3})
    assert B.planted_share(ROW, flat) == 0.3
    assert B.carry({**ROW, "gainedNew": 3.0}, b) < B.carry(ROW, b) < B.carry({**ROW, "gainedNew": 0.0}, b)
    with pytest.raises(B.BaselineError, match="baseline_inputs"):
        B.planted_share({k: v for k, v in ROW.items() if k != "gainedNew"}, b)
    with pytest.raises(B.BaselineError):
        B.planted_share(ROW, setting(b, gain={"planted": "guess"}))
    for d in cfg["districts"]:
        rows = b["measured"]["districts"][d["id"]]
        for r in rows.values():
            assert 0 <= r["gainedNew"] <= r["gained"]
        gained = sum(r["gained"] for r in rows.values())
        share = sum(r["gainedNew"] for r in rows.values()) / gained
        assert share == pytest.approx({"202": 0.14, "305": 0.09, "404": 0.12}[d["id"]], abs=0.006)
        assert B._district_planted_share(b, d["id"]) == pytest.approx(share)


def test_the_published_rates_comparison_is_on_the_tools_own_canopy(b):
    assert B.published_block(b, 10.0, None) is None and B.published_block(b, 10.0, {"byClass": []}) is None
    then = {"published": {"trunkCmPerYear": 0.7, "trees": 9, "rows": [
        {"deathsPerYear": 0.03, "factor": 0.9}, {"deathsPerYear": 0.01, "factor": 1.25}]}}
    out = B.published_block(b, 10.0, then)
    assert out == {"trunkCmPerYear": 0.7, "cases": [{"deathsPerYear": 0.01, "pct": 12.5}, {"deathsPerYear": 0.03, "pct": 9.0}]}


def test_new_trees_count_on_ground_still_open(b):
    # today's canopy grows from 10% to 19% of the district: a tenth of today's open ground is gone
    assert B.open_ground_kept(b, 10.0, 19.0) == pytest.approx(0.9)
    assert B.open_ground_kept(b, 10.0, 10.0) == B.open_ground_kept(b, 10.0, 8.0) == 1.0
    assert B.open_ground_kept(setting(b, newTrees={"overlap": "none"}), 10.0, 19.0) == 1.0
    with pytest.raises(B.BaselineError):
        B.open_ground_kept(setting(b, newTrees={"overlap": "some"}), 10.0, 19.0)
    then = B.horizon_pct(b, DID, 10.0)
    assert then == pytest.approx(10.0 * B.change_factor(b, DID)) and then > 10.0
    assert B.canopy_pct(b, DID, 10.0, 0.0) == then
    assert B.canopy_pct(b, DID, 10.0, 3.0) == pytest.approx(then + 3.0 * (100 - then) / 90)


def test_a_build_with_the_model_on(mini, cfg):
    """Today's canopy is carried forward, new trees add a little less, and a setting with no
    trees shows today's trees in the horizon year. The trees planted do not change. (Shade and
    heat: test_baseline_map.py.)"""
    store, info = mini
    off = run_all(store, cfg, scenario(), mode="precompute")
    on_cfg = {**B.with_model(cfg), "resultsVersion": cfg["resultsVersion"] + "-baseline"}
    add_then(store, on_cfg, info)
    on = run_all(store, on_cfg, scenario(), mode="precompute")
    assert "baseline" not in off and off["engines"]["baseline"] == B.FIXED
    block, b = on["baseline"], B.active(on_cfg)
    today = off["canopy"]["todayPct"]
    assert on["engines"]["baseline"] == block["model"] == "trend-2040-v1" and block["year"] == 2040
    assert block["method"] == "trend" and block["measured"] == {"fromYear": 2017, "toYear": 2021}
    assert on["canopy"]["todayPct"] == block["todayPct"] == today
    assert block["pct"] == pytest.approx(B.horizon_pct(b, DID, today)) and block["changePts"] == pytest.approx(block["pct"] - today)
    kept = block["newTreesKept"]
    assert 0.9 < kept < 1.0
    new_off = off["canopy"]["afterPct"] - today
    assert on["canopy"]["afterPct"] == pytest.approx(block["pct"] + kept * new_off)
    assert on["canopy"]["addedM2"] == pytest.approx(kept * off["canopy"]["addedM2"])
    assert on["parts"]["todaysTreesPct"] == pytest.approx(block["pct"]) and "todaysTreesPct" not in off["parts"]
    for sid, p in on["parts"]["switches"].items():
        assert p["canopyPts"] == pytest.approx(kept * off["parts"]["switches"][sid]["canopyPts"])
    assert [c["id"] for c in block["byClass"]] == list(b["measured"]["districts"][DID])
    assert on["trees"] == off["trees"]
    none = run_all(store, on_cfg, scenario(strategies={}), mode="precompute")
    assert none["trees"]["new"] == 0 and none["canopy"]["afterPct"] == pytest.approx(block["pct"])
    dd = load_district(store, on_cfg, DID)
    assert parts(dd, on_cfg)["all"]["canopyPct"] == pytest.approx(on["canopy"]["allPct"])
