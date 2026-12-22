"""Today's trees on the map in the horizon year, so that shade and heat can follow the canopy
the model in baseline.py gives (docs/app/todays-trees-model.md).

baseline.py works in areas: so many acres of canopy on each kind of land in the horizon year.
Shade and heat need a map. This module makes one in the simplest way that agrees with those
areas. It is a simulation, not a forecast of any one tree:

    Every tree standing today keeps its place. Where a kind of land gains canopy, every
    tree on it adds the same trunk growth, and its crown and height follow the published
    curves from trunk to crown (the USDA Urban Tree Database equations the new trees use,
    config/growth.json). A young tree's crown widens much more from that growth than an old
    tree's. The trunk growth is the one that makes the crowns together cover the area the
    model gives for that kind of land (config/baseline.json map.crowns "grown").

    Where a kind of land loses canopy, its crowns are all narrowed by one ratio and keep
    their height. The curves say nothing about loss. map.crowns "scaled" uses one ratio for
    gains as well (results r14).

Today's trees have no species on record, so each takes the curve of one of the size classes
the new trees use, drawn by where it stands from the district's planting mix, among the
classes whose curve reaches a crown as wide as the tree's.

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
from . import growth as growth_mod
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


# --- growth by the published curves ---------------------------------------------------------
def class_curves(g: dict) -> list[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """Per size class of config/growth.json: (trunk diameter cm, crown diameter m, height m),
    the plain average over the class's species on the trunk diameters all their equations
    cover, never falling as the trunk thickens."""
    out = []
    for c in g["sizeClasses"]:
        lo = max(growth_mod.dbh_range(g, s)[0] for s in c["species"])
        hi = min(growth_mod.dbh_range(g, s)[1] for s in c["species"])
        d = np.linspace(lo, hi, 400)
        eqs = [g["equations"]["species"][s] for s in c["species"]]
        crown = np.mean([[growth_mod.evaluate(e["crownFromDbh"], v) for v in d] for e in eqs], axis=0)
        height = np.mean([[growth_mod.evaluate(e["heightFromDbh"], v) for v in d] for e in eqs], axis=0)
        out.append((d, np.maximum.accumulate(crown), np.maximum.accumulate(height)))
    return out


def tree_classes(g: dict, district_id: str, x, y, r, curves=None) -> np.ndarray:
    """A size class for each of today's trees: drawn by where the tree stands (so it never
    changes between builds) from the district's planting mix, among the classes whose curve
    reaches a crown as wide as the tree's. A crown wider than every curve takes the class
    that grows widest."""
    curves = curves or class_curves(g)
    top = np.array([c[1][-1] for c in curves])
    mix = growth_mod.class_mix(g, district_id)
    can = (2 * np.asarray(r, float))[:, None] <= top[None, :]
    w = np.where(can, mix[None, :], 0.0)
    none = w.sum(axis=1) <= 0
    w[none, int(np.argmax(top))] = 1.0
    cum = np.cumsum(w / w.sum(axis=1, keepdims=True), axis=1)
    u = growth_mod._unit(np.asarray(x, float), np.asarray(y, float), 0x70DA)
    return np.minimum((u[:, None] >= cum).sum(axis=1), len(curves) - 1).astype(np.uint8)


def grow_by_trunk(r, h, size_cls, curves, trunk_cm: float) -> tuple[np.ndarray, np.ndarray]:
    """(crown radius, height) of trees once each trunk is trunk_cm thicker: the tree's trunk
    today is read off its class's curve at its crown, and the crown and height it gains are
    the curve's between the two trunk diameters. A tree at the end of its curve gains nothing."""
    r, h = np.asarray(r, float), np.asarray(h, float)
    r2, h2 = r.copy(), h.copy()
    for k, (d, crown, height) in enumerate(curves):
        m = np.flatnonzero(np.asarray(size_cls) == k)
        if not len(m):
            continue
        d0 = np.interp(2 * r[m], crown, d)
        d1 = np.minimum(d0 + trunk_cm, d[-1])
        r2[m] = r[m] + (np.interp(d1, d, crown) - np.interp(d0, d, crown)) / 2
        h2[m] = h[m] + np.interp(d1, d, height) - np.interp(d0, d, height)
    return r2, h2


TRUNK_MAX_CM = 150.0  # the most trunk growth tried: every curve has ended well before


