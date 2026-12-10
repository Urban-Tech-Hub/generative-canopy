"""The hard rules every layout must keep, and the figures engines are compared on.

problems() is run on every layout before the pipeline uses it (placement.place_district), so
an engine that breaks a rule fails the build instead of reaching stored results.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from typing import TYPE_CHECKING

import numpy as np

from ..config import candidate_tiers, tier_ids
from .common import (
    MIN_NEW_CANOPY_SHARE,
    canopy_added,
    crown_cells,
    crown_discs,
    eligible,
    lot_cap,
    score_parts,
    scores,
    spacing_m,
)

if TYPE_CHECKING:
    from ..district import DistrictData


def closest_pairs(x: np.ndarray, y: np.ndarray, need: np.ndarray) -> tuple[float, list[tuple[int, int, float]]]:
    """(smallest distance between any two points, pairs standing closer than they may).
    need[i] is point i's spacing; a pair may not be closer than the larger of its two. Pairs
    are (i, j, distance) with positions into x. Distances beyond the largest spacing are not
    examined, so the smallest distance is capped there (inf with fewer than two points)."""
    reach = float(need.max(initial=0.0))
    if len(x) < 2 or reach <= 0:
        return float("inf"), []
    bx, by = np.floor(x / reach).astype(np.int64), np.floor(y / reach).astype(np.int64)
    buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
    for i, key in enumerate(zip(bx.tolist(), by.tolist(), strict=True)):
        buckets[key].append(i)
    least, bad = float("inf"), []
    for (cx, cy), members in buckets.items():
        near = [j for gx in (cx - 1, cx, cx + 1) for gy in (cy - 1, cy, cy + 1) for j in buckets.get((gx, gy), ())]
        for i in members:
            for j in near:
                if j <= i:
                    continue
                d = float(np.hypot(x[i] - x[j], y[i] - y[j]))
                least = min(least, d)
                if d < max(float(need[i]), float(need[j])) - 1e-6:
                    bad.append((i, j, d))
    return least, bad


def problems(dd: DistrictData, cfg: dict, idx: np.ndarray) -> list[str]:
    """Every hard rule this layout breaks, as sentences; empty when it breaks none.

    1. idx holds whole numbers that index dd.cand, each at most once.
    2. Every site is eligible: inside the district line, on a land class that has a land tier.
    3. No two sites stand closer than the larger of their spacings (config siting.spacingM).
    4. No tax lot takes more trees than its cap (config siting.maxPerLot).
    5. Every crown adds canopy: at least MIN_NEW_CANOPY_SHARE of it over ground with no canopy
       today."""
    idx = np.asarray(idx)
    n = len(dd.cand["x"])
    if idx.ndim != 1 or not np.issubdtype(idx.dtype, np.integer):
        return [f"idx must be a 1-D integer array, got {idx.dtype} with shape {idx.shape}"]
    out = []
    if len(idx) and (idx.min() < 0 or idx.max() >= n):
        return [f"idx has values outside 0..{n - 1}"]
    if len(np.unique(idx)) != len(idx):
        out.append(f"{len(idx) - len(np.unique(idx))} sites are planted more than once")
    not_ok = ~eligible(dd, cfg)[idx]
    if not_ok.any():
        out.append(f"{int(not_ok.sum())} sites are outside the district line or on land with no tier")
    c = dd.cand
    _least, bad = closest_pairs(c["x"][idx].astype(np.float64), c["y"][idx].astype(np.float64), spacing_m(dd, cfg)[idx])
    if bad:
        i, j, d = min(bad, key=lambda p: p[2])
        out.append(f"{len(bad)} pairs of sites stand too close; the worst, candidates {int(idx[i])} and "
                   f"{int(idx[j])}, are {d:.2f} m apart")
    per_lot = Counter(int(v) for v in c["lot"][idx] if v >= 0)
    over = {int(v) for v, cap in zip(c["lot"][idx], lot_cap(dd, cfg)[idx], strict=True) if v >= 0 and per_lot[int(v)] > cap}
    if over:
        out.append(f"{len(over)} tax lots take more trees than their cap")
    canopy = dd.canopy.reshape(-1)
    discs = crown_discs(dd, cfg)
    under = 0
    for i in idx:
        flat = crown_cells(dd.grid, discs, float(c["x"][i]), float(c["y"][i]), int(c["size"][i]))
        under += int((~canopy[flat]).sum() < MIN_NEW_CANOPY_SHARE * len(flat))
    if under:
        out.append(f"{under} crowns stand mostly under today's canopy (less than {MIN_NEW_CANOPY_SHARE:.0%} new)")
    return out


def metrics(dd: DistrictData, cfg: dict, idx: np.ndarray) -> dict:
    """What a layout delivers, for comparing engines on the same district and candidates.

    trees          new trees, and byTier
    usedShare      trees as a share of the eligible candidates
    canopyPts      points of canopy added inside the district (crowns together, overlaps once)
    canopyPct      district canopy with these trees
    shadeGain      m2-hours of new shade on ground that is sunny today, summed per tree
                   (dd.cand["gain"]); shadows of neighbors that overlap are counted twice, so it
                   is an upper bound, not the shade step's figure
    meanScore      mean site score (config selection.score), with its three parts
    minSpacingM    smallest distance between two new trees; pairs far apart are not examined,
                   so None when no two stand near each other
    """
    idx = np.asarray(idx, np.int64)
    ok = eligible(dd, cfg)
    tier = candidate_tiers(cfg, dd.cand)[idx]
    c = dd.cand
    parts = score_parts(dd, cfg, ok)
    least, _bad = closest_pairs(c["x"][idx].astype(np.float64), c["y"][idx].astype(np.float64), spacing_m(dd, cfg)[idx])
    pts = 100.0 * canopy_added(dd, cfg, idx) / dd.cd_cells

    def mean(a: np.ndarray) -> float:
        return float(a[idx].mean()) if len(idx) else 0.0

    return {
        "trees": len(idx),
        "byTier": {t: int((tier == k).sum()) for k, t in enumerate(tier_ids(cfg))},
        "usedShare": len(idx) / max(int(ok.sum()), 1),
        "canopyPts": pts,
        "canopyPct": dd.canopy_today_pct + pts,
        "shadeGain": float(c["gain"][idx].astype(np.float64).sum()),
        "meanScore": mean(scores(dd, cfg, ok)),
        "meanShade": mean(parts["shade"]),
        "meanPriority": mean(parts["near"].mean(axis=1)),
        "meanHeat": mean(parts["heat"]),
        "minSpacingM": None if least == float("inf") else least,
    }
