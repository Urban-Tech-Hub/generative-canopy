"""Switches -> where trees would go.

This is an illustration of what a combination of switches implies, not a site plan (the tool
"does not choose planting sites"). There is one switch per land tier (config strategies and
landTiers): street trees, public land, backyards and businesses, paved ground. A switch plants
every site of its tier. The first three plant open ground by who controls it; a lot site that
stands on pavement belongs to the paved tier whatever its land class.

Which candidate sites can hold a tree is worked out once per district, with every tier
together, by the placement engine (canopy_pipeline.placement; config engines.placement). The
trees a tier gets from that one layout are its trees in every setting, so a combination is
exactly its switches added together: nothing is allocated between them, and a tree stands in the
same place whichever other switches are on.

The score (config selection.score, placement.common.scores) is fixed, with the three priorities
counted equally:

    shade     new shade the tree would cast on sidewalks that are sunny today (m2-hours)
    priority  closeness to the priority places
    heat      how hot its surroundings are today (relative felt heat)

The built-in engine uses it to decide which of two clashing candidates gets the tree. Whatever
the engine, it ranks a setting's trees for the where-to-start order (config startOrder): each
tree's band is sent to the browser.

Only sites inside the district line are eligible, so no tree is placed or counted in the 300 m
buffer. Deterministic: one setting, one layout.

How much canopy the trees add depends on config growth.model. Under "fixed" every tree is drawn
at its config treeSizes crown and all survive (new_canopy_cells is placement's canopy_added).
With the growth model on, each tree has its crown in the horizon year and counts by its chance
of being alive (canopy_pipeline.growth). The layout is the same either way.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from . import baseline as baseline_mod
from . import growth as growth_mod
from .config import district, land_class_ids, size_ids, switch_tiers, tier_ids
from .district import DistrictData
from .placement import place_district
from .placement.common import canopy_added, in_district, score_parts, scores

__all__ = [
    "Selection", "canopy_added", "in_district", "new_canopy_cells", "parts", "planted_sites", "score_parts",
    "scores", "select_sites", "site_table", "start_bands",
]


@dataclass
class Selection:
    idx: np.ndarray  # candidate indices planted by this setting: tier order, best score first
    added_cells: float  # new canopy cells inside the district (a whole number under the fixed
    # rule; an expected value, so not whole, with the growth model on)
    canopy_after_pct: float
    goal_pct: float  # the yardstick: the citywide canopy goal
    goal_reached: bool  # whether this setting brings the district to it
    parts: dict = field(default_factory=dict)  # what each switch adds, see parts()
    engine: str = ""  # the placement engine that laid the trees out


def new_canopy_cells(dd: DistrictData, cfg: dict, idx: np.ndarray) -> float:
    """New canopy inside the district from these trees, in 2 m cells, by the rule config
    growth.model names: the fixed crown with every tree alive, or the crowns of the horizon
    year weighted by survival."""
    g = growth_mod.active(cfg)
    if g is None:
        return canopy_added(dd, cfg, idx)
    return growth_mod.expected_canopy_cells(dd, cfg, g, idx)


def canopy_frame(dd: DistrictData, cfg: dict) -> tuple[float, float]:
    """(the canopy of today's trees in the year the results are for, the share of a new tree's
    canopy that counts), both as config baseline.model has it. With the model off: today's
    canopy as it is, and all of it. With it on: today's trees carried forward to the horizon
    year, and new canopy only over the ground they have not grown over by then."""
    today = dd.canopy_today_pct
    b = baseline_mod.active(cfg)
    if b is None:
        return today, 1.0
    then = baseline_mod.horizon_pct(b, dd.id, today)
    return then, baseline_mod.open_ground_kept(b, today, then)


def planted_sites(dd: DistrictData, cfg: dict, engine: str | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Every site that gets a tree with all switches on: (candidate indices in tier order, the
    tier of each). The placement engine decides it (config engines.placement unless one is
    named); it is kept with the district, since no setting changes it."""
    p = place_district(dd, cfg, engine)
    return p.idx, p.tier


def parts(dd: DistrictData, cfg: dict, engine: str | None = None) -> dict:
    """What each switch adds on its own, and all of them together, against the yardstick. The
    same for every setting of a district. Crowns of different tiers can overlap a little, so the
    switches' points of canopy can sum to slightly more than all together."""
    idx, tier = planted_sites(dd, cfg, engine)
    today = dd.canopy_today_pct
    base, kept = canopy_frame(dd, cfg)
    goal = float(district(cfg, dd.id)["canopyGoal"]["pct"])
    out = {}
    for sid, t in switch_tiers(cfg).items():
        own = idx[tier == t]
        out[sid] = {"trees": len(own), "canopyPts": kept * 100.0 * new_canopy_cells(dd, cfg, own) / dd.cd_cells}
    all_pct = base + kept * 100.0 * new_canopy_cells(dd, cfg, idx) / dd.cd_cells
    return {
        "goalPct": goal,
        "todayPct": today,
        # today's trees in the horizon year, with no new tree; only with config baseline.model on
        **({"todaysTreesPct": base} if baseline_mod.active(cfg) is not None else {}),
        "switches": out,
        "all": {"trees": len(idx), "canopyPct": all_pct, "reached": all_pct >= goal - 1e-9},
    }


def select_sites(dd: DistrictData, cfg: dict, switches: dict[str, int], engine: str | None = None) -> Selection:
    """The trees of one setting: every planted site of the tiers whose switch is on."""
    placed = place_district(dd, cfg, engine)
    idx, tier = placed.idx, placed.tier
    on = [t for sid, t in switch_tiers(cfg).items() if int(switches.get(sid, 0))]
    assert len(set(switch_tiers(cfg).values())) == len(tier_ids(cfg)), "one switch per land tier"
    mine = idx[np.isin(tier, on)]
    base, kept = canopy_frame(dd, cfg)
    added = kept * new_canopy_cells(dd, cfg, mine)
    # today's canopy exactly as the summary reports it (or, with config baseline.model on,
    # today's trees in the horizon year), so the after-figure equals it when no tree is added
    after = base + 100.0 * added / dd.cd_cells
    goal = float(district(cfg, dd.id)["canopyGoal"]["pct"])
    return Selection(idx=mine, added_cells=added, canopy_after_pct=after, goal_pct=goal,
                     goal_reached=after >= goal - 1e-9, parts=parts(dd, cfg, placed.engine), engine=placed.engine)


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
    g = growth_mod.active(cfg)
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
        # with the growth model on: each tree's size class, crown and height in the horizon year
        # and chance of being alive. size above still indexes config treeSizes, which the
        # layout was made with.
        **({"growth": growth_mod.site_columns(dd, cfg, g, i)} if g is not None else {}),
    }
