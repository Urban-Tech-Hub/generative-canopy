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
from canopy_pipeline.select import select_sites
from canopy_pipeline.store import read_array, read_json
from canopy_pipeline.whoplants import who_plants

from .conftest import DID, scenario


def test_selection_reaches_target(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, strategy(cfg, "people-wait"), {"bus_stop": 80}, 5.0)
    assert sel.reached and sel.canopy_after_pct >= 5.0
    assert sel.canopy_after_pct < 6.0  # stops once the target is met


def test_streets_first_only_plants_streets(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, strategy(cfg, "streets-first"), {}, 50.0)
    street = [c["id"] for c in cfg["landClasses"]].index("street")
    assert len(sel.idx) and (dd.cand["cls"][sel.idx] == street).all()
    assert not sel.reached  # 50% is beyond what the streets can hold: reported as a shortfall


def test_selection_keeps_spacing(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    sel = select_sites(dd, cfg, strategy(cfg, "people-wait"), {}, 40.0)
    x, y = dd.cand["x"][sel.idx], dd.cand["y"][sel.idx]
    d = np.hypot(x[:, None] - x[None, :], y[:, None] - y[None, :])
    np.fill_diagonal(d, 1e9)
    assert d.min() >= min(cfg["siting"]["spacingM"].values()) - 1e-3


def test_priority_weight_pulls_trees_toward_place(mini, cfg):
    store, _ = mini
    dd = load_district(store, cfg, DID)
    st = strategy(cfg, "people-wait")
    near = select_sites(dd, cfg, st, {"bus_stop": 100}, 3.0)
    none = select_sites(dd, cfg, st, {}, 3.0)
    dist = lambda s: np.hypot(dd.cand["x"][s.idx] + 40, dd.cand["y"][s.idx] + 40).mean()
    assert dist(near) < dist(none)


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
    assert summ["heat"]["meanAfter"] < summ["heat"]["meanToday"]  # more shade, cooler
    assert summ["engines"]["heat"] == "standin"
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
    for t in (3, 6, 9):
        run_all(store, cfg, scenario(target=t), mode="precompute")
    model = train(store, cfg, DID)
    assert model["r2"] > 0.9 and len(model["trainedOn"]) == 3
    dd = load_district(store, cfg, DID)
    eng = get_engine("surrogate", store, cfg)
    base = eng.run(dd, sun_exposure(dd))
    assert np.allclose(base.full, dd.heat["base_value"], atol=1e-5)  # no change in, no change out
    summ = run_all(store, cfg, scenario(target=4.5), mode="interactive")
    assert summ["engines"]["heat"] == "surrogate"
    assert summ["heat"]["meanAfter"] < summ["heat"]["meanToday"]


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
    sel = select_sites(dd, cfg, strategy(cfg, "public-land"), {}, 20.0)
    rows = who_plants(dd, cfg, sel.idx)
    assert all(r["owners"] == [] for r in rows)
    on = {**cfg, "ownerNaming": {"enabled": True, "minSites": 1}}
    rows = {r["id"]: r for r in who_plants(dd, on, sel.idx)}
    # parks map to "streets and parks", which never names owners; homes never do either
    assert rows["streets_parks"]["owners"] == [] and rows["homes"]["owners"] == []
    assert sum(r["trees"] for r in rows.values()) == len(sel.idx)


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
