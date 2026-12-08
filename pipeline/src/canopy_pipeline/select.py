"""Strategy + priorities -> where trees would go.

This is an illustration of what a strategy implies, not a site plan (the tool "does not
choose planting sites"). Every strategy plants land in one fixed order of tiers (config
landTiers): street sites, then public land, then private land. A strategy covers a prefix of
that order (strategies[].land) and plants all of it, except 'goal', which adds private sites only
until district canopy reaches the goal (strategies[].stop = canopyGoal).

Inside a tier, sites are ranked by a score (config selection.score):

    shade     new shade the tree would cast on sidewalks that are sunny today (m2-hours)
    priority  closeness to the priorities the board switched on (Off, On, x2); private tier only
    heat      how hot its surroundings are today (relative felt heat)

Street and public sites use fixed weights (shade and heat, never the sliders), so the greedy
pass over them is the same for every setting: the trees of 'streets' are a prefix of those of
'public', which are exactly the street and public trees of every 'goal' setting. With every
slider Off, private sites are ranked by shade and heat alone too.

Sites are taken in that order while they keep a minimum spacing and a per-lot cap. Only sites
inside the district line are eligible, so no tree is placed or counted in the 300 m buffer.
Deterministic: one setting, one layout.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from .config import (
    class_tiers,
    district,
    land_class_ids,
    preset_positions,
    priority_weights,
    size_ids,
    slider_components,
    strategy,
    tier_ids,
)
from .district import DistrictData
from .shade.geometry import disc_offsets


@dataclass
class Selection:
    idx: np.ndarray  # candidate indices planted by this strategy, in ranked order
    added_cells: int  # new canopy cells inside the district
    canopy_after_pct: float
    goal_pct: float  # the canopy goal used as the stop of 'goal'
    goal_reached: bool  # whether this selection brings the district to the goal
    ladder: dict = field(default_factory=dict)  # every strategy's rung, see ladder()


def in_district(dd: DistrictData) -> np.ndarray:
    """Per candidate, whether it stands inside the district line (not in the buffer around it)."""
    c = dd.cand
    col, row = dd.grid.col_row(c["x"], c["y"])
    ok = (row >= 0) & (row < dd.grid.ny) & (col >= 0) & (col < dd.grid.nx)
    out = np.zeros(len(col), bool)
    out[ok] = dd.cd[row[ok], col[ok]]
    return out


def scores(dd: DistrictData, cfg: dict, positions: dict[str, int], tier: np.ndarray, eligible: np.ndarray) -> np.ndarray:
    """Score per candidate, used to rank sites inside one land tier. The priority term (with the
    slider weights) only counts on private land; street and public sites have fixed weights."""
    c = dd.cand
    gain = c["gain"].astype(np.float32)
    ref = np.percentile(gain[eligible], 95) if eligible.any() else 1.0
    shade = np.clip(gain / max(ref, 1e-6), 0, 1)
    heat = c["heat"].astype(np.float32) / 255.0
    w = cfg["selection"]["score"]
    sc = w["shade"] * shade + w["heat"] * heat

    pw = np.array(priority_weights(cfg, positions), np.float32)
    private = np.array([not t["public"] for t in cfg["landTiers"]])
    on = eligible & (tier >= 0) & private[np.maximum(tier, 0)]
    if pw.sum() > 0 and on.any():
        # a site counts for a slider by its closest member component
        prox = np.stack([c["prox"][on][:, m].max(axis=1) for m in slider_components(cfg)], axis=1).astype(np.float32) / 255.0
        sc[on] += w["priority"] * (prox @ pw / pw.sum())
    return sc


def ranked_sites(dd: DistrictData, cfg: dict, positions: dict[str, int]) -> tuple[np.ndarray, np.ndarray]:
    """Every site of every tier in planting order: (candidate indices, cumulative new canopy
    cells inside the district after each one)."""
    tier = np.array(class_tiers(cfg), np.int16)[dd.cand["cls"]]
    elig_mask = in_district(dd) & (tier >= 0)
    eligible = np.flatnonzero(elig_mask)
    sc = scores(dd, cfg, positions, tier, elig_mask)
    # land tiers in order, best score first inside a tier; ties broken by index so results are
    # reproducible
    order = eligible[np.lexsort((eligible, -sc[eligible], tier[eligible]))]

    c = dd.cand
    grid = dd.grid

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


def ladder(dd: DistrictData, cfg: dict, order: np.ndarray, cum: np.ndarray) -> dict:
    """What each strategy plants on one ranked list, with canopy after each, and where the goal
    is first reached. Street and public rungs do not depend on the sliders; goal and full do."""
    today = dd.canopy_today_pct
    goal = float(district(cfg, dd.id)["canopyGoal"]["pct"])
    tier = np.array(class_tiers(cfg), np.int16)[dd.cand["cls"][order]]
    n_tier = np.bincount(tier, minlength=len(cfg["landTiers"]))
    n_street, n_public, n_all = int(n_tier[0]), int(n_tier[:2].sum()), len(order)

    def pct(k: int) -> float:
        # today's canopy exactly as the summary reports it, so the after-figure never reads below
        # it and equals it when no tree is added
        return today + (100.0 * int(cum[k - 1]) / dd.cd_cells if k else 0.0)

    def reached(k: int) -> bool:
        return pct(k) >= goal - 1e-9

    k_goal = max(n_public, trees_to_goal(cum, today / 100 * dd.cd_cells, dd.cd_cells, goal))
    first = None
    if today >= goal - 1e-9:
        first = "today"
    else:
        for sid, k in (("streets", n_street), ("public", n_public), ("goal", n_all)):
            if reached(k):
                first = sid
                break
    return {
        "goalPct": goal,
        "firstReachedBy": first,  # today | streets | public | goal | None (falls short)
        "rungs": {
            "streets": {"trees": n_street, "canopyPct": pct(n_street), "reached": reached(n_street)},
            "public": {"trees": n_public, "canopyPct": pct(n_public), "reached": reached(n_public)},
            "goal": {"trees": k_goal, "privateTrees": k_goal - n_public, "canopyPct": pct(k_goal), "reached": reached(k_goal)},
            "full": {"trees": n_all, "privateTrees": n_all - n_public, "canopyPct": pct(n_all), "reached": reached(n_all)},
        },
    }


def select_sites(dd: DistrictData, cfg: dict, strategy_id: str, positions: dict[str, int]) -> Selection:
    """The trees of one setting. For a strategy whose sliders do not apply, its trees do not depend
    on positions; the goal and full rungs of its ladder are ranked with the default preset."""
    st = strategy(cfg, strategy_id)
    rank_by = positions if st["prioritiesApply"] else preset_positions(cfg)
    order, cum = ranked_sites(dd, cfg, rank_by)
    lad = ladder(dd, cfg, order, cum)
    lad["priorities"] = {k: int(v) for k, v in rank_by.items()}
    n_land = len(st["land"])
    assert st["land"] == tier_ids(cfg)[:n_land], "a strategy's land must follow the tier order"
    if st["stop"] == "canopyGoal":
        k = lad["rungs"]["goal"]["trees"]
    else:  # every site of its land: the ranked list is ordered by tier
        k = int((np.array(class_tiers(cfg))[dd.cand["cls"][order]] < n_land).sum())
    added = int(cum[k - 1]) if k else 0
    after = dd.canopy_today_pct + 100.0 * added / dd.cd_cells
    goal = lad["goalPct"]
    return Selection(idx=order[:k], added_cells=added, canopy_after_pct=after, goal_pct=goal,
                     goal_reached=after >= goal - 1e-9, ladder=lad)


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
