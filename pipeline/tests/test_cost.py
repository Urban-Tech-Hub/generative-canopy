"""The cost model (docs/app/cost-model.md): its prices in config/costs.json, the year-by-year
history it puts them on, and what it adds to a build."""

import numpy as np
import pytest
from canopy_pipeline import cost as K
from canopy_pipeline import growth as G
from canopy_pipeline.config import load_config
from canopy_pipeline.run import run_all

from .conftest import ALL_ON, scenario

ONE_YEAR = {"planting": {"firstYear": 2030, "lastYear": 2030}}


def on(cfg, growth=None, **cost_changes):
    """The config with the growth model as decided (plus `growth` changes) and the cost model on."""
    return {**K.with_model(G.with_model(cfg, **(growth or {})), **cost_changes), "resultsVersion": cfg["resultsVersion"] + "-cost"}


def only(*ids):
    return {s: int(s in ids) for s in ALL_ON}


def test_the_settings_file_is_consistent(cfg):
    k = K.load_costs()
    cats = {c["id"] for c in cfg["whoPlants"]}
    assert set(k["planting"]["kindOf"]) == cats == set(k["whoPays"]) - {"_about"}
    assert set(k["planting"]["kindOf"].values()) == set(k["planting"]["kinds"])
    assert set(k["care"]["privateKinds"]) <= set(k["planting"]["kinds"])
    priced = [*k["planting"]["kinds"].values(), k["pavement"], k["care"]["public"], k["care"]["private"]]
    for p in priced:
        assert 0 < p["low"] <= p["mid"] <= p["high"]
    for kind in k["planting"]["kinds"].values():
        assert kind["basis"] and kind["standing"] in ("official", "reported", "indirect")
    assert k["pavement"]["placeholder"] is True


def test_the_model_is_on_in_the_config_and_can_be_turned_off(cfg):
    assert K.active(load_config())["model"] == "cost-2040-v1"
    assert K.active(cfg) is None  # the test config has it off
    assert K.active(K.with_model(K.with_model(cfg), on=False)) is None
    with pytest.raises(K.CostError):
        K.active({**cfg, "cost": {"model": "no-such-model"}})


def test_the_settings_as_decided():
    k = K.load_costs()
    assert k["baseYear"] == 2025 and k["escalation"]["ratePerYear"] == 0.03
    assert k["scope"]["replacing"] is True and k["scope"]["care"] is True
    assert k["planting"]["kinds"]["street"]["mid"] == 3110
    assert k["care"]["public"]["freeYears"] == k["care"]["public"]["guaranteeYears"] == 2


@pytest.mark.parametrize("site", ["street", "yard", "paved"])
@pytest.mark.parametrize("mode", ["none", "next_year"])
def test_the_schedule_is_the_growth_models_history(cfg, site, mode):
    g = G.active(G.with_model(cfg, replacement={"mode": mode}))
    share = G.planted_share(g, site)
    for planted in (2027, 2034, 2040):
        s = K.site_schedule(g, site, planted, guarantee_years=2, free_years=2)
        years = 2040 - planted
        assert all(len(v) == years + 1 for v in s.values())
        assert s["first"][0] == share and s["first"][1:].sum() == 0
        # every replacement the growth model counts is either paid for or owed by the contractor
        assert (s["paid"] + s["free"]).sum() == pytest.approx(G.replantings(g, site, planted))
        # with no years free, the trees needing care at the start of the last year are the trees
        # standing a year before the horizon
        if years:
            all_care = K.site_schedule(g, site, planted)["care"]
            before, _empty = G.standing({**g, "horizonYear": 2039}, site, planted) if years > 1 else ([(0, share)], 0)
            assert all_care[-1] == pytest.approx(sum(p for _a, p in before))
            assert s["care"][1:3].sum() < all_care[1:3].sum()  # the first two years are the contractor's
        assert K.site_schedule(g, site, planted)["free"].sum() == 0  # no guarantee, nothing free


def test_a_tree_that_cannot_die_costs_its_planting_and_its_care(cfg):
    immortal = {"early": 0.0, "later": 0.0, "basis": "test"}
    g = G.active(G.with_model(cfg, survival={"cases": {"low": immortal, "central": immortal, "high": immortal}}))
    s = K.site_schedule(g, "street", 2030, guarantee_years=2, free_years=2)
    assert s["paid"].sum() == s["free"].sum() == 0
    assert s["care"].tolist() == [0, 0, 0, 1, 1, 1, 1, 1, 1, 1, 1]  # 2033 to 2040


