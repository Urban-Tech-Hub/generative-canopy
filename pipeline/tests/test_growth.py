"""The growth and survival model (docs/app/growth-model.md): its inputs in config/growth.json,
the curves and survival it computes from them, and what it does to a build."""

import dataclasses
import itertools
import math

import numpy as np
import pytest
from canopy_pipeline import growth as G
from canopy_pipeline.config import land_class_ids, load_config
from canopy_pipeline.district import load_district
from canopy_pipeline.placement import place_district
from canopy_pipeline.placement.common import canopy_added
from canopy_pipeline.run import rkey, run_all
from canopy_pipeline.scenario import all_combinations
from canopy_pipeline.select import new_canopy_cells, parts, select_sites
from canopy_pipeline.shade.geometry import (
    Sun,
    crown_fractions,
    disc_fractions,
    expected_log_transmittance,
    tree_log_transmittance,
)
from canopy_pipeline.store import read_json

from .conftest import ALL_ON, DID, scenario

FT = 0.3048


# The plain case most tests reason from: fitted growth, one planting year, no replacement. The
# settings as decided (config/growth.json) have their own tests below.
PLAIN = {"growth": {"curve": "fitted"}, "planting": {"firstYear": 2030, "lastYear": 2030}, "replacement": {"mode": "none"}}


def plain(cfg, **changes):
    """The config with the model on in the plain case, then `changes` to settings blocks."""
    return G.with_model(cfg, **{k: {**PLAIN.get(k, {}), **v} for k, v in {**PLAIN, **changes}.items()})


@pytest.fixture()
def g(cfg):
    return G.active(plain(cfg))


def only(*ids):
    return {k: int(k in ids) for k in ALL_ON}


def reference_species(g):
    return [code for c in g["sizeClasses"] for code in c["species"]]


# --- the inputs ---------------------------------------------------------------------------------
def test_the_settings_file_is_consistent(cfg, g):
    species = g["equations"]["species"]
    assert all(code in species for code in reference_species(g))
    types, classes = G.site_type_ids(g), G.class_ids(g)
    rule = g["siteTypeOf"]
    assert set(rule["byLandClass"]) == set(land_class_ids(cfg))  # every land class has a site type
    assert all(t in types for t in [*rule["byLandClass"].values(), rule["paved"]])
    assert g["classMix"]["classes"] == classes
    for d in cfg["districts"]:
        assert abs(G.class_mix(g, d["id"]).sum() - 1) < 1e-9 and d["id"] in g["classMix"]["byDistrict"]
    assert all(r["class"] in classes for r in g["speciesClass"]["rules"])
    assert g["survival"]["case"] in g["survival"]["cases"] and g["growth"]["curve"] in ("fitted", "observed")
    assert g["horizonYear"] == 2040  # one year, decided Dec 15, 2026
    assert all("basis" in s for s in g["siteTypes"]) and all("basis" in c for c in g["survival"]["cases"].values())


def test_the_model_is_on_in_the_config_and_can_be_turned_off(cfg, g):
    shipped_config = load_config()  # on since results r10; the cfg fixture turns it off
    assert G.model_name(shipped_config) == g["model"] == G.active(shipped_config)["model"]
    assert G.model_name(cfg) == G.FIXED and G.active(cfg) is None
    on = G.with_model(cfg)
    assert G.active(on)["model"] == g["model"] == G.model_name(on)
    assert G.active(G.with_model(on, on=False)) is None
    shipped = G.load_growth()
    early = G.active(G.with_model(cfg, planting={"firstYear": 2026}))
    assert early["planting"] == {**shipped["planting"], "firstYear": 2026} and shipped["planting"]["firstYear"] != 2026
    with pytest.raises(G.GrowthError):
        G.active({**cfg, "growth": {"model": "no-such-model"}})


def test_the_settings_as_decided(cfg):
    """The owner's three decisions of Dec 21, 2026 (docs/app/growth-model.md)."""
    g = G.active(G.with_model(cfg))
    assert g["growth"]["curve"] == "observed"
    assert (g["planting"]["firstYear"], g["planting"]["lastYear"]) == (2027, 2034)
    assert g["replacement"]["mode"] == "next_year"
    assert G.planting_years(g) == list(range(2027, 2035))
    assert G.crown_table(g)[0]["ages"] == list(range(6, 14))  # 6 to 13 years old in 2040


