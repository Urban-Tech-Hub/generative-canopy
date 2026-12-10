"""Heat plug-ins: felt heat on a 10 m grid, averaged over the heat window (config heatWindow).

The Product Brief's heat layer is Infrared.city standard UTCI, shown as the change from today.
Until that engine is wired the engines here work in relative values (0 = coolest, 1 = hottest
in the district's baseline range); run.heat_stats spreads them over heatDisplay.standinRangeC
so the interface can show degrees and heat-stress bands, labelled synthetic.

    standin    synthetic stand-in for Infrared.City: a fixed function of sun exposure and
               surface mix, smoothed so relief spreads a little beyond the shade itself
    infrared   Infrared.City API. Precompute runs only, behind the quota ledger (ledger.py).

Every stored setting is a full run of one of these engines (there is no estimated heat).

Engines see the scenario through `sun_exp`: per 10 m cell, the share of ground in direct sun
over the window, which is what the shade step changes.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from ..grid import gaussian_blur
from ..store import Store
from .ledger import Ledger, QuotaExceeded  # noqa: F401  (re-exported)

if TYPE_CHECKING:
    from ..district import DistrictData


class PaidApiNotAllowed(PermissionError):
    """Raised when a request that may not spend API quota reaches a paid engine."""


@dataclass
class HeatResult:
    engine: str
    values: np.ndarray  # float32 0..1 per heat cell (dd.heat["cells"] order)
    sun_exp: np.ndarray  # float32 full 10 m grid, the input
    full: np.ndarray  # float32 full 10 m grid of values
    note: str = ""


# --- shared inputs ---------------------------------------------------------------------------
def sun_exposure(dd: DistrictData, win_cells: np.ndarray | None = None, win_delta: np.ndarray | None = None) -> np.ndarray:
    """Share of ground in sun over the window per 10 m cell, after applying a shade change."""
    h = dd.heat
    shade = h["base_shade10"].astype(np.float32).copy()
    if win_cells is not None and len(win_cells):
        f = round(dd.grid10.cell / dd.grid.cell)
        g = dd.grid
        rows, cols = win_cells // g.nx, win_cells % g.nx
        k = (rows // f) * dd.grid10.nx + (cols // f)
        add = np.bincount(k, weights=win_delta, minlength=dd.grid10.size).reshape(dd.grid10.shape)
        n = h["ground_n"].astype(np.float32)
        shade += np.where(n > 0, add / np.maximum(n, 1), 0)
    return np.where(h["ground_n"] > 0, 1 - np.clip(shade, 0, 1), 0).astype(np.float32)


def standin_raw(h: dict, sun_exp: np.ndarray) -> np.ndarray:
    raw = (
        0.50 * sun_exp
        + 0.22 * h["road"]
        + 0.12 * h["imperv"]
        - 0.18 * h["green"]
        + 0.10 * h["bfrac_n"]
        + 0.15 * sun_exp * h["imperv"]
    ).astype(np.float32)
    raw = 0.6 * raw + 0.4 * gaussian_blur(raw, 1.5)
    return raw + h["noise"]


def normalize(h: dict, raw: np.ndarray) -> np.ndarray:
    lo, hi = float(h["lo"]), float(h["hi"])
    return np.clip((raw - lo) / (hi - lo), 0, 1).astype(np.float32)


# --- engines ----------------------------------------------------------------------------------
class HeatEngine:
    name = "base"
    paid = False

    def __init__(self, store: Store, cfg: dict):
        self.store, self.cfg = store, cfg

    def full(self, dd: DistrictData, sun_exp: np.ndarray) -> tuple[np.ndarray, str]:
        raise NotImplementedError

    def run(self, dd: DistrictData, sun_exp: np.ndarray, *, allow_paid: bool = False) -> HeatResult:
        if self.paid and not allow_paid:
            raise PaidApiNotAllowed(f"heat engine {self.name} may only run in operator precompute")
        full, note = self.full(dd, sun_exp)
        cells = dd.heat["cells"].astype(np.int64)
        return HeatResult(self.name, full.reshape(-1)[cells], sun_exp, full, note)


class StandinHeat(HeatEngine):
    name = "standin"

    def full(self, dd, sun_exp):
        return normalize(dd.heat, standin_raw(dd.heat, sun_exp)), "synthetic stand-in for Infrared.City"


class InfraredHeat(HeatEngine):
    """Infrared.City adapter. Wiring only: request/response mapping waits on their API spec.

    The API key is read at call time from SSM Parameter Store (CANOPY_INFRARED_KEY_PARAM), never
    stored in code, config or results. Each call first takes one unit from the monthly quota in
    the ledger; with a budget of 0 (the default in config/app.json) every call is refused.
    """

    name = "infrared"
    paid = True

    def __init__(self, store, cfg, ledger: Ledger | None = None):
        super().__init__(store, cfg)
        self.ledger = ledger

    def _api_key(self) -> str:
        param = os.environ.get("CANOPY_INFRARED_KEY_PARAM")
        if not param:
            raise RuntimeError("CANOPY_INFRARED_KEY_PARAM is not set")
        import boto3

        return boto3.client("ssm").get_parameter(Name=param, WithDecryption=True)["Parameter"]["Value"]

    def full(self, dd, sun_exp):
        from .ledger import ledger_from_env

        ledger = self.ledger or ledger_from_env(self.store)
        ledger.consume("infrared", budget=int(self.cfg["infrared"]["monthlyCallBudget"]))
        _key = self._api_key()
        # TODO(infrared): build the request from the district geometry plus the scenario's trees,
        # submit, poll, and resample their grid to dd.grid10, then normalize to the baseline range.
        raise NotImplementedError("Infrared.City request mapping is pending their API documentation")


ENGINES: dict[str, type[HeatEngine]] = {
    StandinHeat.name: StandinHeat,
    InfraredHeat.name: InfraredHeat,
}


def get_engine(name: str, store: Store, cfg: dict) -> HeatEngine:
    try:
        return ENGINES[name](store, cfg)
    except KeyError:
        raise ValueError(f"unknown heat engine {name!r}; have {sorted(ENGINES)}") from None