def trunk_growth(grid: Grid, x, y, r, size_cls, curves, factor: float, r_min: float, r_max: float,
                 steps: int = 16) -> float:
    """The trunk growth, in cm, that makes these crowns together cover `factor` times the
    cells they cover now (factor above 1). TRUNK_MAX_CM if that is out of reach."""
    r = np.asarray(r, float)
    if len(r) == 0 or factor <= 1.0:
        return 0.0
    target = factor * covered_cells(grid, x, y, r)
    h = np.zeros(len(r))

    def cells(cm):
        return covered_cells(grid, x, y, np.clip(grow_by_trunk(r, h, size_cls, curves, cm)[0], r_min, r_max))

    if cells(TRUNK_MAX_CM) < target:
        return TRUNK_MAX_CM
    lo, hi = 0.0, TRUNK_MAX_CM
    for _ in range(steps):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if cells(mid) < target else (lo, mid)
    return (lo + hi) / 2


def crowns_then(grid: Grid, trees: dict, cls: np.ndarray, class_ids: list[str], b: dict, district_id: str,
                g: dict | None = None) -> tuple[dict, list[dict]]:
    """Today's trees (x, y, r, h in meters; cls: each tree's kind of land as an index into
    class_ids) at their simulated size in the horizon year, and a row per kind of land saying
    what was done: (trees {x, y, r, h}, rows). g: the growth settings (config/growth.json)."""
    m = b["map"]
    mode = m["crowns"]
    if mode not in ("grown", "scaled"):
        raise baseline_mod.BaselineError(f"unknown map.crowns {mode!r}; have 'grown' and 'scaled'")
    r_min, r_max = (float(v) for v in m["crownRadiusM"])
    cap = float(m["heightCapM"])
    years = baseline_mod.years_ahead(b)
    factors = class_factors(b, district_id)
    r, h = np.asarray(trees["r"], float).copy(), np.asarray(trees["h"], float).copy()
    if mode == "grown":
        g = g or growth_mod.load_growth()
        curves = class_curves(g)
        size_cls = tree_classes(g, district_id, trees["x"], trees["y"], r, curves)
    rows = []
    for k, cid in enumerate(class_ids):
        mine = np.flatnonzero(cls == k)
        f = factors.get(cid, 1.0)
        if not len(mine):
            continue
        x, y = trees["x"][mine], trees["y"][mine]
        before = covered_cells(grid, x, y, r[mine])
        trunk, s = None, 1.0
        r2, h2 = r[mine], h[mine]
        if mode == "grown" and f > 1 + 1e-6:
            trunk = trunk_growth(grid, x, y, r[mine], size_cls[mine], curves, f, r_min, r_max)
            r2, h2 = grow_by_trunk(r[mine], h[mine], size_cls[mine], curves, trunk)
            r2 = np.clip(r2, r_min, r_max)
            h2 = np.minimum(h2, np.maximum(h[mine], cap))  # not past the cap (or its own height today)
            if trunk >= TRUNK_MAX_CM:  # the curves end short of the area asked for: one ratio for the rest
                left = f * before / max(covered_cells(grid, x, y, r2), 1)
                s = crown_scale(grid, x, y, r2, left, r_min, r_max)
        else:
            s = crown_scale(grid, x, y, r[mine], f, r_min, r_max)
        if s != 1.0:
            if s > 1:  # taller with the wider crown, but not past the cap (or its own height today)
                h2 = np.minimum(h2 * s, np.maximum(h[mine], cap))
            r2 = np.clip(r2 * s, r_min, r_max)
        r[mine], h[mine] = r2, h2
        after = covered_cells(grid, x, y, r2)
        rows.append({
            "id": cid, "trees": len(mine), "canopyFactor": float(f), "crownRatio": float(s),
            # the trunk growth a year behind the crowns drawn, where the land gains canopy
            "trunkCmPerYear": None if trunk is None or years == 0 else float(trunk / years),
            "drawnFactor": float(after / before) if before else 1.0,
        })
    return {"x": trees["x"], "y": trees["y"], "r": r, "h": h}, rows