# --- growth -------------------------------------------------------------------------------------
def rounding(eq: dict, x: float) -> float:
    """How far a published value may lie from ours: the archive prints values to two decimals
    and coefficients to five, which matters for x cubed at large x."""
    if eq["form"] in ("lin", "quad", "cub", "quart"):
        return 0.006 + sum(0.5e-5 * abs(x) ** k for k in range(len(eq["coef"])))
    return 0.006 + 0.001 * abs(G.evaluate(eq, x))


def test_equations_reproduce_the_published_ranges(g):
    """The archive gives, for each equation, its value at the two ends of the range it may be
    used on (Apps min, Apps max). Evaluating the stored coefficients gives the same numbers for
    every species of the region, which checks both the copy and the reading of each form."""
    known = {("TICO", "crownFromDbh", 0)}  # published 0.61 m at 2.7 cm; the coefficients give 0.02
    checked, off = 0, set()
    for code, sp in g["equations"]["species"].items():
        ages, dbhs = G.age_range(g, code), G.dbh_range(g, code)
        for part, xs in (("dbhFromAge", ages), ("crownFromDbh", dbhs), ("heightFromDbh", dbhs)):
            for end, (x, published) in enumerate(zip(xs, sp[part]["apps"], strict=True)):
                x = max(x, 1e-9)  # the log forms are not defined at exactly 0
                checked += 1
                if abs(G.evaluate(sp[part], x) - published) > rounding(sp[part], x):
                    off.add((code, part, end))
    assert checked == 126 and off == known


def test_class_crowns_follow_the_plan(g):
    """docs/app/ufp-alignment-plan.md gives rounded crowns at 10, 14, 20 and 40 years. The
    recomputed curves agree to the foot for the three large and medium classes; the plan's
    fourth row is ginkgo alone."""
    plan = {"large_fast": (22, 26, 32, 48), "large_moderate": (19, 23, 28, 39), "medium": (16, 19, 23, 34)}
    for cid, want in plan.items():
        got = [G.class_size(g, cid, t, "fitted")[0] / FT for t in (10, 14, 20, 40)]
        assert all(abs(a - b) <= 0.6 for a, b in zip(got, want, strict=True)), (cid, got)
    ginkgo = [G.species_size(g, "GIBI", t, "fitted")[1] / FT for t in (10, 14, 20, 40)]
    assert all(abs(a - b) <= 0.6 for a, b in zip(ginkgo, (13, 16, 20, 31), strict=True))
    # larger classes are wider, and every class grows with age
    at10 = [G.class_size(g, c, 10)[0] for c in G.class_ids(g)]
    assert at10 == sorted(at10, reverse=True)
    for c in G.class_ids(g):
        sizes = [G.class_size(g, c, t) for t in range(15)]
        assert all(b[0] > a[0] and b[1] > a[1] for a, b in itertools.pairwise(sizes))


def test_curves_start_at_the_planting_size_and_stay_in_range(g):
    want = g["growth"]["plantingDbhCm"]
    horizon = g["horizonYear"]
    for code in reference_species(g):
        assert 0.5 < G.planting_offset(g, code) < 3.5  # the plan: 1 to 3 years
        assert abs(G.species_size(g, code, 0, "fitted")[0] - want) < 1e-6
        assert G.species_size(g, code, 0, "observed")[0] == want
        lo, hi = G.dbh_range(g, code)
        for years in range(horizon - 2026 + 1):  # every age a tree planted from 2026 on can have
            for curve in ("fitted", "observed"):
                dbh, crown, height = G.species_size(g, code, years, curve)
                assert lo <= dbh <= hi and crown > 0 and height > 1
        with pytest.raises(G.GrowthError):
            G.species_size(g, code, G.age_range(g, code)[1] + 1, "fitted")  # past the equation's ages
    with pytest.raises(G.GrowthError):
        G.species_size(g, "ZESE", 10, "no-such-curve")
    with pytest.raises(G.GrowthError):
        G.species_size(g, "NOPE", 10)