def test_a_build_with_the_model(mini, cfg):
    store, _ = mini
    off = run_all(store, G.with_model(cfg), scenario(), mode="precompute")
    assert "cost" not in off
    summ = run_all(store, on(cfg), scenario(), mode="precompute")
    c = summ["cost"]
    n = summ["trees"]["new"]
    assert c["model"] == "cost-2040-v1" and c["baseYear"] == 2025 and (c["fromYear"], c["toYear"]) == (2027, 2040)
    assert 0 < c["total"]["low"] < c["total"]["mid"] < c["total"]["high"]
    for lv in K.LEVELS:
        assert c["total"][lv] == pytest.approx(sum(p[lv] for p in c["parts"].values()))
        assert c["total"][lv] == pytest.approx(sum(r[lv] for r in c["byLand"]))
        assert c["total"][lv] == pytest.approx(sum(r[lv] for r in c["byGroup"]))
    assert sum(r["trees"] for r in c["byLand"]) == n
    assert {r["id"]: r["trees"] for r in c["byLand"]} == {r["id"]: r["trees"] for r in summ["whoPlants"] if r["trees"]}
    assert all(r["whoPays"] for r in c["byLand"])
    assert c["pavedTrees"] == summ["trees"]["byTier"]["paved"] == sum(r["pavedTrees"] for r in c["byLand"])
    assert (c["parts"]["pavement"]["mid"] > 0) == (c["pavedTrees"] > 0) and c["pavementPlaceholder"] is True
    assert c["replantingsPaid"] + c["replantingsFree"] == pytest.approx(summ["growth"]["expectedReplantings"], rel=1e-5)
    assert 0 <= c["publicShare"] <= 1
    # more than the trees at the lowest price, less than the dearest tree replaced every year
    assert n * 1400 < c["total"]["mid"] < n * (3700 + 12500) * 14

    # nothing switched on: no trees, no cost
    assert "cost" not in run_all(store, on(cfg), scenario(strategies=only()), mode="precompute")


def test_street_trees_alone_at_todays_prices(mini, cfg):
    """One kind of land, one planting year, no deaths, no price rise: the cost is the trees at
    the street price plus ten years less the contractor's two of care."""
    store, _ = mini
    immortal = {"early": 0.0, "later": 0.0, "basis": "test"}
    types = [{k: v for k, v in t.items() if k not in ("earlyRate", "laterRate")} for t in G.load_growth()["siteTypes"]]
    growth = {**ONE_YEAR, "survival": {"cases": {"low": immortal, "central": immortal, "high": immortal}}, "siteTypes": types}
    flat = on(cfg, growth=growth, escalation={"ratePerYear": 0})
    summ = run_all(store, flat, scenario(strategies=only("street")), mode="precompute")
    n, c = summ["trees"]["new"], summ["cost"]
    k = K.load_costs()
    assert n > 0 and c["publicShare"] == 1 and [r["id"] for r in c["byLand"]] == ["streets"]
    for lv in K.LEVELS:
        assert c["parts"]["planting"][lv] == pytest.approx(n * k["planting"]["kinds"]["street"][lv])
        assert c["parts"]["care"][lv] == pytest.approx(n * 8 * k["care"]["public"][lv])
        assert c["parts"]["replacing"][lv] == c["parts"]["pavement"][lv] == 0
    # the same trees with prices rising 3% a year, planted five years after the base year
    rising = {**on(cfg, growth=growth), "resultsVersion": "rise"}
    risen = run_all(store, rising, scenario(strategies=only("street")), mode="precompute")["cost"]
    assert risen["parts"]["planting"]["mid"] == pytest.approx(n * 3110 * 1.03**5)


def test_scope_switches_leave_parts_out(mini, cfg):
    store, _ = mini
    full = run_all(store, on(cfg), scenario(), mode="precompute")["cost"]
    bare = run_all(store, {**on(cfg, scope={"replacing": False, "care": False}), "resultsVersion": "bare"}, scenario(), mode="precompute")["cost"]
    assert bare["parts"]["replacing"]["mid"] == bare["parts"]["care"]["mid"] == 0
    assert bare["parts"]["planting"] == full["parts"]["planting"] and bare["total"]["mid"] < full["total"]["mid"]
    assert np.isclose(bare["total"]["mid"], bare["parts"]["planting"]["mid"] + bare["parts"]["pavement"]["mid"])
