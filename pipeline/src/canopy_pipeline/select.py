"""Switches -> where trees would go.

This is an illustration of what a combination of switches implies, not a site plan (the tool
"does not choose planting sites"). There is one switch per land tier (config strategies and
landTiers): street trees, public land, backyards and businesses, paved ground. A switch plants
every site of its tier. The first three plant open ground by who controls it; a lot site that
stands on pavement belongs to the paved tier whatever its land class.

Which candidate sites can hold a tree is worked out once per district, with every tier
together: candidates are taken tier by tier (street, public, private, paved), best score first inside a
tier, while they keep a minimum spacing, a per-lot cap and are not mostly under canopy already.
The trees a tier gets from that one pass are its trees in every setting, so a combination is
exactly its switches added together: nothing is allocated between them, and a tree stands in the
same place whichever other switches are on.

The score (config selection.score) is fixed, with the three priorities counted equally:

    shade     new shade the tree would cast on sidewalks that are sunny today (m2-hours)
    priority  closeness to the priority places
    heat      how hot its surroundings are today (relative felt heat)

It decides which of two clashing candidates gets the tree, and it ranks a setting's trees for
the where-to-start order (config startOrder): each tree's band is sent to the browser.

Only sites inside the district line are eligible, so no tree is placed or counted in the 300 m
buffer. Deterministic: one setting, one layout.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field

import numpy as np

from .config import (
    candidate_tiers,
    district,
    land_class_ids,
    size_ids,
    slider_components,
    switch_tiers,
    tier_ids,
)
from .district import DistrictData
from .shade.geometry import disc_offsets


@dataclass
class Selection:
    idx: np.ndarray  # candidate indices planted by this setting: tier order, best score first
    added_cells: int  # new canopy cells inside the district
    canopy_after_pct: float
    goal_pct: float  # the yardstick: the citywide canopy goal
    goal_reached: bool  # whether this setting brings the district to it
    parts: dict = field(default_factory=dict)  # what each switch adds, see parts()


def in_district(dd: DistrictData) -> np.ndarray:
    """Per candidate, whether it stands inside the district line (not in the buffer around it)."""
    c = dd.cand
    col, row = dd.grid.col_row(c["x"], c["y"])
    ok = (row >= 0) & (row < dd.grid.ny) & (col >= 0) & (col < dd.grid.nx)
    out = np.zeros(len(col), bool)
    out[ok] = dd.cd[row[ok], col[ok]]
    return out


def score_parts(dd: DistrictData, cfg: dict, eligible: np.ndarray) -> dict[str, np.ndarray]:
    """The three ingredients of the score per candidate, each 0..1: shade, heat, and near
    [candidate, priority] (closeness to each priority, by its closest member component)."""
    c = dd.cand
    gain = c["gain"].astype(np.float32)
    ref = np.percentile(gain[eligible], 95) if eligible.any() else 1.0
    shade = np.clip(gain / max(ref, 1e-6), 0, 1)
    heat = c["heat"].astype(np.float32) / 255.0
    near = np.stack([c["prox"][:, m].max(axis=1) for m in slider_components(cfg)], axis=1).astype(np.float32) / 255.0
    return {"shade": shade, "heat": heat, "near": near}


def scores(dd: DistrictData, cfg: dict, eligible: np.ndarray) -> np.ndarray:
    """Score per candidate, the same for every tier, with the priorities counted equally."""
    p = score_parts(dd, cfg, eligible)
    w = cfg["selection"]["score"]
    return w["shade"] * p["shade"] + w["heat"] * p["heat"] + w["priority"] * p["near"].mean(axis=1)


def _disc_cells(grid, discs, x: float, y: float, size: int) -> np.ndarray:
    dr, dc = discs[size]
    col, row = grid.col_row(x, y)
    rows, cols = row + dr, col + dc
    ok = (rows >= 0) & (rows < grid.ny) & (cols >= 0) & (cols < grid.nx)
    return rows[ok] * grid.nx + cols[ok]


def _discs(dd: DistrictData, cfg: dict) -> list:
    return [disc_offsets(s["crownDiameterM"] / 2, dd.grid.cell) for s in cfg["treeSizes"]]


def planted_sites(dd: DistrictData, cfg: dict) -> tuple[np.ndarray, np.ndarray]:
    """Every site that gets a tree with all switches on: (candidate indices in tier order, best
    score first; the tier of each). Kept with the district, since no setting changes it."""
    key = "planted:" + json.dumps([cfg["selection"], cfg["siting"], cfg["treeSizes"], cfg["landTiers"]], sort_keys=True)
    if key in dd.extra:
        return dd.extra[key]
    tier = candidate_tiers(cfg, dd.cand)
    elig_mask = in_district(dd) & (tier >= 0)
    eligible = np.flatnonzero(elig_mask)
    sc = scores(dd, cfg, elig_mask)
    # tiers in order, best score first inside a tier; ties broken by index so results are
    # reproducible
    order = eligible[np.lexsort((eligible, -sc[eligible], tier[eligible]))]

    c = dd.cand
    grid = dd.grid
    classes = land_class_ids(cfg)
    discs = _discs(dd, cfg)
    spacing_cfg = cfg["siting"]["spacingM"]
    spacing = np.array([spacing_cfg.get(k, spacing_cfg["default"]) for k in classes], np.float32)
    caps_cfg = cfg["siting"]["maxPerLot"]
    caps = np.array([caps_cfg.get(k, 10**9) for k in classes], np.int64)
    bucket = float(max(spacing.max(), 1.0))

    canopy = dd.canopy.reshape(-1).copy()
    taken: dict[tuple[int, int], list[tuple[float, float, float]]] = defaultdict(list)
    per_lot: dict[int, int] = defaultdict(int)
    chosen: list[int] = []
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
        flat = _disc_cells(grid, discs, x, y, int(size[i]))
        fresh = flat[~canopy[flat]]
        if len(fresh) < 0.25 * len(flat):
            continue  # mostly under existing canopy: adds little shade or canopy
        canopy[fresh] = True
        chosen.append(int(i))
        taken[(bx, by)].append((x, y, sp))
        if lid >= 0:
            per_lot[lid] += 1

    idx = np.array(chosen, np.int64)
    out = (idx, tier[idx])
    dd.extra[key] = out
    return out


def canopy_added(dd: DistrictData, cfg: dict, idx: np.ndarray) -> int:
    """New canopy cells inside the district from these trees: their crowns together, less what is
    under canopy today or under another of these crowns."""
    canopy = dd.canopy.reshape(-1).copy()
    cd = dd.cd.reshape(-1)
    discs = _discs(dd, cfg)
    c = dd.cand
    added = 0
    for i in idx:
        flat = _disc_cells(dd.grid, discs, float(c["x"][i]), float(c["y"][i]), int(c["size"][i]))
        fresh = flat[~canopy[flat]]
        canopy[fresh] = True
        added += int(cd[fresh].sum())
    return added


def parts(dd: DistrictData, cfg: dict) -> dict:
    """What each switch adds on its own, and all of them together, against the yardstick. The
    same for every setting of a district. Crowns of different tiers can overlap a little, so the
    switches' points of canopy can sum to slightly more than all together."""
    idx, tier = planted_sites(dd, cfg)
    today = dd.canopy_today_pct
    goal = float(district(cfg, dd.id)["canopyGoal"]["pct"])
    out = {}
    for sid, t in switch_tiers(cfg).items():
        own = idx[tier == t]
        out[sid] = {"trees": len(own), "canopyPts": 100.0 * canopy_added(dd, cfg, own) / dd.cd_cells}
    all_pct = today + 100.0 * canopy_added(dd, cfg, idx) / dd.cd_cells
    return {
        "goalPct": goal,
        "todayPct": today,
        "switches": out,
        "all": {"trees": len(idx), "canopyPct": all_pct, "reached": all_pct >= goal - 1e-9},
    }


