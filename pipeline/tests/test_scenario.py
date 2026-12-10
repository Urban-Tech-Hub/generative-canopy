import json
from pathlib import Path

import pytest
from canopy_pipeline.scenario import (
    ScenarioError,
    all_combinations,
    canonical_json,
    normalize,
    scenario_hash,
)

VECTORS = Path(__file__).parent / "data" / "scenario_vectors.json"


def test_a_switch_left_out_is_off(cfg):
    sc = normalize({"district": "202", "strategies": {"public": 1}}, cfg)
    assert sc == {"v": cfg["resultsVersion"], "district": "202",
                  "strategies": {"street": 0, "public": 1, "private": 0, "paved": 0}}
    assert normalize({"district": "202"}, cfg)["strategies"] == {"street": 0, "public": 0, "private": 0, "paved": 0}


def test_equivalent_requests_share_a_hash(cfg):
    a = normalize({"district": "202", "strategies": {"street": 1}}, cfg)
    b = normalize({"strategies": {"private": 0, "street": 1, "public": 0}, "district": "202"}, cfg)
    assert scenario_hash(a) == scenario_hash(b)


def test_every_combination_is_its_own_setting(cfg):
    combos = all_combinations(cfg)
    assert len(combos) == 16 and combos[0] == {"street": 0, "public": 0, "private": 0, "paved": 0}
    hashes = {scenario_hash(normalize({"district": "305", "strategies": c}, cfg)) for c in combos}
    assert len(hashes) == 16


@pytest.mark.parametrize("raw", [
    {"district": "999", "strategies": {"street": 1}},
    {"strategies": {"street": 1}},
    {"district": "202", "strategies": {"bogus": 1}},
    {"district": "202", "strategies": {"street": 2}},
    {"district": "202", "strategies": {"street": 0.5}},
    {"district": "202", "strategies": {"street": "1"}},
    {"district": "202", "strategies": {"street": True}},
    {"district": "202", "strategies": ["street"]},
    {"district": "202", "strategy": "goal"},  # the cumulative strategies were retired Dec 8, 2026
    {"district": "202", "strategies": {"street": 1}, "priorities": {"homes": 2}},  # so were the sliders
    [],
])
def test_rejects_bad_input(cfg, raw):
    with pytest.raises(ScenarioError):
        normalize(raw, cfg)


def test_cross_language_vectors(cfg):
    """The browser (app/src/lib/scenario.test.ts) checks the same file, so both sides hash alike."""
    vectors = json.loads(VECTORS.read_text())
    assert len(vectors) >= 4
    for v in vectors:
        sc = normalize(v["input"], {**cfg, "resultsVersion": v["resultsVersion"]})
        assert canonical_json(sc) == v["canonical"]
        assert scenario_hash(sc) == v["hash"]
