"""Load config/app.json (the single source for the switches, land tiers, place types, sizes and engines)."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

# Repo checkout: <root>/pipeline/src/canopy_pipeline/config.py -> <root>/config/app.json.
# In the Lambda image the file is copied next to the package (see pipeline/Dockerfile).
_CANDIDATES = [
    Path(os.environ["CANOPY_CONFIG"]) if os.environ.get("CANOPY_CONFIG") else None,
    Path(__file__).resolve().parent / "app.json",
    Path(__file__).resolve().parents[3] / "config" / "app.json",
]


@lru_cache(maxsize=1)
def load_config() -> dict[str, Any]:
    for p in _CANDIDATES:
        if p is not None and p.is_file():
            return json.loads(p.read_text())
    raise FileNotFoundError("config/app.json not found; set CANOPY_CONFIG")


def district(cfg: dict, district_id: str) -> dict:
    for d in cfg["districts"]:
        if d["id"] == district_id:
            return d
    raise KeyError(f"unknown district {district_id!r}")


def strategy(cfg: dict, strategy_id: str) -> dict:
    for s in cfg["strategies"]:
        if s["id"] == strategy_id:
            return s
    raise KeyError(f"unknown strategy {strategy_id!r}")


def land_class_ids(cfg: dict) -> list[str]:
    return [c["id"] for c in cfg["landClasses"]]


def priority_ids(cfg: dict) -> list[str]:
    """The priorities a board can switch on, in config order."""
    return [p["id"] for p in cfg["priorities"]]


def component_ids(cfg: dict) -> list[str]:
    """The four priority components, in config order (bit k and column k in the district data)."""
    return [p["id"] for p in cfg["priorityComponents"]]


def slider_components(cfg: dict) -> list[list[int]]:
    """For each priority, the indices of the components it gathers."""
    comp = component_ids(cfg)
    return [[comp.index(c) for c in p["components"]] for p in cfg["priorities"]]


def strategy_ids(cfg: dict) -> list[str]:
    return [s["id"] for s in cfg["strategies"]]


def tier_ids(cfg: dict) -> list[str]:
    """The land tiers, in the order sites are taken: street, public, private, paved."""
    return [t["id"] for t in cfg["landTiers"]]


def class_tiers(cfg: dict) -> list[int]:
    """For each land class (config order), the index of its land tier."""
    of = {k: i for i, t in enumerate(cfg["landTiers"]) for k in t["classes"]}
    return [of[c] for c in land_class_ids(cfg)]


def candidate_tiers(cfg: dict, cand: dict):
    """The land tier of each candidate site. A site on paved ground belongs to the paved tier
    (the one with "ground": "paved") whatever its land class; every other site to its class's."""
    import numpy as np

    tier = np.array(class_tiers(cfg), np.int16)[cand["cls"]]
    paved = [i for i, t in enumerate(cfg["landTiers"]) if t.get("ground") == "paved"]
    if paved and "paved" in cand:
        tier = np.where(cand["paved"].astype(bool), paved[0], tier).astype(np.int16)
    return tier


def switch_tiers(cfg: dict) -> dict[str, int]:
    """For each switch (config strategies), the index of the land tier it plants."""
    tiers = tier_ids(cfg)
    return {s["id"]: tiers.index(s["tier"]) for s in cfg["strategies"]}


def size_ids(cfg: dict) -> list[str]:
    return [s["id"] for s in cfg["treeSizes"]]
