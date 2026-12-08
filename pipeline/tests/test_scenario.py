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
    sc = normalize({"district": "202", "strategy": "people-wait", "level": "goal", "priorities": {"stops_sidewalks": 2}}, cfg)
    assert sc["priorities"] == {"homes": 0, "schools_care": 0, "stops_sidewalks": 2}
    assert sc["level"] == "goal"
    assert sc["v"] == cfg["resultsVersion"]


def test_equivalent_requests_share_a_hash(cfg):
    a = normalize({"district": "202", "strategy": "people-wait", "level": "full", "priorities": {"stops_sidewalks": 1}}, cfg)
    b = normalize({"priorities": {"homes": 0, "stops_sidewalks": 1}, "level": "full", "strategy": "people-wait", "district": "202"}, cfg)
    assert scenario_hash(a) == scenario_hash(b)


@pytest.mark.parametrize("raw", [
    {"district": "999", "strategy": "people-wait", "level": "full"},
    {"district": "202", "strategy": "nope", "level": "full"},
    {"district": "202", "strategy": "people-wait"},
    {"district": "202", "strategy": "people-wait", "level": "huge"},
    {"district": "202", "strategy": "people-wait", "level": "full", "priorities": {"bogus": 1}},
    {"district": "202", "strategy": "people-wait", "level": "full", "priorities": {"stops_sidewalks": 3}},
    {"district": "202", "strategy": "people-wait", "level": "full", "priorities": {"stops_sidewalks": 1.5}},
    {"district": "202", "strategy": "people-wait", "level": "full", "priorities": {"stops_sidewalks": "1"}},
    {"district": "202", "strategy": "people-wait", "level": "full", "priorities": {"stops_sidewalks": True}},
    {"district": "202", "strategy": "people-wait", "level": "full", "priorities": []},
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