def select_sites(dd: DistrictData, cfg: dict, switches: dict[str, int]) -> Selection:
    """The trees of one setting: every planted site of the tiers whose switch is on."""
    idx, tier = planted_sites(dd, cfg)
    on = [t for sid, t in switch_tiers(cfg).items() if int(switches.get(sid, 0))]
    assert len(set(switch_tiers(cfg).values())) == len(tier_ids(cfg)), "one switch per land tier"
    mine = idx[np.isin(tier, on)]
    added = canopy_added(dd, cfg, mine)
    # today's canopy exactly as the summary reports it, so the after-figure never reads below it
    # and equals it when no tree is added
    after = dd.canopy_today_pct + 100.0 * added / dd.cd_cells
    goal = float(district(cfg, dd.id)["canopyGoal"]["pct"])
    return Selection(idx=mine, added_cells=added, canopy_after_pct=after, goal_pct=goal,
                     goal_reached=after >= goal - 1e-9, parts=parts(dd, cfg))


def start_bands(dd: DistrictData, cfg: dict, idx: np.ndarray) -> np.ndarray:
    """Where to start: these trees ranked by the score, best first, cut into equal bands
    (config startOrder.bands). Band 0 is the first to plant. Ties broken by index."""
    n_bands = len(cfg["startOrder"]["bands"])
    sc = scores(dd, cfg, in_district(dd))[idx]
    rank = np.empty(len(idx), np.int64)
    rank[np.lexsort((idx, -sc))] = np.arange(len(idx))
    return np.minimum(rank * n_bands // max(len(idx), 1), n_bands - 1).astype(np.uint8)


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
        # 1 = on paved ground that would be opened up
        "paved": (c["paved"][i] if "paved" in c else np.zeros(len(i))).astype(int).tolist(),
        "start": start_bands(dd, cfg, i).astype(int).tolist(),  # where-to-start band, 0 = first
        "classes": land_class_ids(cfg),
        "sizes": size_ids(cfg),
        "crownDiameterM": [s["crownDiameterM"] for s in sizes],
        "heightM": [s["heightM"] for s in sizes],
    }
