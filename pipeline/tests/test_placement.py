"""The placement API (docs/app/placement-api.md). The first test is the contract: it runs
against every registered engine, so a new engine is tested as soon as it is registered."""

import dataclasses
import json

import numpy as np
import pytest
from canopy_pipeline.config import candidate_tiers
from canopy_pipeline.district import load_district
from canopy_pipeline.placement import (
    ENGINES,
    PlacementEngine,
    PlacementError,
    engine_name,
    get_engine,
    metrics,
    place_district,
    problems,
)
from canopy_pipeline.placement.common import eligible, spacing_m
from canopy_pipeline.run import read_status, run_all
from canopy_pipeline.scenario import all_combinations, normalize, scenario_hash
from canopy_pipeline.select import select_sites

from .conftest import ALL_ON, DID, scenario


def with_engine(cfg: dict, name: str) -> dict:
    return {**cfg, "engines": {**cfg["engines"], "placement": {"interactive": name, "precompute": name}}}


def fresh(dd):
    """The same district with nothing cached on it."""
    return dataclasses.replace(dd, extra={})


class Reversed(PlacementEngine):
    """The built-in layout handed back last tree first: a legal engine with an unusual order."""

    name = "test-reversed"

    def place(self, dd):
        return get_engine("switches-v1", self.cfg).place(dd)[::-1]


class Doubled(PlacementEngine):
    """Breaks rule 1: plants one site twice."""

    name = "test-doubled"

    def place(self, dd):
        idx = get_engine("switches-v1", self.cfg).place(dd)
        return np.concatenate([idx, idx[:1]])


@pytest.mark.parametrize("name", sorted(ENGINES))
def test_every_engine_keeps_the_contract(mini, cfg, name):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    idx = np.asarray(get_engine(name, cfg).place(dd))
    assert len(idx) > 0
    assert problems(dd, cfg, idx) == []
    # deterministic: the same district and config give the same layout
    assert (np.asarray(get_engine(name, cfg).place(fresh(dd))) == idx).all()
    # the pipeline accepts it, sorts it by land tier and adds its switches up
    ecfg = with_engine(cfg, name)
    placed = place_district(fresh(dd), ecfg)
    assert placed.engine == name and sorted(placed.idx) == sorted(idx) and (np.diff(placed.tier) >= 0).all()
    d2 = fresh(dd)
    alone = {sid: select_sites(d2, ecfg, {k: int(k == sid) for k in ALL_ON}) for sid in ALL_ON}
    for combo in all_combinations(ecfg):
        want = np.concatenate([alone[sid].idx for sid in ALL_ON if combo[sid]] or [np.zeros(0, np.int64)])
        assert (select_sites(d2, ecfg, combo).idx == want).all()


