import dataclasses
import json

import numpy as np
import pytest
from canopy_pipeline import api
from canopy_pipeline.config import class_tiers
from canopy_pipeline.district import load_district
from canopy_pipeline.heat import (
    PaidApiNotAllowed,
    QuotaExceeded,
    StandinHeat,
    get_engine,
    sun_exposure,
)
from canopy_pipeline.heat.ledger import LocalLedger
from canopy_pipeline.run import rkey, run_all
from canopy_pipeline.scenario import all_priority_settings, normalize, scenario_hash
from canopy_pipeline.select import in_district, scores, select_sites, trees_to_goal
from canopy_pipeline.store import read_array, read_json
from canopy_pipeline.whoplants import who_plants

from .conftest import DID, keep_candidates, scenario, with_goal

# In the mini district public land alone passes 30% (31.1%); at 35% the goal needs private trees.
PRIVATE_GOAL = 35


def tiers_of(dd, cfg, idx):
    return np.array(class_tiers(cfg))[dd.cand["cls"][idx]]


def test_strategies_are_cumulative_whatever_the_sliders(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    streets = select_sites(dd, cfg, "streets", {})
    public = select_sites(dd, cfg, "public", {})
    assert (tiers_of(dd, cfg, streets.idx) == 0).all() and len(streets.idx) > 0
    assert (public.idx[: len(streets.idx)] == streets.idx).all()  # streets is a subset of public
    t = tiers_of(dd, cfg, public.idx)
    assert (t[: len(streets.idx)] == 0).all() and (t[len(streets.idx):] == 1).all() and (t == 1).any()
    for pr in all_priority_settings(cfg):
        goal = select_sites(dd, cfg, "goal", pr)
        gt = tiers_of(dd, cfg, goal.idx)
        # public's trees are exactly the non-private trees of every goal setting, in the same order
        assert (goal.idx[gt < 2] == public.idx).all() and (gt[len(public.idx):] == 2).all()


def test_sliders_change_nothing_for_streets_and_public(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    for sid in ("streets", "public"):
        a = select_sites(dd, cfg, sid, {})
        b = select_sites(dd, cfg, sid, {"homes": 2, "stops_sidewalks": 1})
        assert (a.idx == b.idx).all()


def test_streets_and_public_plant_all_their_land_past_the_goal(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    low = with_goal(cfg, 0.5)  # street trees alone pass this goal
    streets, public = (select_sites(dd, low, s, {}) for s in ("streets", "public"))
    assert len(streets.idx) == len(select_sites(dd, cfg, "streets", {}).idx)  # not capped at the goal
    assert streets.ladder["firstReachedBy"] == "streets" and streets.goal_reached
    assert public.canopy_after_pct > streets.canopy_after_pct


def test_goal_stops_at_the_first_private_tree_that_reaches_it(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    goal = select_sites(dd, with_goal(cfg, PRIVATE_GOAL), "goal", {"stops_sidewalks": 2})
    lad = goal.ladder
    assert lad["firstReachedBy"] == "goal" and goal.goal_reached and goal.canopy_after_pct >= goal.goal_pct == 35
    r = lad["rungs"]
    assert r["public"]["trees"] < len(goal.idx) == r["goal"]["trees"] < r["full"]["trees"]
    assert r["goal"]["privateTrees"] == len(goal.idx) - r["public"]["trees"] > 0
    assert r["full"]["canopyPct"] > goal.canopy_after_pct  # room beyond the goal
    assert trees_to_goal(np.array([5, 9, 14]), 0, 100, 9.5) == 3 and trees_to_goal(np.array([5, 9, 14]), 0, 100, 9) == 2
    assert trees_to_goal(np.array([5, 9, 14]), 0, 100, 50) == 3  # out of reach: every site
    assert trees_to_goal(np.array([5, 9, 14]), 40, 100, 30) == 0  # already met: none


def test_public_land_alone_reaches_the_goal(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    public = select_sites(dd, cfg, "public", {})
    cfg2 = with_goal(cfg, (dd.canopy_today_pct + public.canopy_after_pct) / 2)
    goal = select_sites(dd, cfg2, "goal", {"homes": 2})
    assert (goal.idx == public.idx).all() and goal.ladder["rungs"]["goal"]["privateTrees"] == 0
    assert goal.ladder["firstReachedBy"] in ("streets", "public") and goal.goal_reached
    summ = run_all(store, cfg2, scenario(), mode="precompute")
    g = summ["goal"]
    assert g["publicAloneReaches"] and g["privateTreesNeeded"] == 0 and not g["fallsShort"]
    assert summ["trees"]["byTier"]["private"] == 0


def test_every_site_planted_and_still_short(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    far = with_goal(cfg, 99)
    sel = select_sites(dd, far, "goal", {})
    assert len(sel.idx) == sel.ladder["rungs"]["full"]["trees"] and not sel.goal_reached
    assert sel.ladder["firstReachedBy"] is None
    summ = run_all(store, far, scenario(), mode="precompute")
    assert summ["goal"]["fallsShort"] and summ["goal"]["privateTreesNeeded"] is None and not summ["goal"]["reached"]


def test_goal_already_met_today(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    met = with_goal(cfg, 0.1)
    assert dd.canopy_today_pct > 0.1
    goal = select_sites(dd, met, "goal", {})
    assert goal.ladder["firstReachedBy"] == "today"
    assert (goal.idx == select_sites(dd, met, "public", {}).idx).all()  # streets and public land still planted


def test_district_without_public_or_private_sites(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    t = np.array(class_tiers(cfg))[dd.cand["cls"]]
    no_public = keep_candidates(dd, t != 1)
    pub = select_sites(no_public, cfg, "public", {})
    assert (pub.idx == select_sites(no_public, cfg, "streets", {}).idx).all()
    assert pub.ladder["rungs"]["public"]["trees"] == pub.ladder["rungs"]["streets"]["trees"]
    assert len(select_sites(no_public, cfg, "goal", {}).idx) > len(pub.idx)
    no_private = keep_candidates(dd, t != 2)
    far = with_goal(cfg, 99)
    goal = select_sites(no_private, far, "goal", {"homes": 2})
    assert (goal.idx == select_sites(no_private, far, "public", {}).idx).all()
    assert goal.ladder["rungs"]["full"]["privateTrees"] == 0 and goal.ladder["firstReachedBy"] is None


def test_all_sliders_off_ranks_private_sites_by_shade_and_heat(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    tier = np.array(class_tiers(cfg), np.int16)[dd.cand["cls"]]
    elig = in_district(dd)
    off = scores(dd, cfg, {}, tier, elig)
    w = cfg["selection"]["score"]
    gain = dd.cand["gain"].astype(np.float32)
    shade = np.clip(gain / max(np.percentile(gain[elig], 95), 1e-6), 0, 1)
    assert np.allclose(off, w["shade"] * shade + w["heat"] * dd.cand["heat"] / 255.0)
    on = scores(dd, cfg, {"stops_sidewalks": 2}, tier, elig)
    assert np.allclose(on[tier < 2], off[tier < 2])  # street and public sites never use the sliders
    assert (on[tier == 2] >= off[tier == 2]).all() and (on[tier == 2] > off[tier == 2]).any()


def test_no_tree_outside_the_district_line(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    cd = dd.cd.copy()
    cd[:, : dd.grid.nx // 2] = False  # the west half becomes "buffer"
    half = dataclasses.replace(dd, cd=cd, extra={})
    for sid in ("streets", "public", "goal"):
        full = select_sites(dd, cfg, sid, {})
        sel = select_sites(half, cfg, sid, {})
        assert len(sel.idx) and (dd.cand["x"][sel.idx] >= dd.grid.x0 + dd.grid.nx // 2 * dd.grid.cell).all()
        assert (dd.cand["x"][full.idx] < 0).any()  # without the line, trees do go there
    assert in_district(half).sum() < in_district(dd).sum() == len(dd.cand["x"])


def test_selection_keeps_spacing(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, with_goal(cfg, 99), "goal", {})
    x, y = dd.cand["x"][sel.idx], dd.cand["y"][sel.idx]
    d = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    np.fill_diagonal(d, 1e9)
    assert d.min() >= min(cfg["siting"]["spacingM"].values()) - 1e-3


def test_priority_position_pulls_private_trees_toward_place(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    near = select_sites(dd, with_goal(cfg, PRIVATE_GOAL), "goal", {"stops_sidewalks": 2})
    none = select_sites(dd, with_goal(cfg, PRIVATE_GOAL), "goal", {})

    def dist(s):
        i = s.idx[tiers_of(dd, cfg, s.idx) == 2]
        return np.hypot(dd.cand["x"][i] + 40, dd.cand["y"][i] + 40).mean()

    assert dist(near) < dist(none)


def test_selection_is_deterministic(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    a = select_sites(dd, cfg, "goal", {"stops_sidewalks": 1, "homes": 2})
    b = select_sites(dd, cfg, "goal", {"homes": 2, "stops_sidewalks": 1})
    assert (a.idx == b.idx).all()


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


def test_end_to_end_writes_every_result(mini, cfg):
    store, _ = mini
    summ = run_all(store, with_goal(cfg, PRIVATE_GOAL), scenario(), mode="precompute")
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
    assert summ["strategy"] == {"id": "goal", "label": "To the 30% goal", "prioritiesApply": True}
    lad, g, t = summ["ladder"], summ["goal"], summ["trees"]
    assert t["new"] == sum(t["byTier"].values()) < lad["rungs"]["full"]["trees"]
    assert t["byTier"]["private"] == g["privateTreesNeeded"] > 0
    assert t["byTier"]["street"] + t["byTier"]["public"] == lad["rungs"]["public"]["trees"]
    assert g["reached"] and g["firstReachedBy"] == "goal" and not g["publicAloneReaches"] and not g["fallsShort"]
    assert summ["canopy"]["afterPct"] >= g["pct"] == PRIVATE_GOAL and lad["priorities"] == summ["scenario"]["priorities"]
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


def test_streets_setting_ignores_slider_input_and_reports_the_ladder(mini, cfg):
    store, _ = mini
    cfg = with_goal(cfg, PRIVATE_GOAL)
    a = run_all(store, cfg, scenario(strategy="streets", priorities={"homes": 2}), mode="precompute")
    b = run_all(store, cfg, scenario(strategy="streets", priorities={}), mode="precompute")
    assert a["hash"] == b["hash"] and a["scenario"]["priorities"] == dict.fromkeys(a["scenario"]["priorities"], 0)
    assert a["strategy"]["prioritiesApply"] is False and a["preset"] is None
    t = a["trees"]
    assert t["new"] == t["byTier"]["street"] == a["ladder"]["rungs"]["streets"]["trees"] > 0
    assert t["byTier"]["public"] == t["byTier"]["private"] == 0
    assert a["ladder"]["priorities"] == {k: int(v) for k, v in cfg["priorityPresets"][0]["positions"].items()}
    assert a["goal"]["firstReachedBy"] == "goal" and not a["goal"]["reached"] and a["goal"]["privateTreesNeeded"] > 0
    assert a["heat"]["basis"] == "simulated"
    # the lens: shade near each priority is reported for every strategy
    assert [n["id"] for n in a["shade"]["nearPriority"]] == [p["id"] for p in cfg["priorities"]]


def test_summaries_count_only_the_district(mini, cfg):
    from canopy_pipeline import district as district_mod

    store, _ = mini
    dd = load_district(store, cfg, DID)
    cd = dd.cd.copy()
    cd[:, : dd.grid.nx // 2] = False
    half = dataclasses.replace(dd, cd=cd, extra={})
    district_mod._CACHE[(id(store), cfg["dataVersion"], DID)] = half
    summ = run_all(store, cfg, scenario(), mode="precompute")
    inside = cd.reshape(-1)[dd.sw_cells.astype(np.int64)]
    assert summ["shade"]["sidewalkM2"] == inside.sum() * dd.cell_area < len(dd.sw_cells) * dd.cell_area
    assert 0 < summ["heat"]["heatCells"] < len(dd.heat["cells"])
    xs = np.array(read_json(store, rkey(summ["hash"], "sites.json"))["x"]) / 10
    assert (xs >= dd.grid.x0 + dd.grid.nx // 2 * dd.grid.cell).all()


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
    sel = select_sites(dd, with_goal(cfg, 99), "goal", {})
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
    assert out[-2] == "prebuild: 4 new settings of 29 reachable, 2 failed"
    assert out[-1].startswith("failed: ") and len(out[-1].split()) == 3


def test_reachable_settings(cfg):
    from canopy_pipeline.cli import all_settings

    every = all_settings(cfg, ["202"])
    assert len(every) == 1 + 1 + 3**3 == 29
    assert [sc["strategy"] for sc in every].count("goal") == 27
    hashes = {scenario_hash(normalize(sc, cfg)) for sc in every}
    assert len(hashes) == 29
    assert len(all_settings(cfg)) == 87 == len({scenario_hash(sc) for sc in all_settings(cfg)})
    assert all(normalize(sc, cfg) == sc for sc in every)  # already normalized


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