def test_observed_growth_is_slower_than_fitted(g):
    """The Queens curves imply 0.75 (crabapple) to 1.5 (cherry) cm of trunk a year over the
    first ten years; NYC street trees were measured at 0.7. So the observed curve gives a
    smaller crown for every class at every age."""
    for code in reference_species(g):
        rate = (G.species_size(g, code, 10, "fitted")[0] - g["growth"]["plantingDbhCm"]) / 10
        assert g["growth"]["observedDbhCmPerYear"] < rate < 1.6, (code, rate)
    for c in G.class_ids(g):
        for years in (5, 10, 14):
            assert G.class_size(g, c, years, "observed")[0] < G.class_size(g, c, years, "fitted")[0]
    table = G.crown_table(g)
    assert [r["id"] for r in table] == G.class_ids(g) and table[0]["ages"] == [10]
    assert abs(table[0]["crownDiameterM"][0] - G.class_size(g, "large_fast", 10)[0]) < 1e-12


# --- survival -----------------------------------------------------------------------------------
def test_survival_cases_match_their_sources(g):
    # NYC's record: 74% of street trees alive after 8 to 9 years (Lu et al. 2010)
    assert 0.70 < G.survival(g, 9, "street", "central") < G.survival(g, 8, "street", "central") < 0.75
    # the plan's table: alive at 14 years, about 78%, 65% and 43%
    for case, want in (("low", 0.78), ("central", 0.65), ("high", 0.43)):
        assert abs(G.survival(g, 14, "street", case) - want) < 0.01
    assert G.survival(g, 0) == 1.0
    early = g["survival"]["cases"]["central"]["early"]
    assert math.isclose(G.survival(g, 3), (1 - early) ** 3)
    # the build uses the case the settings name
    assert G.survival(g, 10) == G.survival(g, 10, "street", g["survival"]["case"])


def test_site_type_scales_mortality_not_survival(g):
    early, later = G.annual_mortality(g, "street")
    e2, l2 = G.annual_mortality(g, "street_commercial")
    assert math.isclose(e2, 1.56 * early) and math.isclose(l2, 1.56 * later)
    order = ["street_house", "street", "street_multifamily", "street_industrial", "street_commercial", "vacant_public"]
    alive = [G.survival(g, 10, s) for s in order]
    assert alive == sorted(alive, reverse=True) and alive[0] > alive[-1] + 0.2
    # yards: Sacramento's 6.6% a year for five years, then the case's later rate; 15% never planted
    assert G.annual_mortality(g, "yard") == (0.066, later)
    assert G.annual_mortality(g, "yard", "high")[0] == pytest.approx(0.066 * 0.09 / 0.05)
    assert G.planted_share(g, "yard") == 0.85 and G.planted_share(g, "street") == 1.0
    who, empty = G.standing(g, "yard", 2030)
    assert who == [(10, pytest.approx(0.85 * G.survival(g, 10, "yard")))] and empty == pytest.approx(1 - who[0][1])


@pytest.mark.parametrize("site", ["street", "yard", "paved", "vacant_public"])
def test_replacement_conserves_trees(cfg, g, site):
    """With dead trees replaced the next year, a site holds a tree of some age or is in its one
    empty year: the chances add up to 1 (to the planted share), every year."""
    replaced = G.active(plain(cfg, replacement={"mode": "next_year"}))
    share = G.planted_share(g, site)
    for planted in (2027, 2030, 2039, 2040):
        who, empty = G.standing(replaced, site, planted)
        years = 2040 - planted
        assert sum(p for _a, p in who) + empty == pytest.approx(1.0)
        assert all(0 <= age <= years for age, _p in who)
        # the first tree is as likely to stand as with no replacement; the rest is younger trees
        first = dict(who).get(years, 0.0)
        none, _ = G.standing(g, site, planted)
        assert first == pytest.approx(none[0][1])
        if years >= 2:
            assert sum(p for _a, p in who) > none[0][1]
            # only the trees that died in the last year, and yards never planted, leave a site empty
            assert empty - (1 - share) < share * max(G.annual_mortality(g, site))
    with pytest.raises(G.GrowthError):
        G.standing(g, site, 2041)
    with pytest.raises(G.GrowthError):
        G.standing(G.active(plain(cfg, replacement={"mode": "sometimes"})), site, 2030)


