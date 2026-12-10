"""Setting normalization and content hashing.

A setting is what a board chooses: a district and, for each switch (config strategies: street
trees, public land, backyards and businesses, paved ground), on or off. Every combination is a
setting, including none (the district today): 2^4 = 16 per district. The priorities are not
part of a setting: they are a lens in the browser and never change where trees go. Neither is
the placement engine: it is fixed by config, and a change to it needs a new resultsVersion.

A setting's results live at results/<hash>/ and are served as static files, so the browser
computes the same hash (app/src/lib/scenario.ts) and asks for the file directly. Both sides must
therefore produce byte-identical canonical JSON:

* an object with exactly the keys district, strategies, v;
* strategies holds every switch id from config strategies, with an integer 0 or 1;
* keys sorted at every level, no whitespace (separators "," and ":"), ASCII only.

    {"district":"202","strategies":{"paved":0,"private":0,"public":1,"street":1},"v":"r8"}

hash = the first 16 hex characters of SHA-256 over those bytes. Bump resultsVersion in
config/app.json to invalidate stored results; they are never overwritten.
"""

from __future__ import annotations

import hashlib
import itertools
import json
from typing import Any

from .config import load_config, strategy_ids

HASH_LEN = 16


class ScenarioError(ValueError):
    pass


def normalize(raw: dict[str, Any], cfg: dict | None = None) -> dict[str, Any]:
    """Validate a setting. Raises ScenarioError on bad input; nothing is rounded or guessed.
    A switch left out is off."""
    cfg = cfg or load_config()
    if not isinstance(raw, dict):
        raise ScenarioError("setting must be an object")
    unknown = set(raw) - {"district", "strategies", "v"}
    if unknown:
        raise ScenarioError(f"unknown keys {sorted(unknown)}")

    district = str(raw.get("district", ""))
    if district not in {d["id"] for d in cfg["districts"]}:
        raise ScenarioError(f"unknown district {district!r}")

    sin = raw.get("strategies", {})
    if not isinstance(sin, dict):
        raise ScenarioError("strategies must be an object")
    ids = strategy_ids(cfg)
    unknown = set(sin) - set(ids)
    if unknown:
        raise ScenarioError(f"unknown strategies {sorted(unknown)}")
    strategies = {}
    for sid in ids:
        v = sin.get(sid, 0)
        if isinstance(v, bool) or not isinstance(v, int) or v not in (0, 1):
            raise ScenarioError(f"strategy {sid} must be 0 (off) or 1 (on)")
        strategies[sid] = v

    return {"v": cfg["resultsVersion"], "district": district, "strategies": strategies}


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def scenario_hash(normalized: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_json(normalized).encode()).hexdigest()[:HASH_LEN]


def is_hash(s: str) -> bool:
    return len(s) == HASH_LEN and all(c in "0123456789abcdef" for c in s)


def all_combinations(cfg: dict) -> list[dict[str, int]]:
    """Every combination of the switches, none first (2^4 = 16 with four switches)."""
    ids = strategy_ids(cfg)
    return [dict(zip(ids, combo, strict=True)) for combo in itertools.product((0, 1), repeat=len(ids))]


def all_settings(cfg: dict, districts: list[str] | None = None) -> list[dict]:
    """Every setting a board can reach, normalized: 16 per district, 48 for three districts."""
    out = []
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        out += [normalize({"district": d["id"], "strategies": c}, cfg) for c in all_combinations(cfg)]
    return out
