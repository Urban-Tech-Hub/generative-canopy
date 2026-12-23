"""What every placement engine shares: which candidates are eligible, the siting rules read
from config, crown footprints on the 2 m grid, and the site score.

An engine may use any of this or none of it. What it may not do is break the hard rules, which
placement.check tests on every layout (see docs/app/placement-api.md).
"""

from __future__ import annotations

from collections import defaultdict
from typing import TYPE_CHECKING

import numpy as np

from ..config import candidate_tiers, land_class_ids, slider_components
from ..shade.geometry import disc_offsets

if TYPE_CHECKING:
    from ..district import DistrictData

# A new crown must add canopy: at least this share of it stands over ground with no canopy.
MIN_NEW_CANOPY_SHARE = 0.25


def in_district(dd: DistrictData) -> np.ndarray:
    """Per candidate, whether it stands inside the district line (not in the buffer around it)."""
    c = dd.cand
    col, row = dd.grid.col_row(c["x"], c["y"])
    ok = (row >= 0) & (row < dd.grid.ny) & (col >= 0) & (col < dd.grid.nx)
    out = np.zeros(len(col), bool)
    out[ok] = dd.cd[row[ok], col[ok]]
    return out


def eligible(dd: DistrictData, cfg: dict) -> np.ndarray:
    """Per candidate, whether an engine may plant it: inside the district line and on a land
    class that belongs to a land tier."""
    return in_district(dd) & (candidate_tiers(cfg, dd.cand) >= 0)


def spacing_m(dd: DistrictData, cfg: dict) -> np.ndarray:
    """Per candidate, the least distance in meters it must keep from any other new tree
    (config siting.spacingM). Two trees must stand at least the larger of their two spacings
    apart. A candidate's spacing is, in this order: streetBed for an existing street-tree bed,
    paved for a site on paved ground, its land class's entry, then default. The sites file is
    not spaced (it lists every spot a tree could stand), so this is the only spacing rule."""
    sp = cfg["siting"]["spacingM"]
    c = dd.cand
    by_class = np.array([sp.get(k, sp["default"]) for k in land_class_ids(cfg)], np.float32)
    out = by_class[c["cls"]]
    if "paved" in sp and "paved" in c:
        out = np.where(c["paved"].astype(bool), np.float32(sp["paved"]), out)
    if "streetBed" in sp:
        out = np.where(street_beds(dd, cfg), np.float32(sp["streetBed"]), out)
    return out.astype(np.float32)


def street_beds(dd: DistrictData, cfg: dict) -> np.ndarray:
    """Per candidate, whether it is an existing street-tree bed (NYC Parks' empty planting
    spaces): a fixed place, not one of many spots to choose between. Data built before the
    field existed has none, and there every street site was a bed."""
    c = dd.cand
    if "bed" in c:
        return c["bed"].astype(bool)
    return c["cls"] == land_class_ids(cfg).index("street")


def lot_cap(dd: DistrictData, cfg: dict) -> np.ndarray:
    """Per candidate, the most new trees its tax lot may take (config siting.maxPerLot, by land
    class; no entry means no cap). Sites off every lot (lot < 0) have no cap."""
    caps = cfg["siting"]["maxPerLot"]
    by_class = np.array([caps.get(k, 10**9) for k in land_class_ids(cfg)], np.int64)
    return by_class[dd.cand["cls"]]


def crown_discs(dd: DistrictData, cfg: dict) -> list:
    """For each tree size (config treeSizes), the grid offsets its crown covers."""
    return [disc_offsets(s["crownDiameterM"] / 2, dd.grid.cell) for s in cfg["treeSizes"]]


def crown_cells(grid, discs, x: float, y: float, size: int) -> np.ndarray:
    """Flat indices of the 2 m cells under one crown, clipped to the grid."""
    dr, dc = discs[size]
    col, row = grid.col_row(x, y)
    rows, cols = row + dr, col + dc
    ok = (rows >= 0) & (rows < grid.ny) & (cols >= 0) & (cols < grid.nx)
    return rows[ok] * grid.nx + cols[ok]