@pytest.mark.parametrize("site", ["street", "yard", "paved", "vacant_public"])
def test_replacement_plantings_are_counted(cfg, g, site):
    """The replacement trees a site takes by 2040: none if dead trees are not replaced; none for
    a tree planted in 2039 or 2040, whose replacement would come after 2040; the first year's
    deaths for a tree planted in 2038; and one for every tree that ever died but the last year's."""
    replaced = G.active(plain(cfg, replacement={"mode": "next_year"}))
    share, (early, _later) = G.planted_share(g, site), G.annual_mortality(g, site)
    assert G.replantings(g, site, 2027) == 0.0
    assert G.replantings(replaced, site, 2040) == G.replantings(replaced, site, 2039) == 0.0
    assert G.replantings(replaced, site, 2038) == pytest.approx(share * early)
    counts = [G.replantings(replaced, site, year) for year in range(2038, 2026, -1)]
    assert counts == sorted(counts) and counts[-1] < 1.0
    for planted in (2027, 2031, 2036):
        # an independent count: follow the first tree and each replacement by the year it went in
        years = 2040 - planted
        starts = [share] + [0.0] * years  # trees in the ground from the end of year 0 (the first), 1, 2, ...
        for t in range(years):
            for age in range(years - t):
                # it dies at this age, in year t + age + 1, and its place is filled the year after
                if t + age + 2 <= years:
                    starts[t + age + 2] += starts[t] * (G.survival(g, age, site) - G.survival(g, age + 1, site))
        assert G.replantings(replaced, site, planted) == pytest.approx(sum(starts[1:]))


# --- which tree is which ------------------------------------------------------------------------
def test_assignment_is_fixed_by_position(mini, cfg, g):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    a = G.assign(dd, cfg, g)
    n = len(dd.cand["x"])
    assert len(a.cls) == len(a.year) == len(a.site) == n and a.class_from_mix and a.site_from_land_class
    assert (a.year == 2030).all()
    # classes follow the district's mix (480 sites: loosely)
    got = np.bincount(a.cls, minlength=4) / n
    assert np.abs(got - G.class_mix(g, DID)).max() < 0.08
    # site types: paved ground whatever the land class; otherwise by land class
    types, classes = G.site_type_ids(g), land_class_ids(cfg)
    paved = dd.cand["paved"].astype(bool)
    assert (a.site[paved] == types.index("paved")).all()
    assert (a.site[~paved & (dd.cand["cls"] == classes.index("street"))] == types.index("street")).all()
    assert (a.site[~paved & (dd.cand["cls"] == classes.index("home"))] == types.index("yard")).all()
    assert (a.site[~paved & (dd.cand["cls"] == classes.index("park"))] == types.index("public_grounds")).all()
    # a site keeps its class and year when the candidate list is rebuilt in another order
    order = np.random.default_rng(1).permutation(n)
    shuffled = dataclasses.replace(dd, cand={k: v[order] for k, v in dd.cand.items()}, extra={})
    spread = G.active(plain(cfg, planting={"firstYear": 2027, "lastYear": 2034}))
    b, c = G.assign(dd, cfg, spread), G.assign(shuffled, cfg, spread)
    assert (b.cls[order] == c.cls).all() and (b.year[order] == c.year).all() and (b.site[order] == c.site).all()
    assert set(np.unique(b.year)) == set(range(2027, 2035)) and (b.cls == a.cls).all()


def test_the_sites_file_can_name_class_and_site_type(mini, cfg, g):
    """Neither column exists yet. When the planting sites file carries them they reach the
    pipeline as candidate arrays and replace the stand-ins site by site."""
    store, _ = mini
    dd = load_district(store, cfg, DID)
    n = len(dd.cand["x"])
    given_class = np.full(n, G.NOT_GIVEN, np.uint8)
    given_class[:50] = 0
    types = G.site_type_ids(g)
    given_site = np.full(n, types.index("street_house"), np.uint8)
    named = dataclasses.replace(dd, cand={**dd.cand, "growth_class": given_class, "site_type": given_site}, extra={})
    a, b = G.assign(dd, cfg, g), G.assign(named, cfg, g)
    assert (b.cls[:50] == 0).all() and (b.cls[50:] == a.cls[50:]).all() and not b.class_from_mix
    assert (b.site == types.index("street_house")).all() and not b.site_from_land_class


