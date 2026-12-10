"""Tree placement: from candidate sites to the sites that get a tree.

This is the first of the pipeline's four steps and, like shade and heat, it has a replaceable
engine. The full specification is docs/app/placement-api.md; in short:

    input    one district (DistrictData): the candidate sites in dd.cand, today's canopy, the
             district mask and the 2 m grid, plus config/app.json
    output   the candidate indices that get a tree when every switch is on
    rules    placement.check.problems lists the hard rules; a layout that breaks one fails
    choice   config engines.placement names the engine; ENGINES holds the registered ones

An engine decides the layout once per district, for all land tiers together. A switch then
takes every tree of its tier from that layout (select.select_sites), so a tree stands in the
same place whichever other switches are on. An engine never sees a setting.

    from canopy_pipeline.placement import PlacementEngine, register

    @register
    class MyEngine(PlacementEngine):
        name = "my-engine-v1"

        def place(self, dd):
            ...
            return idx        # indices into dd.cand

Compare engines with `uv run canopy place --district 202`.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from ..config import candidate_tiers
from .check import metrics, problems
from .engines import DEFAULT_ENGINE, ENGINES, PlacementEngine, get_engine, register

if TYPE_CHECKING:
    from ..district import DistrictData

__all__ = [
    "DEFAULT_ENGINE", "ENGINES", "Placement", "PlacementEngine", "PlacementError", "engine_name",
    "get_engine", "metrics", "place_district", "problems", "register",
]


class PlacementError(ValueError):
    """An engine returned a layout that breaks a hard rule."""


@dataclass(frozen=True)
class Placement:
    engine: str  # the engine's name
    idx: np.ndarray  # int64 candidate indices that get a tree with every switch on, sorted by
    # land tier (config order), in the engine's own order inside a tier
    tier: np.ndarray  # int16 land tier of each (index into config landTiers)
    seconds: float  # how long the engine took


def engine_name(cfg: dict, mode: str = "precompute") -> str:
    """The engine config engines.placement names for this mode (precompute builds every stored
    setting; interactive is the dev server's --on-demand mode)."""
    return cfg["engines"].get("placement", {}).get(mode, DEFAULT_ENGINE)


def place_district(dd: DistrictData, cfg: dict, engine: str | None = None) -> Placement:
    """Run an engine on a district, check its layout against the hard rules, and keep the
    result with the district (no setting changes it). Raises PlacementError on a broken rule."""
    name = engine or engine_name(cfg)
    key = "placement:" + json.dumps(
        [name, cfg.get("placement", {}).get(name, {}), cfg["selection"], cfg["siting"], cfg["treeSizes"], cfg["landTiers"]],
        sort_keys=True,
    )
    if key in dd.extra:
        return dd.extra[key]
    t0 = time.perf_counter()
    idx = np.asarray(get_engine(name, cfg).place(dd))
    seconds = time.perf_counter() - t0
    bad = problems(dd, cfg, idx)
    if bad:
        raise PlacementError(f"placement engine {name!r}, district {dd.id}: " + "; ".join(bad))
    idx = idx.astype(np.int64)
    tier = candidate_tiers(cfg, dd.cand)[idx]
    by_tier = np.argsort(tier, kind="stable")  # land tiers in config order; the engine's order inside one
    out = Placement(engine=name, idx=idx[by_tier], tier=tier[by_tier], seconds=seconds)
    dd.extra[key] = out
    return out
