"""Strategy + priorities + canopy target -> where trees would go.

This is an illustration of what a strategy implies, not a site plan (the tool "does not
choose planting sites"). Each candidate site gets a score from three ingredients, weighted by
the strategy and scaled by how eligible its land class is under that strategy:

    shade     new shade the tree would cast on sidewalks that are sunny today (m2-hours)
    priority  closeness to the priority places the user weighted (bus stops, schools, ...)
    heat      how hot its surroundings are today (relative felt heat)

Sites are then taken best-first, keeping a minimum spacing and a per-lot cap, and adding each
tree's mature crown to the canopy map until the district reaches the canopy target (or the
strategy runs out of eligible sites, which is reported as a shortfall).
"""

from __future__ import annotations

import math
from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .config import land_class_ids, priority_ids, size_ids
from .district import DistrictData
from .shade.geometry import disc_offsets


@dataclass
class Selection:
    idx: np.ndarray  # candidate indices, in selection order
    added_cells: int  # new canopy cells inside the district
    need_cells: int
    reached: bool
    canopy_after_pct: float


def scores(dd: DistrictData, cfg: dict, strat: dict, weights: dict[str, int]) -> np.ndarray:
    """Score per candidate (0 where the strategy does not plant)."""
    c = dd.cand
    classes = land_class_ids(cfg)
    elig = np.array([float(strat["eligible"].get(k, 0.0)) for k in classes], np.float32)[c["cls"]]

    gain = c["gain"].astype(np.float32)
    ref = np.percentile(gain[elig > 0], 95) if (elig > 0).any() else 1.0
    shade = np.clip(gain / max(ref, 1e-6), 0, 1)

    w = np.array([weights.get(p, 0) for p in priority_ids(cfg)], np.float32)
    prio = (c["prox"].astype(np.float32) / 255.0) @ w / w.sum() if w.sum() > 0 else np.zeros(len(gain), np.float32)

    heat = c["heat"].astype(np.float32) / 255.0
    s = strat["score"]
    return elig * (s["shade"] * shade + s["priority"] * prio + s["heat"] * heat)


def select_sites(dd: DistrictData, cfg: dict, strat: dict, weights: dict[str, int], target_pct: float) -> Selection:
    c = dd.cand
    grid = dd.grid
    today_cells = round(dd.canopy_today_pct / 100 * dd.cd_cells)
    need = max(0, math.ceil(target_pct / 100 * dd.cd_cells) - today_cells)

    sc = scores(dd, cfg, strat, weights)
    eligible = np.flatnonzero(sc > 0)
    # best first; ties broken by index so results are reproducible
    order = eligible[np.lexsort((eligible, -sc[eligible]))]

    classes = land_class_ids(cfg)
    sizes = cfg["treeSizes"]
    discs = [disc_offsets(s["crownDiameterM"] / 2, grid.cell) for s in sizes]
    spacing_cfg = cfg["siting"]["spacingM"]
    spacing = np.array([spacing_cfg.get(k, spacing_cfg["default"]) for k in classes], np.float32)
    caps_cfg = cfg["siting"]["maxPerLot"]
    caps = np.array([caps_cfg.get(k, 10**9) for k in classes], np.int64)
    bucket = float(max(spacing.max(), 1.0))

    canopy = dd.canopy.reshape(-1).copy()
    cd = dd.cd.reshape(-1)
    taken: dict[tuple[int, int], list[tuple[float, float, float]]] = defaultdict(list)
    per_lot: dict[int, int] = defaultdict(int)
    chosen: list[int] = []
    added = 0
    xs, ys, cls, size, lot = c["x"], c["y"], c["cls"], c["size"], c["lot"]

    for i in order:
        if added >= need:
            break
        x, y, k = float(xs[i]), float(ys[i]), int(cls[i])
        sp = float(spacing[k])
        bx, by = int(x // bucket), int(y // bucket)
        clash = False
        for gx in (bx - 1, bx, bx + 1):
            for gy in (by - 1, by, by + 1):
                for ox, oy, osp in taken.get((gx, gy), ()):
                    if (ox - x) ** 2 + (oy - y) ** 2 < max(sp, osp) ** 2:
                        clash = True
                        break
                if clash:
                    break
            if clash:
                break
        if clash:
            continue
        lid = int(lot[i])
        if lid >= 0 and per_lot[lid] >= caps[k]:
            continue
        dr, dc = discs[int(size[i])]
        col, row = grid.col_row(x, y)
        rows, cols = row + dr, col + dc
        ok = (rows >= 0) & (rows < grid.ny) & (cols >= 0) & (cols < grid.nx)
        flat = rows[ok] * grid.nx + cols[ok]
        fresh = flat[~canopy[flat]]
        if len(fresh) < 0.25 * len(flat):
            continue  # mostly under existing canopy: adds little shade or canopy
        canopy[fresh] = True
        added += int(cd[fresh].sum())
        chosen.append(int(i))
        taken[(bx, by)].append((x, y, sp))
        if lid >= 0:
            per_lot[lid] += 1

    after_pct = 100.0 * (today_cells + added) / dd.cd_cells
    return Selection(
        idx=np.array(chosen, np.int64),
        added_cells=added,
        need_cells=need,
        reached=added >= need,
        canopy_after_pct=after_pct,
    )


def site_table(dd: DistrictData, cfg: dict, sel: Selection) -> dict:
    """Compact columnar description of the selected trees, for the browser."""
    c = dd.cand
    i = sel.idx
    sizes = cfg["treeSizes"]
    return {
        "n": len(i),
        # decimeters in the district frame (see meta.json origin)
        "x": np.round(c["x"][i] * 10).astype(int).tolist(),
        "y": np.round(c["y"][i] * 10).astype(int).tolist(),
        "cls": c["cls"][i].astype(int).tolist(),
        "size": c["size"][i].astype(int).tolist(),
        "classes": land_class_ids(cfg),
        "sizes": size_ids(cfg),
        "crownDiameterM": [s["crownDiameterM"] for s in sizes],
        "heightM": [s["heightM"] for s in sizes],
    }