# --- canopy -------------------------------------------------------------------------------------
def test_crown_shares_add_up_to_the_crown_area():
    for radius in (1.5, 2.3, 2.9, 3.3, 4.1, 7.5):
        _dr, _dc, share = disc_fractions(radius, 2.0)
        assert share.max() <= 1 and abs(share.sum() * 4 - math.pi * radius**2) < 0.03 * math.pi * radius**2
    sun = Sun(elevation=50, azimuth=220)
    _dr, _dc, share = crown_fractions(3.3, 8.0, sun, 2.0, 0.35)
    rz = (1 - 0.35) * 8.0 / 2
    assert abs(share.sum() * 4 - math.pi * 3.3 * math.hypot(3.3, rz * sun.cot)) < 0.03 * share.sum() * 4


def same_crown_no_deaths(cfg, g, monkeypatch, diameter: float, height: float):
    """The growth settings bent so that every tree has one crown and never dies."""
    monkeypatch.setattr(G, "class_size", lambda *_a, **_k: (diameter, height))
    immortal = {"early": 0.0, "later": 0.0}
    sites = [{k: v for k, v in s.items() if k not in ("plantedShare", "earlyRate")} for s in g["siteTypes"]]
    return G.with_model(cfg, survival={"cases": {"low": immortal, "central": immortal, "high": immortal}}, siteTypes=sites)


def test_expected_canopy_equals_the_fixed_rule_when_nothing_differs(mini, cfg, g, monkeypatch):
    """One crown and no deaths: the expected canopy is the fixed rule's, but for the cells at
    crown edges, which the fixed rule counts whole or not at all."""
    store, _ = mini
    dd = load_district(store, cfg, DID)
    size = next(s for s in cfg["treeSizes"] if s["id"] == "m")
    k = [s["id"] for s in cfg["treeSizes"]].index("m")
    dd = dataclasses.replace(dd, cand={**dd.cand, "size": np.full(len(dd.cand["x"]), k, np.uint8)}, extra={})
    idx = place_district(dd, cfg).idx
    same = same_crown_no_deaths(cfg, g, monkeypatch, size["crownDiameterM"], size["heightM"])
    fixed, expected = canopy_added(dd, cfg, idx), new_canopy_cells(dd, same, idx)
    assert fixed > 100 and abs(expected - fixed) < 0.04 * fixed
    assert new_canopy_cells(dd, cfg, idx) == fixed  # config as shipped: the fixed rule
    assert new_canopy_cells(dd, same, idx[:0]) == 0.0


def test_the_model_lowers_canopy_and_keeps_the_layout(mini, cfg, g):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    on = plain(cfg)
    fixed, model = select_sites(dd, cfg, ALL_ON), select_sites(dd, on, ALL_ON)
    assert (fixed.idx == model.idx).all()  # the same trees in the same places
    assert 0 < model.added_cells < fixed.added_cells
    assert dd.canopy_today_pct < model.canopy_after_pct < fixed.canopy_after_pct
    # each switch on its own adds less too, and a combination is still its switches together
    pf, pm = parts(dd, cfg), parts(dd, on)
    for sid in ALL_ON:
        assert pm["switches"][sid]["trees"] == pf["switches"][sid]["trees"]
        assert 0 < pm["switches"][sid]["canopyPts"] < pf["switches"][sid]["canopyPts"]
    alone = {sid: select_sites(dd, on, only(sid)) for sid in ALL_ON}
    for combo in all_combinations(on):
        sel = select_sites(dd, on, combo)
        assert len(sel.idx) == sum(len(alone[sid].idx) for sid in ALL_ON if combo[sid])
        assert sel.added_cells <= sum(alone[sid].added_cells for sid in ALL_ON if combo[sid]) + 1e-6
    # the three decided settings, and the mortality case, move the figure the way they should
    cells = {name: new_canopy_cells(dd, plain(cfg, **change), model.idx) for name, change in {
        "observed": {"growth": {"curve": "observed"}}, "replaced": {"replacement": {"mode": "next_year"}},
        "low": {"survival": {"case": "low"}}, "high": {"survival": {"case": "high"}},
        "early": {"planting": {"firstYear": 2026, "lastYear": 2026}},
    }.items()}
    assert cells["observed"] < model.added_cells < cells["replaced"]
    assert cells["high"] < model.added_cells < cells["low"]
    assert cells["early"] > model.added_cells  # four more years of growth outweigh four more of mortality
    # as decided: slower growth and a spread of ages lower it, replacement raises it; still under the fixed rule
    decided = select_sites(dd, G.with_model(cfg), ALL_ON)
    assert (decided.idx == fixed.idx).all() and 0 < decided.added_cells < fixed.added_cells
    assert decided.added_cells == pytest.approx(new_canopy_cells(dd, G.with_model(cfg), fixed.idx))


