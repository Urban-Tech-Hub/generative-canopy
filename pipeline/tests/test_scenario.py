import json
from pathlib import Path

import pytest
from canopy_pipeline.scenario import (
    ScenarioError,
    canonical_json,
    normalize,
    scenario_hash,
)

VECTORS = Path(__file__).parent / "data" / "scenario_vectors.json"


def test_fills_missing_priorities_with_off(cfg):
    sc = normalize({"district": "202", "strategy": "goal", "priorities": {"stops_sidewalks": 2}}, cfg)
    assert sc == {"v": cfg["resultsVersion"], "district": "202", "strategy": "goal",
                  "priorities": {"homes": 0, "schools_care": 0, "stops_sidewalks": 2}}


def test_equivalent_requests_share_a_hash(cfg):
    a = normalize({"district": "202", "strategy": "goal", "priorities": {"stops_sidewalks": 1}}, cfg)
    b = normalize({"priorities": {"homes": 0, "stops_sidewalks": 1}, "strategy": "goal", "district": "202"}, cfg)
    assert scenario_hash(a) == scenario_hash(b)


@pytest.mark.parametrize("strategy", ["streets", "public"])
def test_sliders_normalize_to_off_where_they_do_not_apply(cfg, strategy):
    hashes = {
        scenario_hash(normalize({"district": "305", "strategy": strategy, "priorities": pr}, cfg))
        for pr in ({}, {"homes": 2}, {"homes": 1, "schools_care": 2, "stops_sidewalks": 1})
    }
    assert len(hashes) == 1
    sc = normalize({"district": "305", "strategy": strategy, "priorities": {"homes": 2}}, cfg)
    assert sc["priorities"] == {"homes": 0, "schools_care": 0, "stops_sidewalks": 0}
    goal = normalize({"district": "305", "strategy": "goal", "priorities": {"homes": 2}}, cfg)
    assert scenario_hash(goal) != scenario_hash(sc)


@pytest.mark.parametrize("raw", [
    {"district": "999", "strategy": "goal"},
    {"district": "202", "strategy": "nope"},
    {"district": "202", "strategy": "people-wait"},  # retired Dec 8, 2026
    {"district": "202"},
    {"district": "202", "strategy": "goal", "priorities": {"bogus": 1}},
    {"district": "202", "strategy": "goal", "priorities": {"stops_sidewalks": 3}},
    {"district": "202", "strategy": "goal", "priorities": {"stops_sidewalks": 1.5}},
    {"district": "202", "strategy": "goal", "priorities": {"stops_sidewalks": "1"}},
    {"district": "202", "strategy": "goal", "priorities": {"stops_sidewalks": True}},
    {"district": "202", "strategy": "goal", "priorities": []},
    {"district": "202", "strategy": "streets", "priorities": {"homes": 3}},  # still validated, then set to 0
    [],
])
def test_rejects_bad_input(cfg, raw):
    with pytest.raises(ScenarioError):
        normalize(raw, cfg)


def test_cross_language_vectors(cfg):
    """The browser (app/src/lib/scenario.test.ts) checks the same file, so both sides hash alike."""
    for v in json.loads(VECTORS.read_text()):
        sc = normalize(v["input"], {**cfg, "resultsVersion": v["resultsVersion"]})
        assert canonical_json(sc) == v["canonical"]
        assert scenario_hash(sc) == v["hash"]
