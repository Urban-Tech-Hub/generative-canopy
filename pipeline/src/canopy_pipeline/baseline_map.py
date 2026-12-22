"""Today's trees on the map in the horizon year, so that shade and heat can follow the canopy
the model in baseline.py gives (docs/app/todays-trees-model.md).

baseline.py works in areas: so many acres of canopy on each kind of land in the horizon year.
Shade and heat need a map. This module makes one in the simplest way that agrees with those
areas. It is a simulation, not a forecast of any one tree:

    Every tree standing today keeps its place. The crowns on one kind of land are all made
    wider (or narrower) by the same ratio, chosen so that together they cover the area the
    model gives for that kind of land. A tree whose crown widens grows taller by the same
    ratio, up to config/baseline.json map.heightCapM; a tree whose crown narrows keeps its
    height.

The district build (scripts/build_app_data.py) draws these crowns' shadows the same way it
draws today's, and stores the result beside today's shade:

    pipeline-data/<v>/<district>/then.npz   base_sw, base_win as in grid.npz, and the
                                            signature of the settings they were made with

The shade step then adds the new trees to that shade instead of today's, and the heat step
follows from the shade. Canopy gained where no tree stands today (seedlings, trees the City
plants) has no place on this map: it is drawn as wider crowns on the trees that are there.
"""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING

import numpy as np

from . import baseline as baseline_mod
from .grid import Grid
from .shade.geometry import _groups, disc_offsets, stamp_indices
from .store import Store, read_npz

if TYPE_CHECKING:
    from .district import DistrictData

FILE = "then.npz"


def class_factors(b: dict, district_id: str) -> dict[str, float]:
    """Per kind of land: canopy in the horizon year as a multiple of today's (1 where there is
    no canopy today)."""
    rows = baseline_mod.project(b, district_id)["byClass"]
    return {cid: (r["horizon"] / r["today"] if r["today"] > 0 else 1.0) for cid, r in rows.items()}


def covered_cells(grid: Grid, x, y, r) -> int:
    """How many grid cells these crowns cover together, drawn as the shade engine draws them
    (radii rounded as in shade.geometry._groups)."""
    x, y, r = np.asarray(x, float), np.asarray(y, float), np.asarray(r, float)
    if len(x) == 0:
        return 0
    cells = [
        stamp_indices(grid, x[part], y[part], disc_offsets(radius, grid.cell))[0]
        for part, radius, _h in _groups(r, np.full(len(r), 10.0))
    ]
    return len(np.unique(np.concatenate(cells)))


def crown_scale(grid: Grid, x, y, r, factor: float, r_min: float, r_max: float, steps: int = 16) -> float:
    """The ratio by which to widen every crown so that together they cover `factor` times the
    cells they cover now. Crowns overlap, so this is more than the square root of the factor.
    Crown radii stay between r_min and r_max; if that keeps the target out of reach, the
    nearest ratio is returned."""
    r = np.asarray(r, float)
    if len(r) == 0 or abs(factor - 1.0) < 1e-6:
        return 1.0
    target = factor * covered_cells(grid, x, y, r)
    lo, hi = (1.0, 4.0) if factor > 1 else (0.05, 1.0)
    for _ in range(steps):
        mid = (lo + hi) / 2
        if covered_cells(grid, x, y, np.clip(r * mid, r_min, r_max)) < target:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def crowns_then(grid: Grid, trees: dict, cls: np.ndarray, class_ids: list[str], b: dict, district_id: str) -> tuple[dict, list[dict]]:
    """Today's trees (x, y, r, h in meters; cls: each tree's kind of land as an index into
    class_ids) at their simulated size in the horizon year, and a row per kind of land saying
    what was done: (trees {x, y, r, h}, rows)."""
    m = b["map"]
    r_min, r_max = (float(v) for v in m["crownRadiusM"])
    cap = float(m["heightCapM"])
    factors = class_factors(b, district_id)
    r, h = np.asarray(trees["r"], float).copy(), np.asarray(trees["h"], float).copy()
    rows = []
    for k, cid in enumerate(class_ids):
        mine = np.flatnonzero(cls == k)
        f = factors.get(cid, 1.0)
        if not len(mine):
            continue
        x, y = trees["x"][mine], trees["y"][mine]
        s = crown_scale(grid, x, y, r[mine], f, r_min, r_max)
        before = covered_cells(grid, x, y, r[mine])
        r2 = np.clip(r[mine] * s, r_min, r_max)
        if s > 1:  # taller with the wider crown, but not past the cap (or its own height today)
            h[mine] = np.minimum(h[mine] * s, np.maximum(h[mine], cap))
        r[mine] = r2
        after = covered_cells(grid, x, y, r2)
        rows.append({
            "id": cid, "trees": len(mine), "canopyFactor": float(f), "crownRatio": float(s),
            "drawnFactor": float(after / before) if before else 1.0,
        })
    return {"x": trees["x"], "y": trees["y"], "r": r, "h": h}, rows


def signature(cfg: dict, b: dict, district_id: str) -> str:
    """A short name for everything the stored shade of the horizon year depends on, so a file
    made with other settings is never used by mistake."""
    parts = {
        "model": b["model"], "horizonYear": b["horizonYear"], "projection": b["projection"]["method"],
        "plantedShare": b["gain"]["plantedShare"],
        "map": {k: v for k, v in b["map"].items() if not k.startswith("_")},
        "years": [b["measured"]["fromYear"], b["measured"]["toYear"]],
        "measured": b["measured"]["districts"].get(district_id),
        "crown": [cfg["crownShadeFactor"], cfg["crownBaseFraction"]],
    }
    return hashlib.sha1(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]


def key(cfg: dict, district_id: str) -> str:
    return f"pipeline-data/{cfg['dataVersion']}/{district_id}/{FILE}"


def then_base(store: Store, cfg: dict, dd: DistrictData) -> tuple[np.ndarray, np.ndarray] | None:
    """(base_sw, base_win) with today's trees at their size in the horizon year, or None while
    the model is off. Raises if the district has no such file, or one made with other settings."""
    b = baseline_mod.active(cfg)
    if b is None:
        return None
    want = signature(cfg, b, dd.id)
    have = dd.extra.get("then")
    if have is None or have[0] != want:
        k = key(cfg, dd.id)
        if not store.exists(k):
            raise baseline_mod.BaselineError(
                f"district {dd.id} has no shade for today's trees in {b['horizonYear']} ({k}): "
                "run scripts/build_app_data.py --todays-trees"
            )
        z = read_npz(store, k)
        if str(z["signature"]) != want:
            raise baseline_mod.BaselineError(
                f"{k} was made with other settings of config/baseline.json: run scripts/build_app_data.py --todays-trees"
            )
        have = (want, z["base_sw"], z["base_win"])
        dd.extra["then"] = have
    return have[1], have[2]