def test_stands_describe_every_tree_once(mini, cfg, g):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    idx = place_district(dd, cfg).idx
    replaced = G.active(plain(cfg, replacement={"mode": "next_year"}, planting={"firstYear": 2028, "lastYear": 2031}))
    for settings in (g, replaced):
        stands = G.stands(dd, cfg, settings, idx)
        assert sorted(np.concatenate([s.pos for s in stands]).tolist()) == list(range(len(idx)))
        for s in stands:
            assert 0 < sum(p for _r, _h, p in s.states) <= 1 + 1e-9 and 0 < s.alive <= s.occupied <= 1
            assert s.states[-1][0] == pytest.approx(s.crown_m / 2)  # the oldest tree is the one planted first
    t = G.per_tree(dd, cfg, g, idx)
    a = G.assign(dd, cfg, g)
    assert (t["cls"] == a.cls[idx]).all() and (t["site"] == a.site[idx]).all() and (t["alive"] == t["occupied"]).all()
    assert 3 < t["crownDiameterM"].min() and t["crownDiameterM"].max() < 8.2  # every class is under 27 ft in 2040


# --- shade and the build ------------------------------------------------------------------------
def test_expected_shade_of_certain_trees_is_the_plain_shade():
    """A tree sure to stand casts the shadow the fixed rule gives it, edges aside; a tree that
    stands half the time lets through the average of the two cases."""
    from canopy_pipeline.grid import Grid

    grid = Grid(0.0, 0.0, 2.0, 60, 60)
    xs, ys = np.array([31.0, 61.0, 90.0]), np.array([41.0, 61.0, 80.0])
    sun = Sun(elevation=45, azimuth=230)
    cells, logt = tree_log_transmittance(grid, xs, ys, np.full(3, 4.0), np.full(3, 12.0), sun, 0.8, 0.35)
    stands = [(np.arange(3), [(4.0, 12.0, 1.0)])]
    ecells, elogt = expected_log_transmittance(grid, xs, ys, stands, sun, 0.8, 0.35)
    plain, expected = (1 - np.exp(logt)).sum(), (1 - np.exp(elogt)).sum()
    assert abs(expected - plain) < 0.08 * plain and len(np.intersect1d(cells, ecells)) > 0.8 * len(cells)
    _c, half = expected_log_transmittance(grid, xs, ys, [(np.arange(3), [(4.0, 12.0, 0.5)])], sun, 0.8, 0.35)
    assert (1 - np.exp(half)).sum() == pytest.approx(expected / 2, rel=1e-6)  # the three shadows do not overlap
    # two trees that exclude each other on one site: their chances add inside the shared shadow
    _c, either = expected_log_transmittance(grid, xs[:1], ys[:1], [(np.arange(1), [(4.0, 12.0, 0.5), (4.0, 12.0, 0.5)])], sun, 0.8, 0.35)
    _c, sure = expected_log_transmittance(grid, xs[:1], ys[:1], [(np.arange(1), [(4.0, 12.0, 1.0)])], sun, 0.8, 0.35)
    assert np.allclose(either, sure, atol=1e-6)
    none = expected_log_transmittance(grid, xs, ys, [], sun, 0.8, 0.35)
    assert len(none[0]) == 0


