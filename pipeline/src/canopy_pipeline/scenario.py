"""Setting normalization and content hashing.

A setting is what a board chooses: district, canopy strategy (streets | public | goal) and the
position (0, 1 or 2) of each priority slider. The sliders only apply to the 'goal' strategy
(config strategies[].prioritiesApply); for the others every position is normalized to 0, so each
has exactly one setting per district: 1 + 1 + 3^3 = 29 per district.

A setting's results live at results/<hash>/ and are served as static files, so the browser
computes the same hash (app/src/lib/scenario.ts) and asks for the file directly. Both sides must
therefore produce byte-identical canonical JSON:

* an object with exactly the keys district, priorities, strategy, v;
* priorities holds every slider id from config priorities, with an integer 0, 1 or 2
  (all 0 when the strategy's prioritiesApply is false);
* keys sorted at every level, no whitespace (separators "," and ":"), ASCII only.

    {"district":"202","priorities":{"homes":0,"schools_care":0,"stops_sidewalks":0},"strategy":"streets","v":"r5"}

hash = the first 16 hex characters of SHA-256 over those bytes. Bump resultsVersion in
config/app.json to invalidate stored results; they are never overwritten.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from typing import Any

from .config import load_config, priority_ids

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
    if not next(s for s in cfg["strategies"] if s["id"] == strategy)["prioritiesApply"]:
        priorities = dict.fromkeys(priorities, 0)  # the sliders change nothing here: one setting

    return {"v": cfg["resultsVersion"], "district": district, "strategy": strategy, "priorities": priorities}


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


def all_settings(cfg: dict, districts: list[str] | None = None) -> list[dict]:
    """Every setting a board can reach, normalized: per district one for each strategy whose
    sliders do not apply and 3^3 = 27 for 'goal' (29 per district, 87 for three districts)."""
    out = []
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        for s in cfg["strategies"]:
            prs = all_priority_settings(cfg) if s["prioritiesApply"] else [dict.fromkeys(priority_ids(cfg), 0)]
            out += [normalize({"district": d["id"], "strategy": s["id"], "priorities": pr}, cfg) for pr in prs]
    return out
