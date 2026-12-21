"""The placement engines and their registry.

To add one: subclass PlacementEngine in a new module of this package, give it a name, decorate
it with @register, and import the module at the bottom of this file. The contract test
(pipeline/tests/test_placement.py) then runs against it without further changes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import numpy as np

from ..config import candidate_tiers
from .common import eligible, scores, take_in_order

if TYPE_CHECKING:
    from ..district import DistrictData

ENGINES: dict[str, type[PlacementEngine]] = {}
DEFAULT_ENGINE = "switches-v1"


def register(cls: type[PlacementEngine]) -> type[PlacementEngine]:
    if cls.name in ENGINES and ENGINES[cls.name] is not cls:
        raise ValueError(f"placement engine {cls.name!r} is already registered")
    ENGINES[cls.name] = cls
    return cls


class PlacementEngine:
    """Decides, once per district, which candidate sites get a tree when every switch is on.

    name      what config engines.placement and summary.json call the engine. Give a changed
              algorithm a new name (or version suffix), so stored results say what built them.
    params    the engine's own settings: config placement[name], an object, {} when absent.
    """

    name = "base"

    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.params: dict = cfg.get("placement", {}).get(self.name, {})

    def place(self, dd: DistrictData) -> np.ndarray:
        """Indices into dd.cand of the sites that get a tree, each at most once.

        Must be deterministic (the same district and config give the same array) and must keep
        the hard rules of placement.check. Any order; the pipeline does not rely on it."""
        raise NotImplementedError


@register
class SwitchesV1(PlacementEngine):
    """The tool's engine since Dec 8, 2026. One greedy pass over every eligible candidate: land
    tiers in config order (street, public, private, paved), best score first inside a tier,
    ties broken by index. A candidate is kept unless it breaks a hard rule against those
    already kept. Best first leaves gaps too small for another tree, so it plants fewer trees
    than a pass in grid order."""

    name = "switches-v1"

    def place(self, dd: DistrictData) -> np.ndarray:
        cfg = self.cfg
        tier = candidate_tiers(cfg, dd.cand)
        ok = eligible(dd, cfg)
        sc = scores(dd, cfg, ok)
        cand = np.flatnonzero(ok)
        order = cand[np.lexsort((cand, -sc[cand], tier[cand]))]
        return take_in_order(dd, cfg, order)


@register
class UnrankedV0(PlacementEngine):
    """A yardstick, and the shortest example of an engine: the same pass with no score, taking
    eligible candidates in the order they are stored. The sites file stores them row by row,
    so this packs trees in rows: more trees than best first, in spots chosen for nothing but
    their place in the file."""

    name = "unranked-v0"

    def place(self, dd: DistrictData) -> np.ndarray:
        return take_in_order(dd, self.cfg, np.flatnonzero(eligible(dd, self.cfg)))


def get_engine(name: str, cfg: dict) -> PlacementEngine:
    try:
        return ENGINES[name](cfg)
    except KeyError:
        raise ValueError(f"unknown placement engine {name!r}; have {sorted(ENGINES)}") from None


# Import the modules that add engines below this line, for example:
#     from . import my_engine