def test_check_names_each_broken_rule(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    good = place_district(dd, cfg).idx
    assert problems(dd, cfg, good) == []
    assert problems(dd, cfg, good.astype(np.float64)) != []  # not whole numbers
    assert "outside 0.." in problems(dd, cfg, np.array([len(dd.cand["x"])]))[0]
    assert "more than once" in problems(dd, cfg, np.concatenate([good, good[:2]]))[0]
    # outside the district line
    cd = dd.cd.copy()
    cd[:, : dd.grid.nx // 2] = False
    assert any("outside the district line" in p for p in problems(dataclasses.replace(dd, cd=cd, extra={}), cfg, good))
    # too close: a candidate the engine passed over because it crowds one it kept
    left_out = np.setdiff1d(np.flatnonzero(eligible(dd, cfg)), good)
    x, y, need = dd.cand["x"], dd.cand["y"], spacing_m(dd, cfg)
    crowding = [i for i in left_out
                if (np.hypot(x[good] - x[i], y[good] - y[i]) < np.maximum(need[good], need[i])).any()]
    assert crowding and any("too close" in p for p in problems(dd, cfg, np.append(good, crowding[0])))
    # a lot over its cap
    _lots, counts = np.unique(dd.cand["lot"][good][dd.cand["lot"][good] >= 0], return_counts=True)
    assert counts.max() > 1
    capped = {**cfg, "siting": {**cfg["siting"], "maxPerLot": {"home": 1, "park": 1}}}
    assert any("more trees than their cap" in p for p in problems(dd, capped, good))
    assert problems(dd, capped, place_district(fresh(dd), capped).idx) == []  # the engine keeps the cap
    # crowns that add no canopy
    shaded = dataclasses.replace(dd, canopy=np.ones_like(dd.canopy), extra={})
    assert any("under today's canopy" in p for p in problems(shaded, cfg, good))


def test_a_layout_that_breaks_a_rule_fails_the_build(mini, cfg, monkeypatch):
    store, _ = mini
    monkeypatch.setitem(ENGINES, Doubled.name, Doubled)
    bad = with_engine(cfg, Doubled.name)
    dd = load_district(store, cfg, DID)
    with pytest.raises(PlacementError, match="more than once"):
        place_district(dd, bad)
    with pytest.raises(PlacementError):
        run_all(store, bad, scenario(), mode="precompute")
    h = scenario_hash(normalize(scenario(), bad))
    assert read_status(store, h)["state"] == "failed"
    with pytest.raises(ValueError, match="unknown placement engine"):
        place_district(dd, with_engine(cfg, "no-such-engine"))


def test_the_engine_is_chosen_by_config_and_recorded(mini, cfg, monkeypatch):
    store, _ = mini
    assert engine_name(cfg) == engine_name(cfg, "interactive") == "switches-v1"
    assert engine_name({**cfg, "engines": {k: v for k, v in cfg["engines"].items() if k != "placement"}}) == "switches-v1"
    first = run_all(store, cfg, scenario(), mode="precompute")
    assert first["engines"]["select"] == "switches-v1" and first["timings"]["select"]["engine"] == "switches-v1"
    monkeypatch.setitem(ENGINES, Reversed.name, Reversed)
    other = run_all(store, with_engine(cfg, Reversed.name), scenario(), mode="precompute", force=True)
    assert other["engines"]["select"] == Reversed.name
    # the same trees in another order are the same result
    assert other["trees"] == first["trees"] and other["canopy"] == first["canopy"]
    # an engine's own settings come from config placement[name]
    assert get_engine(Reversed.name, {**cfg, "placement": {Reversed.name: {"k": 3}}}).params == {"k": 3}
    assert get_engine(Reversed.name, cfg).params == {}


def test_metrics_agree_with_the_pipeline(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    placed = place_district(dd, cfg)
    m = metrics(dd, cfg, placed.idx)
    everything = select_sites(dd, cfg, ALL_ON)
    assert m["trees"] == len(everything.idx) == sum(m["byTier"].values())
    assert m["canopyPct"] == pytest.approx(everything.canopy_after_pct)
    tier = candidate_tiers(cfg, dd.cand)[placed.idx]
    assert m["byTier"] == {t["id"]: int((tier == k).sum()) for k, t in enumerate(cfg["landTiers"])}
    assert 0 < m["usedShare"] <= 1 and m["shadeGain"] > 0 and 0 <= m["meanScore"] <= 1
    assert m["minSpacingM"] >= min(cfg["siting"]["spacingM"].values()) - 1e-3
    # the ranked engine picks better-scoring sites than the unranked floor
    floor = metrics(dd, cfg, get_engine("unranked-v0", cfg).place(dd))
    assert m["meanScore"] > floor["meanScore"]
    assert metrics(dd, cfg, placed.idx[:0])["trees"] == 0


def test_place_command_compares_engines(mini, cfg, monkeypatch, capsys, tmp_path):
    from canopy_pipeline.cli import main

    store, _ = mini
    monkeypatch.delenv("CANOPY_BUCKET", raising=False)
    monkeypatch.setenv("CANOPY_DATA_DIR", str(store.root))
    with pytest.raises(SystemExit) as ex:
        main(["place", "--district", DID])
    out = capsys.readouterr().out
    assert ex.value.code == 0 and all(f"\n{name}" in out and "  ok" in out for name in ENGINES)
    monkeypatch.setitem(ENGINES, Doubled.name, Doubled)
    with pytest.raises(SystemExit) as ex:
        main(["place", "--district", DID, "--engine", Doubled.name])
    assert ex.value.code == 1 and "BROKEN" in capsys.readouterr().out
    pytest.importorskip("pyproj")
    with pytest.raises(SystemExit):
        main(["place", "--district", DID, "--engine", "switches-v1", "--geojson", str(tmp_path / "layouts")])
    gj = json.loads((tmp_path / "layouts" / f"{DID}_switches-v1.geojson").read_text())
    dd = load_district(store, cfg, DID)
    assert len(gj["features"]) == len(place_district(dd, cfg).idx)
    lon, lat = gj["features"][0]["geometry"]["coordinates"]
    assert abs(lon + 73.89) < 0.01 and abs(lat - 40.81) < 0.01
    assert set(gj["features"][0]["properties"]) == {"candidate", "tier", "land_class", "size", "paved", "score"}


def test_spacing_is_the_engines_alone(mini, cfg):
    """The sites file lists every spot and applies no spacing, so config siting.spacingM is the
    whole rule: an existing street bed, paved ground, the land class, then the default."""
    store, _info = mini
    dd = load_district(store, cfg, DID)
    classes = [c["id"] for c in cfg["landClasses"]]
    sp = {"streetBed": 3, "paved": 11, "park": 7, "default": 9}
    c2 = {**cfg, "siting": {**cfg["siting"], "spacingM": sp}}
    street = dd.cand["cls"] == classes.index("street")
    paved = dd.cand["paved"].astype(bool)
    park = (dd.cand["cls"] == classes.index("park")) & ~paved
    need = spacing_m(dd, c2)
    # data built before the bed field: every street site is an existing bed
    assert "bed" not in dd.cand and set(need[street]) == {3}
    assert set(need[paved]) == {11} and set(need[park]) == {7}
    assert set(need[~street & ~paved & ~park]) == {9}
    # with the field, a street site that is not a bed (a median) is spaced like other ground
    bed = street & (np.arange(len(street)) % 2 == 0)
    marked = dataclasses.replace(dd, cand={**dd.cand, "bed": bed.astype(np.uint8)}, extra={})
    need = spacing_m(marked, c2)
    assert set(need[bed]) == {3} and set(need[street & ~bed]) == {9}
    # and the engine keeps it
    placed = place_district(marked, c2)
    assert problems(marked, c2, placed.idx) == []


def test_shade_gain_is_the_same_in_slices(mini, cfg, monkeypatch):
    """shade_gain works a slice of cells at a time, and once per cell for candidates that share
    one: neither changes a candidate's gain."""
    from canopy_pipeline import prep
    from canopy_pipeline.shade.geometry import Sun, crown_offsets, stamp_indices

    store, info = mini
    dd = load_district(store, cfg, DID)
    grid, base_full = info["grid"], info["base_full"]
    ground = dd.ground
    sidewalk = np.zeros(grid.shape, bool)
    sidewalk.reshape(-1)[dd.sw_cells] = True
    # two candidates in one cell, and a third elsewhere
    x = np.array([10.2, 10.9, -31.0], np.float32)
    y = np.array([4.1, 4.8, 22.0], np.float32)
    cand = {"x": x, "y": y, "size": np.array([1, 1, 2], np.uint8)}
    suns = dd.meta["sun"]
    whole = prep.shade_gain(grid, cand, base_full, sidewalk, ground, suns, cfg)
    monkeypatch.setattr(prep, "GAIN_STAMP_CELLS", 1)  # one cell per slice
    sliced = prep.shade_gain(grid, cand, base_full, sidewalk, ground, suns, cfg)
    assert np.array_equal(whole, sliced) and whole[0] == whole[1] and whole.max() > 0
    # against the sum written out for one candidate
    size = cfg["treeSizes"][2]
    want = 0.0
    for hi, s in enumerate(suns):
        offs = crown_offsets(size["crownDiameterM"] / 2, size["heightM"], Sun(s["elevation"], s["azimuth"]), grid.cell, cfg["crownBaseFraction"])
        idx, _ = stamp_indices(grid, x[2:], y[2:], offs)
        left = 1 - base_full[hi].reshape(-1)[idx].astype(np.float32) / 255
        wgt = np.where(sidewalk.reshape(-1)[idx], 1.0, np.where(ground.reshape(-1)[idx], 0.25, 0.0))
        want += float((left * wgt * cfg["crownShadeFactor"] * grid.cell**2).sum())
    assert whole[2] == pytest.approx(want, rel=1e-5)
