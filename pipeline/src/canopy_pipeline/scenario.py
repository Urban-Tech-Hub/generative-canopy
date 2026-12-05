"""Scenario normalization and content hashing.

A scenario's results live at results/<hash>/ and are served as static files by CloudFront, so
the browser computes the same hash (app/src/lib/scenario.ts) and asks for the file before it
ever calls the API. Both sides must therefore produce byte-identical canonical JSON:

* integers only (weights 0-100 on the weight step, target in tenths of a percent);
* keys sorted, no whitespace, ASCII.

The hash covers what was asked plus resultsVersion, not which engine answered: a precomputed
result (from the real heat model) and a surrogate result for the same request share a key, and
precomputed results are never overwritten. Bump resultsVersion in config/app.json to invalidate.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from .config import load_config, priority_ids

HASH_LEN = 16


class ScenarioError(ValueError):
    pass


def normalize(raw: dict[str, Any], cfg: dict | None = None) -> dict[str, Any]:
    """Validate and quantize a scenario request. Raises ScenarioError on bad input."""
    cfg = cfg or load_config()
    if not isinstance(raw, dict):
        raise ScenarioError("scenario must be an object")

    district = str(raw.get("district", ""))
    if district not in {d["id"] for d in cfg["districts"]}:
        raise ScenarioError(f"unknown district {district!r}")
    strategy = str(raw.get("strategy", ""))
    if strategy not in {s["id"] for s in cfg["strategies"]}:
        raise ScenarioError(f"unknown strategy {strategy!r}")

    step = int(cfg["weightStep"])
    weights_in = raw.get("weights") or {}
    if not isinstance(weights_in, dict):
        raise ScenarioError("weights must be an object")
    unknown = set(weights_in) - set(priority_ids(cfg))
    if unknown:
        raise ScenarioError(f"unknown priority types {sorted(unknown)}")
    weights = {}
    for pid in priority_ids(cfg):
        v = weights_in.get(pid, 0)
        try:
            v = float(v)
        except (TypeError, ValueError):
            raise ScenarioError(f"weight {pid} must be a number") from None
        v = min(100.0, max(0.0, v))
        weights[pid] = int(round(v / step) * step)

    try:
        target = float(raw.get("target"))
    except (TypeError, ValueError):
        raise ScenarioError("target (canopy percent) is required") from None
    if not 0 <= target <= 100:
        raise ScenarioError("target must be a percentage")
    tstep = float(cfg["targetStepPct"])
    target_tenths = round(round(target / tstep) * tstep * 10)

    return {
        "v": cfg["resultsVersion"],
        "district": district,
        "strategy": strategy,
        "weights": weights,
        "target": target_tenths,
    }


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def scenario_hash(normalized: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(normalized).encode()).hexdigest()[:HASH_LEN]


def is_hash(s: str) -> bool:
    return len(s) == HASH_LEN and all(c in "0123456789abcdef" for c in s)


def target_pct(normalized: dict[str, Any]) -> float:
    return normalized["target"] / 10.0
