"""Load config/app.json (the single source for strategies, land tiers, place types, sizes and engines)."""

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
    """The priority sliders a board sees, in config order."""
    return [p["id"] for p in cfg["priorities"]]


def component_ids(cfg: dict) -> list[str]:
    """The four priority components, in config order (bit k and column k in the district data)."""
    return [p["id"] for p in cfg["priorityComponents"]]


def slider_components(cfg: dict) -> list[list[int]]:
    """For each slider, the indices of the components it gathers."""
    comp = component_ids(cfg)
    return [[comp.index(c) for c in p["components"]] for p in cfg["priorities"]]


def priority_weights(cfg: dict, positions: dict[str, int]) -> list[float]:
    """Slider positions (0, 1, 2) -> scoring weights, in slider order."""
    w = [float(p["weight"]) for p in cfg["priorityPositions"]]
    return [w[int(positions.get(pid, 0))] for pid in priority_ids(cfg)]


def strategy_ids(cfg: dict) -> list[str]:
    return [s["id"] for s in cfg["strategies"]]


def tier_ids(cfg: dict) -> list[str]:
    """The land tiers in planting order: street, public, private."""
    return [t["id"] for t in cfg["landTiers"]]


def class_tiers(cfg: dict) -> list[int]:
    """For each land class (config order), the index of its land tier."""
    of = {k: i for i, t in enumerate(cfg["landTiers"]) for k in t["classes"]}
    return [of[c] for c in land_class_ids(cfg)]


def priorities_apply(cfg: dict, strategy_id: str) -> bool:
    return bool(strategy(cfg, strategy_id)["prioritiesApply"])


def preset_positions(cfg: dict, preset_id: str | None = None) -> dict[str, int]:
    pid = preset_id or cfg["defaultPreset"]
    for p in cfg["priorityPresets"]:
        if p["id"] == pid:
            return {k: int(p["positions"].get(k, 0)) for k in priority_ids(cfg)}
    raise KeyError(f"unknown priority preset {pid!r}")


def preset_of(cfg: dict, positions: dict[str, int]) -> str | None:
    """Id of the named preset these positions match, if any."""
    for p in cfg["priorityPresets"]:
        if all(int(p["positions"].get(k, 0)) == int(positions.get(k, 0)) for k in priority_ids(cfg)):
            return p["id"]
    return None


def size_ids(cfg: dict) -> list[str]:
    return [s["id"] for s in cfg["treeSizes"]]
