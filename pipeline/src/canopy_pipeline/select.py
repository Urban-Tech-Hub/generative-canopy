"""Strategy + priorities + planting level -> where trees would go.

This is an illustration of what a strategy implies, not a site plan (the tool "does not
choose planting sites"). A strategy is an order of land (config strategies[].landOrder): every
site in its first group of land classes is planted before any site in the next. Inside a group,
sites are ranked by a score with three ingredients:

    shade     new shade the tree would cast on sidewalks that are sunny today (m2-hours)
    priority  closeness to the priorities the board switched on (Off, On, x2)
    heat      how hot its surroundings are today (relative felt heat)

Sites are taken in that order while they keep a minimum spacing and a per-lot cap. The list,
taken to its end, is the full build-out: every plantable site. The planting level decides where
the engine stops: at the first tree that brings district canopy to the citywide goal, or at the
end of the list. Both stops are rules, not invented shares, and the goal level is the top of the
full build-out list. Deterministic: one setting, one layout.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

import numpy as np

from .config import (
    district,
    land_class_ids,
    planting_level,
    priority_weights,
    size_ids,
    slider_components,
)
from .district import DistrictData
from .shade.geometry import disc_offsets


@dataclass
class Selection:
    idx: np.ndarray  # candidate indices planted at this level, in ranked order
    added_cells: int  # new canopy cells inside the district
    canopy_after_pct: float
    full_trees: int  # trees at full build-out (the whole ranked list)
    full_after_pct: float  # canopy at full build-out
    goal_pct: float  # the citywide canopy goal used as a stop
    goal_reached: bool  # whether this selection brings the district to the goal


def land_tiers(cfg: dict, strat: dict) -> np.ndarray:
    """Per land class, the position of its group in the strategy's land order (-1: never planted)."""
    classes = land_class_ids(cfg)
    tier = np.full(len(classes), -1, np.int16)
    for t, group in enumerate(strat["landOrder"]):
        for k in group:
            tier[classes.index(k)] = t
    return tier


def scores(dd: DistrictData, cfg: dict, strat: dict, positions: dict[str, int]) -> np.ndarray:
    """Score per candidate, used to rank sites inside one group of the strategy's land order."""
    c = dd.cand
    gain = c["gain"].astype(np.float32)
    ref = np.percentile(gain, 95) if len(gain) else 1.0
    shade = np.clip(gain / max(ref, 1e-6), 0, 1)

    w = np.array(priority_weights(cfg, positions), np.float32)
    if w.sum() > 0:
        # a site counts for a slider by its closest member component
        prox = np.stack([c["prox"][:, m].max(axis=1) for m in slider_components(cfg)], axis=1).astype(np.float32) / 255.0
        prio = prox @ w / w.sum()
    else:
        prio = np.zeros(len(gain), np.float32)

    heat = c["heat"].astype(np.float32) / 255.0
    s = strat["score"]
    return s["shade"] * shade + s["priority"] * prio + s["heat"] * heat


def ranked_sites(dd: DistrictData, cfg: dict, strat: dict, positions: dict[str, int]) -> tuple[np.ndarray, np.ndarray]:
    """The full build-out in the strategy's order: (candidate indices in planting order, cumulative
    new canopy cells inside the district after each one)."""
    c = dd.cand
    grid = dd.grid

    sc = scores(dd, cfg, strat, positions)
    tier = land_tiers(cfg, strat)[c["cls"]]
    eligible = np.flatnonzero(tier >= 0)
    # the strategy's land groups in order, best score first inside a group; ties broken by index
    # so results are reproducible
    order = eligible[np.lexsort((eligible, -sc[eligible], tier[eligible]))]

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
    cum: list[int] = []
    added = 0
    xs, ys, cls, size, lot = c["x"], c["y"], c["cls"], c["size"], c["lot"]

    for i in order:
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
        cum.append(added)
        taken[(bx, by)].append((x, y, sp))
        if lid >= 0:
            per_lot[lid] += 1

    return np.array(chosen, np.int64), np.array(cum, np.int64)


def trees_to_goal(cum: np.ndarray, today_cells: float, district_cells: int, goal_pct: float) -> int:
    """How many trees of the ranked list bring district canopy to the goal: the first tree that
    reaches it is the last one planted. Every site if the goal is out of reach, none if it is
    already met."""
    need = goal_pct / 100.0 * district_cells - today_cells
    if need <= 0:
        return 0
    return min(len(cum), int(np.searchsorted(cum, need - 1e-6, side="left")) + 1)


def select_sites(dd: DistrictData, cfg: dict, strat: dict, positions: dict[str, int], level: str) -> Selection:
    order, cum = ranked_sites(dd, cfg, strat, positions)
    n_full = len(order)
    # today's canopy exactly as the summary reports it (canopy.todayPct), not rounded to whole cells,
    # so the after-figure never reads below it and equals it when no tree is added
    today_pct = dd.canopy_today_pct
    today_cells = today_pct / 100 * dd.cd_cells
    goal = float(district(cfg, dd.id)["canopyGoal"]["pct"])
    stop = planting_level(cfg, level)["stop"]
    k = trees_to_goal(cum, today_cells, dd.cd_cells, goal) if stop == "canopyGoal" else n_full
    added = int(cum[k - 1]) if k else 0
    full_added = int(cum[-1]) if n_full else 0
    after = today_pct + 100.0 * added / dd.cd_cells
    return Selection(
        idx=order[:k],
        added_cells=added,
        canopy_after_pct=after,
        full_trees=n_full,
        full_after_pct=today_pct + 100.0 * full_added / dd.cd_cells,
        goal_pct=goal,
        goal_reached=after >= goal - 1e-9,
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
