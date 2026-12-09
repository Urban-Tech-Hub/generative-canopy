import dataclasses
import json

import numpy as np
import pytest
from canopy_pipeline import api
from canopy_pipeline.config import candidate_tiers, class_tiers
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
from canopy_pipeline.scenario import all_combinations, normalize, scenario_hash
from canopy_pipeline.select import (
    canopy_added,
    in_district,
    parts,
    planted_sites,
    scores,
    select_sites,
    start_bands,
)
from canopy_pipeline.store import read_array, read_json
from canopy_pipeline.whoplants import who_plants

from .conftest import ALL_ON, DID, keep_candidates, scenario, with_goal


def tiers_of(dd, cfg, idx):
    return candidate_tiers(cfg, dd.cand)[idx]


def only(*ids):
    return {k: int(k in ids) for k in ALL_ON}


def test_a_combination_is_its_switches_added_together(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    alone = {sid: select_sites(dd, cfg, only(sid)) for sid in ALL_ON}
    for t, sid in enumerate(ALL_ON):
        assert len(alone[sid].idx) > 0 and (tiers_of(dd, cfg, alone[sid].idx) == t).all()
    for combo in all_combinations(cfg):
        sel = select_sites(dd, cfg, combo)
        want = np.concatenate([alone[sid].idx for sid in ALL_ON if combo[sid]] or [np.zeros(0, np.int64)])
        assert (sel.idx == want).all()  # the same trees, in tier order, whatever else is on
    everything = select_sites(dd, cfg, ALL_ON)
    assert (everything.idx == planted_sites(dd, cfg)[0]).all()


def test_nothing_switched_on_is_the_district_today(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, only())
    assert len(sel.idx) == 0 and sel.added_cells == 0 and sel.canopy_after_pct == dd.canopy_today_pct
    summ = run_all(store, cfg, scenario(strategies=only()), mode="precompute")
    assert summ["trees"]["new"] == 0 and summ["strategies"] == {"on": [], "labels": []}
    assert summ["canopy"]["afterPct"] == summ["canopy"]["todayPct"]
    assert summ["shade"]["windowAfter"] == summ["shade"]["windowToday"]
    assert summ["heat"]["meanChangeC"] == 0 and summ["heat"]["newShadeChangeC"] is None
    assert summ["engines"]["shade"] == summ["engines"]["heat"] == "baseline"  # no engine is run
    h = summ["hash"]
    assert read_array(store, rkey(h, "shade_pos.u32"), np.uint32).size == 0
    assert read_array(store, rkey(h, "heat_after.u8"), np.uint8).size == len(dd.heat["cells"])
    assert read_json(store, rkey(h, "sites.json"))["n"] == 0


def test_canopy_adds_up_and_the_goal_is_a_yardstick(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    pt = parts(dd, cfg)
    everything = select_sites(dd, cfg, ALL_ON)
    assert pt["all"]["trees"] == len(everything.idx) == sum(r["trees"] for r in pt["switches"].values())
    assert pt["all"]["canopyPct"] == everything.canopy_after_pct
    # crowns of different tiers can overlap, so the parts sum to at least the whole, never less
    pts = sum(r["canopyPts"] for r in pt["switches"].values())
    assert pts >= everything.canopy_after_pct - dd.canopy_today_pct - 1e-9
    street = select_sites(dd, cfg, only("street"))
    both = select_sites(dd, cfg, only("street", "public"))
    assert dd.canopy_today_pct < street.canopy_after_pct < both.canopy_after_pct <= everything.canopy_after_pct
    assert abs(street.canopy_after_pct - dd.canopy_today_pct - pt["switches"]["street"]["canopyPts"]) < 1e-9
    # the goal never changes what is planted: only whether the setting is said to reach it
    low, high = with_goal(cfg, 0.5), with_goal(cfg, 99)
    a, b = select_sites(dd, low, only("street")), select_sites(dd, high, ALL_ON)
    assert (a.idx == street.idx).all() and a.goal_reached and a.goal_pct == 0.5
    assert (b.idx == everything.idx).all() and not b.goal_reached and not b.parts["all"]["reached"]
    assert canopy_added(dd, cfg, everything.idx) == everything.added_cells


def test_district_without_public_or_private_sites(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    t = candidate_tiers(cfg, dd.cand)
    no_public = keep_candidates(dd, t != 1)
    assert len(select_sites(no_public, cfg, only("public")).idx) == 0
    assert parts(no_public, cfg)["switches"]["public"] == {"trees": 0, "canopyPts": 0.0}
    assert len(select_sites(no_public, cfg, ALL_ON).idx) > len(select_sites(no_public, cfg, only("street")).idx)
    no_private = keep_candidates(dd, t != 2)
    rest = select_sites(no_private, cfg, only("street", "public", "paved"))
    assert (select_sites(no_private, cfg, ALL_ON).idx == rest.idx).all()


def test_paved_ground_is_its_own_switch_whoever_controls_the_land(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    paved = select_sites(dd, cfg, only("paved"))
    assert len(paved.idx) > 0 and dd.cand["paved"][paved.idx].all()
    # public and private land both have pavement, and who would plant still follows the land class
    public_cls = np.array(class_tiers(cfg))[dd.cand["cls"][paved.idx]] == 1
    assert public_cls.any() and (~public_cls).any()
    # the other switches plant open ground only
    others = select_sites(dd, cfg, only("street", "public", "private"))
    assert not dd.cand["paved"][others.idx].any()
    summ = run_all(store, cfg, scenario(strategies=only("paved")), mode="precompute")
    assert summ["trees"]["byTier"] == {"street": 0, "public": 0, "private": 0, "paved": len(paved.idx)}
    sites = read_json(store, rkey(summ["hash"], "sites.json"))
    assert sites["paved"] == [1] * len(paved.idx)
    assert 0 < summ["whoGroups"]["publicShare"] < 1
    # a district file written before the paved flag has no paved sites
    old = dataclasses.replace(dd, cand={k: v for k, v in dd.cand.items() if k != "paved"}, extra={})
    assert len(select_sites(old, cfg, only("paved")).idx) == 0


def test_one_score_for_every_tier(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    elig = in_district(dd)
    sc = scores(dd, cfg, elig)
    w = cfg["selection"]["score"]
    gain = dd.cand["gain"].astype(np.float32)
    shade = np.clip(gain / max(np.percentile(gain[elig], 95), 1e-6), 0, 1)
    comps = [c["id"] for c in cfg["priorityComponents"]]
    near = np.stack([dd.cand["prox"][:, [comps.index(c) for c in p["components"]]].max(axis=1) for p in cfg["priorities"]], axis=1)
    assert np.allclose(sc, w["shade"] * shade + w["heat"] * dd.cand["heat"] / 255.0 + w["priority"] * (near / 255.0).mean(axis=1))


def test_where_to_start_bands(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, ALL_ON)
    band = start_bands(dd, cfg, sel.idx)
    n_bands = len(cfg["startOrder"]["bands"])
    counts = np.bincount(band, minlength=n_bands)
    assert len(counts) == n_bands and counts.max() - counts.min() <= 1  # equal bands
    sc = scores(dd, cfg, in_district(dd))[sel.idx]
    for k in range(n_bands - 1):  # every tree of a band scores at least as high as the next band's
        assert sc[band == k].min() >= sc[band == k + 1].max()
    # the first band sits nearer the priority place (the "bus stop" at -40, -40) than the last
    d = np.hypot(dd.cand["x"][sel.idx] + 40, dd.cand["y"][sel.idx] + 40)
    assert d[band == 0].mean() < d[band == n_bands - 1].mean()
    assert len(start_bands(dd, cfg, sel.idx[:0])) == 0
    summ = run_all(store, cfg, scenario(), mode="precompute")
    assert read_json(store, rkey(summ["hash"], "sites.json"))["start"] == band.tolist()


def test_no_tree_outside_the_district_line(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    cd = dd.cd.copy()
    cd[:, : dd.grid.nx // 2] = False  # the west half becomes "buffer"
    half = dataclasses.replace(dd, cd=cd, extra={})
    for combo in (only("street"), only("public", "private"), ALL_ON):
        full = select_sites(dd, cfg, combo)
        sel = select_sites(half, cfg, combo)
        assert len(sel.idx) and (dd.cand["x"][sel.idx] >= dd.grid.x0 + dd.grid.nx // 2 * dd.grid.cell).all()
        assert (dd.cand["x"][full.idx] < 0).any()  # without the line, trees do go there
    assert in_district(half).sum() < in_district(dd).sum() == len(dd.cand["x"])


def test_selection_keeps_spacing_across_switches(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, ALL_ON)
    x, y = dd.cand["x"][sel.idx], dd.cand["y"][sel.idx]
    d = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    np.fill_diagonal(d, 1e9)
    assert d.min() >= min(cfg["siting"]["spacingM"].values()) - 1e-3


def test_selection_is_deterministic(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    a = select_sites(dd, cfg, ALL_ON)
    b = select_sites(dataclasses.replace(dd, extra={}), cfg, {"paved": 1, "private": 1, "street": 1, "public": 1})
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
    summ = run_all(store, with_goal(cfg, 99), scenario(), mode="precompute")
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
    assert summ["strategies"] == {"on": ["street", "public", "private", "paved"],
                                  "labels": ["Street trees", "Public land", "Backyards and businesses", "Paved ground"]}
    pt, g, t = summ["parts"], summ["goal"], summ["trees"]
    assert t["new"] == sum(t["byTier"].values()) == pt["all"]["trees"]
    assert t["byTier"] == {k: r["trees"] for k, r in pt["switches"].items()} and min(t["byTier"].values()) > 0
    assert g["pct"] == 99 and not g["reached"] and not g["allReaches"]
    assert abs(g["shortByPts"] - (99 - summ["canopy"]["afterPct"])) < 1e-9
    assert summ["engines"]["select"] == "switches-v1"
    wg = summ["whoGroups"]
    assert len(wg["groups"]) == 6 and sum(g["trees"] for g in wg["groups"]) == summ["trees"]["new"]
    assert 0 <= wg["publicShare"] <= 1
    assert summ["canopy"]["todayPct"] < summ["canopy"]["afterPct"] == summ["canopy"]["allPct"]
    assert [n["id"] for n in sh["nearPriority"]] == [c["id"] for c in cfg["priorities"]]
    # the headline of the Priorities step: near any priority place, all of them together
    na = sh["nearAnyPriority"]
    assert na["sidewalkM2"] >= max(n["sidewalkM2"] for n in sh["nearPriority"]) > 0 and na["after"] > na["today"]
    dd = load_district(store, cfg, DID)
    after = read_array(store, rkey(h, "shade_after.u8"), np.uint8)
    assert after.size == len(dd.hours) * len(read_array(store, rkey(h, "shade_pos.u32"), np.uint32))


def test_cached_result_is_not_recomputed_or_overwritten(mini, cfg):
    store, _ = mini
    first = run_all(store, cfg, scenario(), mode="precompute")
    again = run_all(store, cfg, scenario(), mode="interactive")
    assert again["createdAt"] == first["createdAt"] and again["engines"]["heat"] == "standin"


def test_one_switch_reports_what_every_switch_would_add(mini, cfg):
    store, _ = mini
    cfg = with_goal(cfg, 99)
    a = run_all(store, cfg, scenario(strategies=only("street")), mode="precompute")
    t = a["trees"]
    assert t["new"] == t["byTier"]["street"] == a["parts"]["switches"]["street"]["trees"] > 0
    assert t["byTier"]["public"] == t["byTier"]["private"] == 0
    assert a["parts"]["switches"]["private"]["trees"] > 0  # the switches that are off are still reported
    assert a["canopy"]["afterPct"] < a["canopy"]["allPct"] and not a["goal"]["reached"]
    assert a["heat"]["basis"] == "simulated"
    # the lens: shade near each priority is reported for every setting
    assert [n["id"] for n in a["shade"]["nearPriority"]] == [p["id"] for p in cfg["priorities"]]
    assert a["whoGroups"]["publicShare"] == 1.0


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
    sel = select_sites(dd, cfg, ALL_ON)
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
    assert out[-2] == "prebuild: 4 new settings of 16 reachable, 2 failed"
    assert out[-1].startswith("failed: ") and len(out[-1].split()) == 3


def test_reachable_settings(cfg):
    from canopy_pipeline.cli import all_settings

    every = all_settings(cfg, ["202"])
    assert len(every) == 2**4 == 16
    assert sum(sum(sc["strategies"].values()) == 0 for sc in every) == 1  # one of them is the district today
    hashes = {scenario_hash(normalize(sc, cfg)) for sc in every}
    assert len(hashes) == 16
    assert len(all_settings(cfg)) == 48 == len({scenario_hash(sc) for sc in all_settings(cfg)})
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
