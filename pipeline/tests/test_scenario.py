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


def test_quantizes_weights_and_target(cfg):
    sc = normalize({"district": "202", "strategy": "people-wait", "weights": {"bus_stop": 82, "school": 63.9}, "target": 27.26}, cfg)
    assert sc["weights"]["bus_stop"] == 80
    assert sc["weights"]["school"] == 65
    assert sc["weights"]["playground"] == 0  # missing types are zero, so the hash is total
    assert sc["target"] == 275  # tenths of a percent on the 0.5 step
    assert sc["v"] == cfg["resultsVersion"]


def test_equivalent_requests_share_a_hash(cfg):
    a = normalize({"district": "202", "strategy": "people-wait", "weights": {"bus_stop": 81}, "target": 30}, cfg)
    b = normalize({"target": 30.1, "weights": {"bus_stop": 79, "school": 0}, "strategy": "people-wait", "district": "202"}, cfg)
    assert scenario_hash(a) == scenario_hash(b)


@pytest.mark.parametrize("raw", [
    {"district": "999", "strategy": "people-wait", "target": 30},
    {"district": "202", "strategy": "nope", "target": 30},
    {"district": "202", "strategy": "people-wait"},
    {"district": "202", "strategy": "people-wait", "target": 130},
    {"district": "202", "strategy": "people-wait", "target": 30, "weights": {"bogus": 10}},
    {"district": "202", "strategy": "people-wait", "target": 30, "weights": {"bus_stop": "x"}},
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