def test_a_build_with_the_model(mini, cfg, g):
    """The whole pipeline with the model on: every step runs, the summary and the sites carry
    the growth columns, and canopy, shade and cooling are smaller than under the fixed rule."""
    store, _ = mini
    fixed = run_all(store, cfg, scenario(), mode="precompute")
    assert "growth" not in fixed and fixed["engines"]["growth"] == "fixed"
    assert "growth" not in read_json(store, rkey(fixed["hash"], "sites.json"))

    # a new resultsVersion, as a real switch needs: the two builds must not share a hash
    on = {**plain(cfg), "resultsVersion": cfg["resultsVersion"] + "-growth"}
    summ = run_all(store, on, scenario(), mode="precompute")
    assert summ["hash"] != fixed["hash"] and summ["engines"]["growth"] == g["model"]
    assert summ["trees"] == fixed["trees"]  # the same trees
    assert fixed["canopy"]["todayPct"] < summ["canopy"]["afterPct"] < fixed["canopy"]["afterPct"]
    assert 0 < summ["canopy"]["addedM2"] < fixed["canopy"]["addedM2"]
    assert summ["canopy"]["afterPct"] == pytest.approx(summ["canopy"]["allPct"])
    sh, fsh = summ["shade"], fixed["shade"]
    assert sh["windowToday"] == fsh["windowToday"] and sh["windowToday"] < sh["windowAfter"] < fsh["windowAfter"]
    assert all(t - 1e-9 <= a <= f + 1e-9 for t, a, f in zip(sh["todayByHour"], sh["afterByHour"], fsh["afterByHour"], strict=True))
    assert fixed["heat"]["meanChangeC"] < summ["heat"]["meanChangeC"] < 0  # cooler than today, less than before

    gb = summ["growth"]
    n = summ["trees"]["new"]
    assert gb["year"] == 2040 and gb["curve"] == "fitted" and gb["survivalCase"] == "central"
    assert gb["planting"] == {"firstYear": 2030, "lastYear": 2030} and gb["replacement"] == "none"
    assert gb["treesPlanted"] == n == sum(c["trees"] for c in gb["byClass"].values())
    assert 0.4 * n < gb["expectedAlive"] == gb["expectedStanding"] < 0.8 * n
    assert gb["classFrom"] == "district mix" and gb["siteTypeFrom"] == "land class"
    assert 4 < gb["meanCrownDiameterM"] < 7

    sites = read_json(store, rkey(summ["hash"], "sites.json"))
    cols = sites["growth"]
    assert sites["n"] == n and sites["sizes"] == [s["id"] for s in cfg["treeSizes"]]  # the old columns are untouched
    for k in ("cls", "siteType", "plantYear", "crownDm", "heightDm", "alivePct"):
        assert len(cols[k]) == n
    assert cols["classes"] == G.class_ids(g) and set(cols["plantYear"]) == {2030}
    assert 30 < min(cols["crownDm"]) and max(cols["crownDm"]) < 82 and 30 < min(cols["alivePct"]) <= max(cols["alivePct"]) < 80
    # nothing switched on is still the district today
    none = run_all(store, on, scenario(strategies=only()), mode="precompute")
    assert none["canopy"]["afterPct"] == none["canopy"]["todayPct"] and none["growth"]["treesPlanted"] == 0


def test_a_build_with_the_settings_as_decided(mini, cfg):
    """Slower growth, planting spread over 2027 to 2034, dead trees replaced the next year."""
    store, _ = mini
    fixed = run_all(store, cfg, scenario(), mode="precompute")
    on = {**G.with_model(cfg), "resultsVersion": cfg["resultsVersion"] + "-decided"}
    summ = run_all(store, on, scenario(), mode="precompute")
    assert summ["trees"] == fixed["trees"]
    assert fixed["canopy"]["todayPct"] < summ["canopy"]["afterPct"] < fixed["canopy"]["afterPct"]
    assert fixed["shade"]["windowToday"] < summ["shade"]["windowAfter"] < fixed["shade"]["windowAfter"]
    gb, n = summ["growth"], summ["trees"]["new"]
    assert gb["curve"] == "observed" and gb["replacement"] == "next_year"
    assert gb["planting"] == {"firstYear": 2027, "lastYear": 2034}
    # replacement: more sites hold a tree than first trees are alive, and nearly every site holds one
    assert 0.4 * n < gb["expectedAlive"] < gb["expectedStanding"] <= n and gb["expectedStanding"] > 0.85 * n
    # every site holding a tree that is not the first took at least one replacement planting
    assert gb["expectedStanding"] - gb["expectedAlive"] <= gb["expectedReplantings"] < n
    cols = read_json(store, rkey(summ["hash"], "sites.json"))["growth"]
    assert set(cols["plantYear"]) == set(range(2027, 2035))
    assert 25 < min(cols["crownDm"]) and max(cols["crownDm"]) < 60  # under 20 ft at the slower rate
