"""Setting normalization and content hashing.

A setting is what a board chooses: district, canopy strategy, planting level and the position
(0, 1 or 2) of each priority slider. Every input is a discrete choice, so every setting can be
built ahead: 4 strategies x 2 levels x 3^3 priority settings = 216 per district.

A setting's results live at results/<hash>/ and are served as static files, so the browser
computes the same hash (app/src/lib/scenario.ts) and asks for the file directly. Both sides must
therefore produce byte-identical canonical JSON:

* strings and integers only (priority positions 0, 1, 2);
* keys sorted, no whitespace, ASCII.

The hash covers what was asked plus resultsVersion, not which engine answered: a simulated
result and an estimated one for the same setting share a key, and stored results are never
overwritten. Bump resultsVersion in config/app.json to invalidate.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from typing import Any

from .config import level_ids, load_config, priority_ids

HASH_LEN = 16


class ScenarioError(ValueError):
    pass


def normalize(raw: dict[str, Any], cfg: dict | None = None) -> dict[str, Any]:
    """Validate a setting. Raises ScenarioError on bad input; nothing is rounded or guessed."""
    cfg = cfg or load_config()
    if not isinstance(raw, dict):
        raise ScenarioError("setting must be an object")

    district = str(raw.get("district", ""))
    if district not in {d["id"] for d in cfg["districts"]}:
        raise ScenarioError(f"unknown district {district!r}")
    strategy = str(raw.get("strategy", ""))
    if strategy not in {s["id"] for s in cfg["strategies"]}:
        raise ScenarioError(f"unknown strategy {strategy!r}")
    level = str(raw.get("level", ""))
    if level not in level_ids(cfg):
        raise ScenarioError(f"level must be one of {level_ids(cfg)}")

    pin = raw.get("priorities", {})
    if not isinstance(pin, dict):
        raise ScenarioError("priorities must be an object")
    unknown = set(pin) - set(priority_ids(cfg))
    if unknown:
        raise ScenarioError(f"unknown priority components {sorted(unknown)}")
    n = len(cfg["priorityPositions"])
    priorities = {}
    for pid in priority_ids(cfg):
        v = pin.get(pid, 0)
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v < n:
            raise ScenarioError(f"priority {pid} must be a position from 0 to {n - 1}")
        priorities[pid] = v

    return {
        "v": cfg["resultsVersion"],
        "district": district,
        "strategy": strategy,
        "level": level,
        "priorities": priorities,
    }


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def scenario_hash(normalized: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(normalized).encode()).hexdigest()[:HASH_LEN]


def is_hash(s: str) -> bool:
    return len(s) == HASH_LEN and all(c in "0123456789abcdef" for c in s)


def all_priority_settings(cfg: dict) -> list[dict[str, int]]:
    """Every combination of slider positions (3^3 = 27 with three sliders)."""
    ids = priority_ids(cfg)
    n = len(cfg["priorityPositions"])
    return [dict(zip(ids, combo, strict=True)) for combo in itertools.product(range(n), repeat=len(ids))]
