"""Per-district inputs the pipeline reads, built by scripts/build_app_data.py.

pipeline-data/<v>/<district>/
    grid.npz        2 m grid: ground, district mask, today's canopy, sidewalk cells and their
                    baseline shade per hour, baseline shade over the heat window, priority masks
    heat.npz        10 m grid: static surface features, baseline heat, normalization
    candidates.npz  possible planting sites with their scores' ingredients
    owners.json     names of public/institutional owners (no private owners are ever stored)
    then.npz        base_sw and base_win again, with today's trees at their simulated size in
                    the horizon year (canopy_pipeline.baseline_map); read only with config
                    baseline.model on
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

import numpy as np

from .grid import Grid
from .shade.geometry import Sun
from .store import Store, read_json, read_npz

_CACHE: dict[tuple[int, str, str], DistrictData] = {}
_LOCK = threading.Lock()


@dataclass
class DistrictData:
    id: str
    meta: dict
    grid: Grid
    grid10: Grid
    hours: list[int]
    win_hours: list[int]
    suns: list[Sun]
    ground: np.ndarray  # bool [ny, nx]
    cd: np.ndarray  # bool [ny, nx], inside the community district (not the buffer)
    canopy: np.ndarray  # bool [ny, nx], today's canopy (TNC/UVM 2021)
    sw_cells: np.ndarray  # uint32 sorted flat indices of sidewalk cells
    sw_near: np.ndarray  # uint8 bitfield per sidewalk cell: bit k = near priority type k
    base_sw: np.ndarray  # uint8 [hours, n_sw] baseline shade 0..255
    base_win: np.ndarray  # uint8 [win_hours, ny, nx] baseline shade over the heat window
    heat: dict[str, np.ndarray]
    cand: dict[str, np.ndarray]
    owners: list[str]
    extra: dict = field(default_factory=dict)  # engine caches

    @property
    def cell_area(self) -> float:
        return self.grid.cell**2

    @property
    def cd_cells(self) -> int:
        return int(self.meta["stats"]["cdCells"])

    @property
    def canopy_today_pct(self) -> float:
        return float(self.meta["stats"]["canopyPct"])


def prefix(cfg: dict, district_id: str) -> str:
    return f"pipeline-data/{cfg['dataVersion']}/{district_id}/"


def load_district(store: Store, cfg: dict, district_id: str) -> DistrictData:
    key = (id(store), cfg["dataVersion"], district_id)
    with _LOCK:
        if key in _CACHE:
            return _CACHE[key]
    p = prefix(cfg, district_id)
    g = read_npz(store, p + "grid.npz")
    h = read_npz(store, p + "heat.npz")
    c = read_npz(store, p + "candidates.npz")
    meta = read_json(store, p + "meta.json")
    owners = read_json(store, p + "owners.json")
    grid = Grid.from_dict(meta["grid2"])
    grid10 = Grid.from_dict(meta["grid10"])
    win = [hh for hh in cfg["hours"] if cfg["heatWindow"]["from"] <= hh <= cfg["heatWindow"]["to"]]
    dd = DistrictData(
        id=district_id,
        meta=meta,
        grid=grid,
        grid10=grid10,
        hours=list(cfg["hours"]),
        win_hours=win,
        suns=[Sun(s["elevation"], s["azimuth"]) for s in meta["sun"]],
        ground=g["ground"].astype(bool),
        cd=g["cd"].astype(bool),
        canopy=g["canopy"].astype(bool),
        sw_cells=g["sw_cells"].astype(np.uint32),
        sw_near=g["sw_near"].astype(np.uint8),
        base_sw=g["base_sw"],
        base_win=g["base_win"],
        heat=h,
        cand=c,
        owners=owners,
    )
    with _LOCK:
        _CACHE[key] = dd
    return dd


def clear_cache() -> None:
    with _LOCK:
        _CACHE.clear()
