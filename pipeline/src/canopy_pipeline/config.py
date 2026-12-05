"""Load config/app.json (the single source for strategies, place types, sizes and engines)."""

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
    return [p["id"] for p in cfg["priorityTypes"]]


def size_ids(cfg: dict) -> list[str]:
    return [s["id"] for s in cfg["treeSizes"]]