def canopy_added(dd: DistrictData, cfg: dict, idx: np.ndarray) -> int:
    """New canopy cells inside the district from these trees: their crowns together, less what is
    under canopy today or under another of these crowns."""
    canopy = dd.canopy.reshape(-1).copy()
    cd = dd.cd.reshape(-1)
    discs = crown_discs(dd, cfg)
    c = dd.cand
    added = 0
    for i in idx:
        flat = crown_cells(dd.grid, discs, float(c["x"][i]), float(c["y"][i]), int(c["size"][i]))
        fresh = flat[~canopy[flat]]
        canopy[fresh] = True
        added += int(cd[fresh].sum())
    return added


# --- the site score --------------------------------------------------------------------------
def score_parts(dd: DistrictData, cfg: dict, among: np.ndarray) -> dict[str, np.ndarray]:
    """The three ingredients of the score per candidate, each 0..1: shade, heat, and near
    [candidate, priority] (closeness to each priority, by its closest member component).
    Shade is scaled by the 95th percentile of the candidates in `among` (a boolean mask)."""
    c = dd.cand
    gain = c["gain"].astype(np.float32)
    ref = np.percentile(gain[among], 95) if among.any() else 1.0
    shade = np.clip(gain / max(ref, 1e-6), 0, 1)
    heat = c["heat"].astype(np.float32) / 255.0
    near = np.stack([c["prox"][:, m].max(axis=1) for m in slider_components(cfg)], axis=1).astype(np.float32) / 255.0
    return {"shade": shade, "heat": heat, "near": near}


def scores(dd: DistrictData, cfg: dict, among: np.ndarray) -> np.ndarray:
    """Score per candidate (config selection.score), the same for every land tier, with the
    priorities counted equally. It also ranks a setting's trees for the where-to-start order."""
    p = score_parts(dd, cfg, among)
    w = cfg["selection"]["score"]
    return w["shade"] * p["shade"] + w["heat"] * p["heat"] + w["priority"] * p["near"].mean(axis=1)


# --- one greedy pass ---------------------------------------------------------------------------
def take_in_order(dd: DistrictData, cfg: dict, order: np.ndarray) -> np.ndarray:
    """Walk the candidates in the order given and keep each one that breaks no hard rule against
    those already kept: spacing, the per-lot cap, and adding canopy (at least
    MIN_NEW_CANOPY_SHARE of its crown over ground with no canopy, counting crowns already
    kept). Returns the kept candidate indices, in that order."""
    c = dd.cand
    grid = dd.grid
    discs = crown_discs(dd, cfg)
    spacing = spacing_m(dd, cfg)
    caps = lot_cap(dd, cfg)
    bucket = float(max(spacing.max(initial=1.0), 1.0))

    canopy = dd.canopy.reshape(-1).copy()
    taken: dict[tuple[int, int], list[tuple[float, float, float]]] = defaultdict(list)
    per_lot: dict[int, int] = defaultdict(int)
    chosen: list[int] = []
    xs, ys, size, lot = c["x"], c["y"], c["size"], c["lot"]

    for i in order:
        x, y = float(xs[i]), float(ys[i])
        sp = float(spacing[i])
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
        if lid >= 0 and per_lot[lid] >= caps[i]:
            continue
        flat = crown_cells(grid, discs, x, y, int(size[i]))
        fresh = flat[~canopy[flat]]
        if len(fresh) < MIN_NEW_CANOPY_SHARE * len(flat):
            continue  # mostly under existing canopy: adds little shade or canopy
        canopy[fresh] = True
        chosen.append(int(i))
        taken[(bx, by)].append((x, y, sp))
        if lid >= 0:
            per_lot[lid] += 1
    return np.array(chosen, np.int64)