# --- what published rates would give ---------------------------------------------------------
def published_factors(grid: Grid, trees: dict, cls: np.ndarray, class_ids: list[str], b: dict, district_id: str,
                      inside: np.ndarray | None = None, g: dict | None = None) -> dict:
    """What growth and death rates published for city trees would make of today's trees by the
    horizon year, for the comparison beside the model's figure (config/baseline.json published).
    Not used for any result.

    Every tree's trunk grows growth.observedDbhCmPerYear a year (config/growth.json), its
    crown following the same curves as grow_by_trunk. Each year the same share of trees dies.
    A dead tree on land the City manages (published.replacedOn) is replaced the next year by
    a young tree, grown as the new trees are; elsewhere it is not replaced. Which trees die,
    and when, is drawn by where each stands, so the figures do not change between builds.
    Returns the canopy of the district's trees as a multiple of today's, per death rate."""
    g = g or growth_mod.load_growth()
    pub = b["published"]
    years = baseline_mod.years_ahead(b)
    rate_cm = float(g["growth"]["observedDbhCmPerYear"])
    r_min, r_max = (float(v) for v in b["map"]["crownRadiusM"])
    keep = np.ones(len(trees["x"]), bool) if inside is None else np.asarray(inside, bool)
    x, y, r = (np.asarray(trees[k], float)[keep] for k in ("x", "y", "r"))
    land = np.asarray(cls)[keep]
    curves = class_curves(g)
    size_cls = tree_classes(g, district_id, x, y, r, curves)
    grown = np.clip(grow_by_trunk(r, np.zeros(len(r)), size_cls, curves, rate_cm * years)[0], r_min, r_max)
    today = covered_cells(grid, x, y, r)
    replaced = np.isin(land, [class_ids.index(c) for c in pub["replacedOn"] if c in class_ids])
    ids = growth_mod.class_ids(g)
    young = np.array([[growth_mod.class_size(g, c, a, "observed")[0] / 2 for a in range(years + 1)] for c in ids])
    mix = np.cumsum(growth_mod.class_mix(g, district_id))
    new_cls = np.minimum(np.searchsorted(mix, growth_mod._unit(x, y, 0x70DC), side="right"), len(ids) - 1)
    u = growth_mod._unit(x, y, 0x70DB)
    rows = []
    for rate in pub["deathsPerYear"]:
        rate = float(rate)
        # the year each tree dies (1 = the first year), the same share dying every year
        died = np.floor(np.log1p(-u) / np.log1p(-rate)).astype(int) + 1 if rate > 0 else np.full(len(u), years + 1)
        alive = died > years
        age = years - died - 1  # of the tree planted the year after, in the horizon year
        again = ~alive & replaced & (age >= 0)
        rr = np.where(alive, grown, 0.0)
        rr[again] = np.clip(young[new_cls[again], age[again]], r_min, r_max)
        on = rr > 0
        rows.append({
            "deathsPerYear": rate,
            "factor": float(covered_cells(grid, x[on], y[on], rr[on]) / today) if today else 1.0,
            "treesLost": int((~alive).sum()), "treesReplaced": int(again.sum()),
        })
    return {"trunkCmPerYear": rate_cm, "trees": len(x), "rows": rows}


def signature(cfg: dict, b: dict, district_id: str, g: dict | None = None) -> str:
    """A short name for everything the stored shade of the horizon year depends on, so a file
    made with other settings is never used by mistake."""
    grown = b["map"]["crowns"] == "grown"
    parts = {
        "model": b["model"], "horizonYear": b["horizonYear"], "projection": b["projection"]["method"],
        "planted": b["gain"].get("planted", "share"), "plantedShare": b["gain"]["plantedShare"],
        # the curves the crowns follow, and the mix the trees' size classes are drawn from
        "growth": growth_mod._key(_curve_settings(g or growth_mod.load_growth(), district_id)) if grown else None,
        "map": {k: v for k, v in b["map"].items() if not k.startswith("_")},
        "years": [b["measured"]["fromYear"], b["measured"]["toYear"]],
        "measured": b["measured"]["districts"].get(district_id),
        "crown": [cfg["crownShadeFactor"], cfg["crownBaseFraction"]],
    }
    return hashlib.sha1(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:12]


def _curve_settings(g: dict, district_id: str) -> dict:
    return {"sizeClasses": g["sizeClasses"], "equations": g["equations"],
            "mix": [float(v) for v in growth_mod.class_mix(g, district_id)]}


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
