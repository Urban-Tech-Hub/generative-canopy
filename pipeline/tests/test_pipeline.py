import json

import numpy as np
import pytest
from canopy_pipeline import api
from canopy_pipeline.config import strategy
from canopy_pipeline.district import load_district
from canopy_pipeline.heat import (
    PaidApiNotAllowed,
    QuotaExceeded,
    StandinHeat,
    get_engine,
    sun_exposure,
)
from canopy_pipeline.heat.ledger import LocalLedger
from canopy_pipeline.heat.surrogate import train
from canopy_pipeline.run import rkey, run_all
from canopy_pipeline.scenario import normalize, scenario_hash
from canopy_pipeline.select import select_sites, trees_to_goal
from canopy_pipeline.store import read_array, read_json
from canopy_pipeline.whoplants import who_plants

from .conftest import DID, scenario


def test_goal_level_is_the_top_of_the_full_build_out(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    st = strategy(cfg, "people-wait")
    goal, full = (select_sites(dd, cfg, st, {"stops_sidewalks": 2}, lv) for lv in ("goal", "full"))
    assert 0 < len(goal.idx) < len(full.idx) == full.full_trees == goal.full_trees
    assert (full.idx[: len(goal.idx)] == goal.idx).all()  # the goal level plants the top of the same list
    # it stops at the first tree that reaches the goal: one tree fewer falls short
    assert goal.goal_reached and goal.canopy_after_pct >= goal.goal_pct == 30
    assert trees_to_goal(np.array([5, 9, 14]), 0, 100, 9.5) == 3 and trees_to_goal(np.array([5, 9, 14]), 0, 100, 9) == 2
    assert trees_to_goal(np.array([5, 9, 14]), 0, 100, 50) == 3  # out of reach: every site
    assert trees_to_goal(np.array([5, 9, 14]), 40, 100, 30) == 0  # already met: none
    assert full.canopy_after_pct == full.full_after_pct > goal.canopy_after_pct


def test_goal_out_of_reach_plants_every_site(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    far = {**cfg, "districts": [{**d, "canopyGoal": {**d["canopyGoal"], "pct": 99}} for d in cfg["districts"]]}
    sel = select_sites(dd, far, strategy(cfg, "streets-first"), {}, "goal")
    assert len(sel.idx) == sel.full_trees and not sel.goal_reached


def test_goal_already_met_adds_nothing_and_keeps_todays_canopy(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    met = {**cfg, "districts": [{**d, "canopyGoal": {**d["canopyGoal"], "pct": 0.1}} for d in cfg["districts"]]}
    assert dd.canopy_today_pct > 0.1
    sel = select_sites(dd, met, strategy(cfg, "people-wait"), {}, "goal")
    assert len(sel.idx) == 0 and sel.added_cells == 0 and sel.goal_reached
    assert sel.canopy_after_pct == dd.canopy_today_pct  # exactly what the summary reports as todayPct
    assert sel.full_after_pct > dd.canopy_today_pct


def test_public_share_comes_from_tree_counts(cfg):
    from canopy_pipeline.whoplants import who_groups

    public = {m for g in cfg["whoGroups"] if g["public"] for m in g["members"]}
    private = {m for g in cfg["whoGroups"] if not g["public"] for m in g["members"]}
    # group shares 8/35 + 9/35 + 9/35 + 9/35 sum to 0.9999999999999999 as floats; counts give 1.0
    rows = [{"id": m, "trees": t} for m, t in zip(sorted(public), [9, 3, 9, 3, 3, 8])]
    assert who_groups(cfg, rows)["publicShare"] == 1.0
    rows += [{"id": m, "trees": 0} for m in private]
    assert who_groups(cfg, rows)["publicShare"] == 1.0
    assert who_groups(cfg, [{"id": next(iter(private)), "trees": 4}])["publicShare"] == 0.0
    assert who_groups(cfg, [])["publicShare"] == 0.0  # no trees: 0.0, as before


def test_a_strategy_is_an_order_of_land(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    classes = [c["id"] for c in cfg["landClasses"]]
    street = classes.index("street")
    sel = select_sites(dd, cfg, strategy(cfg, "streets-first"), {}, "full")
    cls = dd.cand["cls"][sel.idx]
    n_street = int((cls == street).sum())
    assert n_street and (cls[:n_street] == street).all()  # every street tree comes before any other land
    assert (cls != street).any()  # and the strategy goes on to the rest
    yards = select_sites(dd, cfg, strategy(cfg, "yards-institutions"), {}, "full")
    assert dd.cand["cls"][yards.idx[0]] == classes.index("home")
    # every strategy can plant every site, so the full build-outs are about the same size
    assert abs(len(yards.idx) - len(sel.idx)) < 0.15 * len(sel.idx)


def test_selection_keeps_spacing(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, strategy(cfg, "people-wait"), {}, "full")
    x, y = dd.cand["x"][sel.idx], dd.cand["y"][sel.idx]
    d = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    np.fill_diagonal(d, 1e9)
    assert d.min() >= min(cfg["siting"]["spacingM"].values()) - 1e-3


def test_priority_position_pulls_trees_toward_place(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    st = strategy(cfg, "people-wait")
    near = select_sites(dd, cfg, st, {"stops_sidewalks": 2}, "goal")
    none = select_sites(dd, cfg, st, {}, "goal")
    dist = lambda s: np.hypot(dd.cand["x"][s.idx] + 40, dd.cand["y"][s.idx] + 40).mean()
    assert dist(near) < dist(none)


def test_selection_is_deterministic(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    st = strategy(cfg, "people-wait")
    a = select_sites(dd, cfg, st, {"stops_sidewalks": 1, "homes": 2}, "goal")
    b = select_sites(dd, cfg, st, {"homes": 2, "stops_sidewalks": 1}, "goal")
    assert (a.idx == b.idx).all()


def test_end_to_end_writes_every_result(mini, cfg):
    store, _ = mini
    summ = run_all(store, cfg, scenario(), mode="precompute")
    h = summ["hash"]
    for f in ("scenario.json", "status.json", "sites.json", "shade_pos.u32", "shade_after.u8", "heat_after.u8", "summary.json"):
        assert store.exists(rkey(h, f)), f
    assert read_json(store, rkey(h, "status.json"))["state"] == "ready"
    assert summ["trees"]["new"] > 0
    sh = summ["shade"]
    assert all(a >= t - 1e-9 for a, t in zip(sh["afterByHour"], sh["todayByHour"], strict=True))  # trees only add shade
    assert sh["windowAfter"] > sh["windowToday"]
    ht = summ["heat"]
    assert ht["meanAfterC"] < ht["meanTodayC"] and ht["meanChangeC"] < 0  # more shade, cooler
    assert ht["newShadeChangeC"] < ht["meanChangeC"]  # most of the relief is where the new shade falls
    assert abs(sum(ht["bandsToday"].values()) - 1) < 1e-6 and abs(sum(ht["bandsAfter"].values()) - 1) < 1e-6
    assert summ["engines"]["heat"] == "standin" and ht["basis"] == "simulated"
    assert summ["level"]["id"] == "goal" and summ["trees"]["new"] < summ["level"]["fullTrees"]
    assert summ["level"]["goalReached"] and summ["canopy"]["afterPct"] >= summ["level"]["goalPct"]
    wg = summ["whoGroups"]
    assert len(wg["groups"]) == 6 and sum(g["trees"] for g in wg["groups"]) == summ["trees"]["new"]
    assert 0 <= wg["publicShare"] <= 1
    assert summ["canopy"]["todayPct"] < summ["canopy"]["afterPct"] <= summ["canopy"]["fullPct"]
    assert summ["preset"] is None  # stops and sidewalks x2 alone is not a named configuration
    assert [n["id"] for n in sh["nearPriority"]] == [c["id"] for c in cfg["priorities"]]
    dd = load_district(store, cfg, DID)
    after = read_array(store, rkey(h, "shade_after.u8"), np.uint8)
    assert after.size == len(dd.hours) * len(read_array(store, rkey(h, "shade_pos.u32"), np.uint32))


def test_cached_result_is_not_recomputed_or_overwritten(mini, cfg):
    store, _ = mini
    first = run_all(store, cfg, scenario(), mode="precompute")
    again = run_all(store, cfg, scenario(), mode="interactive")
    assert again["createdAt"] == first["createdAt"] and again["engines"]["heat"] == "standin"


def test_surrogate_trains_and_keeps_untouched_cells(mini, cfg):
    store, _ = mini
    for pr in ({"homes": 1}, {"stops_sidewalks": 2}, {"schools_care": 2}):
        run_all(store, cfg, scenario(priorities=pr), mode="precompute")
    model = train(store, cfg, DID)
    assert model["r2"] > 0.9 and len(model["trainedOn"]) == 3
    dd = load_district(store, cfg, DID)
    eng = get_engine("surrogate", store, cfg)
    base = eng.run(dd, sun_exposure(dd))
    assert np.allclose(base.full, dd.heat["base_value"], atol=1e-5)  # no change in, no change out
    summ = run_all(store, cfg, scenario(priorities={"homes": 2, "stops_sidewalks": 1}), mode="interactive")
    assert summ["engines"]["heat"] == "surrogate" and summ["heat"]["basis"] == "estimated"
    assert summ["heat"]["meanAfterC"] < summ["heat"]["meanTodayC"]


def test_surrogate_falls_back_when_untrained(mini, cfg):
    store, _ = mini
    summ = run_all(store, cfg, scenario(), mode="interactive")
    assert "not trained" in summ["engines"]["heatNote"]


def test_paid_engine_refused_outside_precompute(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    with pytest.raises(PaidApiNotAllowed):
        get_engine("infrared", store, cfg).run(dd, sun_exposure(dd), allow_paid=False)


def test_quota_ledger(mini, cfg):
    store, _ = mini
    led = LocalLedger(store)
    led.consume("infrared", budget=2)
    led.consume("infrared", budget=2)
    with pytest.raises(QuotaExceeded):
        led.consume("infrared", budget=2)
    with pytest.raises(QuotaExceeded):
        LocalLedger(store).consume("other", budget=0)  # a zero budget blocks every call
    assert led.used("infrared") == 2


def test_infrared_blocked_by_zero_budget(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    with pytest.raises(QuotaExceeded):
        get_engine("infrared", store, cfg).run(dd, sun_exposure(dd), allow_paid=True)


def test_api_flow(mini, cfg):
    store, _ = mini
    launched = []
    body = json.dumps(scenario()).encode()
    code, r = api.post_scenario(store, cfg, body, launched.append)
    assert code == 202 and r["state"] == "queued" and len(launched) == 1
    assert launched[0]["allowPaid"] is False and launched[0]["engines"]["heat"] == cfg["engines"]["heat"]["interactive"]
    code, _r2 = api.post_scenario(store, cfg, body, launched.append)
    assert code == 202 and len(launched) == 1  # already queued: no second launch
    assert api.get_scenario(store, r["hash"])[1]["state"] == "queued"
    run_all(store, cfg, scenario())
    assert api.post_scenario(store, cfg, body, launched.append) == (200, {"hash": r["hash"], "state": "ready"})
    assert api.post_scenario(store, cfg, b'{"district":"x"}', launched.append)[0] == 400
    assert api.post_scenario(store, cfg, b"{" + b" " * 5000, launched.append)[0] == 413
    assert api.get_scenario(store, "0" * 16)[0] == 404
    assert api.get_scenario(store, "../../etc")[0] == 400


def test_api_hash_matches_browser_hash(mini, cfg):
    store, _ = mini
    _, r = api.post_scenario(store, cfg, json.dumps(scenario()).encode(), lambda job: None)
    assert r["hash"] == scenario_hash(normalize(scenario(), cfg))


def test_who_plants_never_names_owners_while_disabled(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, strategy(cfg, "people-wait"), {}, "full")
    rows = who_plants(dd, cfg, sel.idx)
    assert all(r["owners"] == [] for r in rows)
    assert len(rows) == 10 and all(r["whoWouldPlant"] and r["ufpActions"] for r in rows)  # the Brief's ten land types
    on = {**cfg, "ownerNaming": {"enabled": True, "minSites": 1}}
    rows = {r["id"]: r for r in who_plants(dd, on, sel.idx)}
    # streets, Parks properties and 1-2 unit houses never name owners
    assert rows["streets"]["owners"] == [] and rows["parks"]["owners"] == [] and rows["houses"]["owners"] == []
    assert rows["houses"]["trees"] > 0 and rows["parks"]["trees"] > 0
    assert sum(r["trees"] for r in rows.values()) == len(sel.idx)


def test_prebuild_keeps_going_past_a_failed_setting(tmp_path, monkeypatch, capsys):
    from canopy_pipeline import run
    from canopy_pipeline.cli import main

    calls = []

    def fake_run_all(store, cfg, sc, mode, **kw):
        calls.append(sc)
        if len(calls) in (2, 5):
            raise RuntimeError("boom")

    monkeypatch.delenv("CANOPY_BUCKET", raising=False)
    monkeypatch.setenv("CANOPY_DATA_DIR", str(tmp_path))  # a throwaway store, never build/app-data
    monkeypatch.setattr(run, "is_ready", lambda store, h: False)
    monkeypatch.setattr(run, "run_all", fake_run_all)
    with pytest.raises(SystemExit) as ex:
        main(["prebuild", "--district", "202", "--limit", "4"])
    assert ex.value.code == 1 and len(calls) == 6  # went on past both failures to 4 built
    out = capsys.readouterr().out.splitlines()
    assert out[-2] == "prebuild: 4 new settings of 216 reachable, 2 failed"
    assert out[-1].startswith("failed: ") and len(out[-1].split()) == 3


def test_named_configurations_and_reachable_settings(cfg):
    from canopy_pipeline.cli import all_settings, presets

    named = presets(cfg, ["202"])
    assert len(named) == len(cfg["strategies"]) * len(cfg["priorityPresets"]) * len(cfg["plantingLevels"]) == 32
    every = all_settings(cfg, ["202"])
    assert len(every) == 4 * 2 * 3**3 == 216
    hashes = {scenario_hash(normalize(sc, cfg)) for sc in every}
    assert len(hashes) == 216 and {scenario_hash(normalize(sc, cfg)) for sc in named} <= hashes


def test_standin_heat_is_cooler_with_more_shade(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    eng = StandinHeat(store, cfg)
    sun = sun_exposure(dd)
    hot = eng.run(dd, sun).values.mean()
    cool = eng.run(dd, sun * 0.5).values.mean()
    assert cool < hot


def test_local_store_with_relative_root(tmp_path, monkeypatch):
    # deploy_app.sh precompute passes CANOPY_DATA_DIR=build/app-data, a relative path
    from canopy_pipeline.store import LocalStore

    monkeypatch.chdir(tmp_path)
    s = LocalStore("store")
    s.write_bytes("pipeline-data/work/abc/shade.npz", b"x")
    assert s.list("pipeline-data/work/") == ["pipeline-data/work/abc/shade.npz"]
    with pytest.raises(ValueError):
        s.read_bytes("../outside")
