"""Shadow geometry on a 2 m grid: buildings by ray marching a height raster, trees as ellipses.

This is the synthetic stand-in shade model. It ignores terrain, crown shape detail, leaf
density and multiple reflections; the Technion model replaces it (see shade/technion.py).

Shade values are fractions 0..1 of direct sun blocked. Tree crowns block ``shade_factor`` of the
sun each; overlapping crowns combine as 1 - prod(1 - s). Building shadow blocks all of it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ..grid import Grid


@dataclass(frozen=True)
class Sun:
    elevation: float  # degrees above horizon
    azimuth: float  # degrees clockwise from north

    @property
    def toward(self) -> tuple[float, float]:
        """Unit vector (east, north) pointing toward the sun."""
        a = math.radians(self.azimuth)
        return math.sin(a), math.cos(a)

    @property
    def cot(self) -> float:
        return 1.0 / math.tan(math.radians(max(self.elevation, 1.0)))


def building_shadow(height: np.ndarray, cell: float, sun: Sun, max_len: float = 400.0) -> np.ndarray:
    """Cells in the shadow of a taller cell along the ray toward the sun.

    height: [row, col] meters above ground (0 on open ground), row 0 = south.
    """
    if sun.elevation <= 1:
        return np.ones(height.shape, bool)
    tx, ty = sun.toward
    m = max(abs(tx), abs(ty))
    step = cell / m  # ray length per step; the dominant axis moves exactly one cell
    tan_e = math.tan(math.radians(sun.elevation))
    hmax = float(height.max())
    if hmax <= 0:
        return np.zeros(height.shape, bool)
    nsteps = math.ceil(min(hmax / tan_e, max_len) / step)
    ny, nx = height.shape
    shadow = np.zeros(height.shape, bool)
    thresh = height + 0.05
    for k in range(1, nsteps + 1):
        dc = round(k * tx / m)
        dr = round(k * ty / m)
        drop = k * step * tan_e
        r0, r1 = max(0, -dr), min(ny, ny - dr)
        c0, c1 = max(0, -dc), min(nx, nx - dc)
        if r0 >= r1 or c0 >= c1:
            break
        src = height[r0 + dr : r1 + dr, c0 + dc : c1 + dc]
        shadow[r0:r1, c0:c1] |= (src - drop) > thresh[r0:r1, c0:c1]
    return shadow


def crown_offsets(radius: float, height: float, sun: Sun, cell: float, base_frac: float) -> tuple[np.ndarray, np.ndarray]:
    """Integer (drow, dcol) cell offsets of one tree's shadow, relative to its trunk cell.

    The crown is an ellipsoid with horizontal radius ``radius`` spanning base_frac*height ..
    height. Its shadow on flat ground is an ellipse displaced away from the sun.
    """
    rz = max(0.5, (1 - base_frac) * height / 2)
    zc = height - rz
    cot = sun.cot
    tx, ty = sun.toward
    dx, dy = -tx, -ty  # shadow direction
    ox, oy = zc * cot * dx, zc * cot * dy
    a = math.hypot(radius, rz * cot)  # along the shadow direction
    b = max(radius, 0.5)
    ext = a + cell
    c_lo, c_hi = math.floor((ox - ext) / cell), math.ceil((ox + ext) / cell)
    r_lo, r_hi = math.floor((oy - ext) / cell), math.ceil((oy + ext) / cell)
    dc, dr = np.meshgrid(np.arange(c_lo, c_hi + 1), np.arange(r_lo, r_hi + 1))
    px, py = dc * cell - ox, dr * cell - oy
    u = px * dx + py * dy
    v = -px * dy + py * dx
    inside = (u / a) ** 2 + (v / b) ** 2 <= 1.0
    return dr[inside].astype(np.int32), dc[inside].astype(np.int32)


def disc_offsets(radius: float, cell: float) -> tuple[np.ndarray, np.ndarray]:
    """Cells whose centers fall inside a crown seen from above."""
    n = math.ceil(radius / cell) + 1
    dc, dr = np.meshgrid(np.arange(-n, n + 1), np.arange(-n, n + 1))
    inside = (dc * cell) ** 2 + (dr * cell) ** 2 <= radius**2
    if not inside.any():
        inside[n, n] = True
    return dr[inside].astype(np.int32), dc[inside].astype(np.int32)


def stamp_indices(grid: Grid, xs, ys, offsets: tuple[np.ndarray, np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Flat grid indices covered by the same offset pattern placed at each (x, y).

    Returns (idx, owner): idx[k] is a grid cell, owner[k] the position in xs it came from.
    """
    c, r = grid.col_row(xs, ys)
    dr, dc = offsets
    rows = r[:, None] + dr[None, :]
    cols = c[:, None] + dc[None, :]
    ok = (rows >= 0) & (rows < grid.ny) & (cols >= 0) & (cols < grid.nx)
    owner = np.broadcast_to(np.arange(len(c))[:, None], rows.shape)[ok]
    return (rows[ok] * grid.nx + cols[ok]).astype(np.int64), owner


# --- expected values: crowns that may or may not stand (canopy_pipeline.growth) --------------------
SUBSAMPLES = 8  # per cell side, when working out the share of a cell a crown or shadow covers


def _cell_shares(inside, r_lo: int, r_hi: int, c_lo: int, c_hi: int, cell: float, ss: int):
    """(drow, dcol, share) for the cells r_lo..r_hi, c_lo..c_hi around a trunk cell: the share
    of each cell where inside(x, y) holds, from ss x ss points per cell. x and y are meters
    east and north of the trunk cell's center. Cells with no share are left out."""
    u = (np.arange((c_hi - c_lo + 1) * ss) + 0.5) / ss + c_lo - 0.5
    v = (np.arange((r_hi - r_lo + 1) * ss) + 0.5) / ss + r_lo - 0.5
    px, py = np.meshgrid(u * cell, v * cell)
    share = inside(px, py).reshape(r_hi - r_lo + 1, ss, c_hi - c_lo + 1, ss).mean(axis=(1, 3))
    dr, dc = np.nonzero(share > 0)
    return (dr + r_lo).astype(np.int32), (dc + c_lo).astype(np.int32), share[dr, dc]


def disc_fractions(radius: float, cell: float, ss: int = SUBSAMPLES) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(drow, dcol, share): the share of each cell a crown seen from above covers, the trunk at
    its cell's center. Unlike disc_offsets the shares add up to the crown's true area, which
    matters when a crown is only a few cells wide."""
    n = math.ceil(radius / cell) + 1
    return _cell_shares(lambda x, y: x**2 + y**2 <= radius**2, -n, n, -n, n, cell, ss)


def crown_fractions(radius: float, height: float, sun: Sun, cell: float, base_frac: float,
                    ss: int = SUBSAMPLES) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """(drow, dcol, share): the share of each cell one tree's shadow covers. The same ellipse
    as crown_offsets, without the half-meter floor on its width."""
    rz = max(0.5, (1 - base_frac) * height / 2)
    zc = height - rz
    cot = sun.cot
    tx, ty = sun.toward
    dx, dy = -tx, -ty  # shadow direction
    ox, oy = zc * cot * dx, zc * cot * dy
    a = math.hypot(radius, rz * cot)  # along the shadow direction
    b = radius
    ext = a + cell
    c_lo, c_hi = math.floor((ox - ext) / cell), math.ceil((ox + ext) / cell)
    r_lo, r_hi = math.floor((oy - ext) / cell), math.ceil((oy + ext) / cell)

    def inside(x, y):
        u = (x - ox) * dx + (y - oy) * dy
        v = -(x - ox) * dy + (y - oy) * dx
        return (u / a) ** 2 + (v / b) ** 2 <= 1.0

    return _cell_shares(inside, r_lo, r_hi, c_lo, c_hi, cell, ss)


def stamp_weighted(grid: Grid, xs, ys, dr: np.ndarray, dc: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The offset pattern (dr, dc) with a weight per offset, placed at each (x, y): (flat grid
    indices, the weight of each), clipped to the grid. A cell appears once per tree over it."""
    c, r = grid.col_row(xs, ys)
    rows = r[:, None] + dr[None, :]
    cols = c[:, None] + dc[None, :]
    ok = (rows >= 0) & (rows < grid.ny) & (cols >= 0) & (cols < grid.nx)
    return (rows[ok] * grid.nx + cols[ok]).astype(np.int64), np.broadcast_to(np.asarray(w)[None, :], rows.shape)[ok]


def expected_log_transmittance(
    grid: Grid, xs, ys, stands: list, sun: Sun, shade_factor: float, base_frac: float
) -> tuple[np.ndarray, np.ndarray]:
    """tree_log_transmittance for trees that may or may not stand.

    stands: a list of (positions into xs, states); the trees at those positions share states,
    a list of (crown radius m, height m, chance): the trees one of which may stand on the site,
    with the chance of each (they exclude each other; the chances sum to at most 1).

    The sun let through a cell by one site is 1 - shade_factor x the chance one of its trees
    shades the cell, a shadow's edge counting by the share of the cell it covers; sites are
    independent, so their logs add. Returns (cells, logT) with unique cells; expected shade
    there is 1 - exp(logT)."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    cells, logs = [], []
    for pos, states in stands:
        cover: dict[tuple[int, int], float] = {}
        for radius, height, p in states:
            if p <= 0 or radius <= 0:
                continue
            dr, dc, share = crown_fractions(radius, height, sun, grid.cell, base_frac)
            for r_, c_, f_ in zip(dr.tolist(), dc.tolist(), share.tolist(), strict=True):
                cover[(r_, c_)] = cover.get((r_, c_), 0.0) + p * f_
        if not cover or len(pos) == 0:
            continue
        off = np.array(list(cover), np.int32)
        q = np.minimum(np.array(list(cover.values()), np.float64), 1.0)
        flat, w = stamp_weighted(grid, xs[pos], ys[pos], off[:, 0], off[:, 1], np.log1p(-shade_factor * q))
        cells.append(flat)
        logs.append(w)
    if not cells:
        return np.zeros(0, np.int64), np.zeros(0, np.float32)
    flat, inv = np.unique(np.concatenate(cells), return_inverse=True)
    return flat, np.bincount(inv, weights=np.concatenate(logs)).astype(np.float32)


def _groups(radius: np.ndarray, height: np.ndarray, rq: float = 0.5, hq: float = 1.0):
    """Group trees by quantized crown size so each group shares one stamp pattern."""
    rk = np.maximum(1, np.round(radius / rq)).astype(np.int32)
    hk = np.maximum(2, np.round(height / hq)).astype(np.int32)
    key = rk.astype(np.int64) * 10000 + hk
    order = np.argsort(key, kind="stable")
    ks = key[order]
    bounds = np.flatnonzero(np.diff(ks)) + 1
    for part in np.split(order, bounds):
        if len(part):
            yield part, rk[part[0]] * rq, hk[part[0]] * hq


def tree_log_transmittance(
    grid: Grid, xs, ys, radius, height, sun: Sun, shade_factor: float, base_frac: float
) -> tuple[np.ndarray, np.ndarray]:
    """Sparse sum of log(1 - shade) over all tree shadows for one sun position.

    Returns (cells, logT) with unique cells; shade there is 1 - exp(logT).
    """
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    radius, height = np.asarray(radius, float), np.asarray(height, float)
    if len(xs) == 0:
        return np.zeros(0, np.int64), np.zeros(0, np.float32)
    lt = math.log(1 - shade_factor)
    all_idx = []
    for part, r, h in _groups(radius, height):
        idx, _ = stamp_indices(grid, xs[part], ys[part], crown_offsets(r, h, sun, grid.cell, base_frac))
        all_idx.append(idx)
    idx = np.concatenate(all_idx)
    cells, counts = np.unique(idx, return_counts=True)
    return cells, (counts * lt).astype(np.float32)


def full_shade(grid: Grid, height: np.ndarray, trees: dict, sun: Sun, shade_factor: float, base_frac: float) -> np.ndarray:
    """Shade fraction on the whole grid from buildings and trees (float32, [row, col])."""
    shade = building_shadow(height, grid.cell, sun).astype(np.float32)
    cells, logt = tree_log_transmittance(
        grid, trees["x"], trees["y"], trees["r"], trees["h"], sun, shade_factor, base_frac
    )
    flat = shade.reshape(-1)
    flat[cells] = np.maximum(flat[cells], 1 - np.exp(logt))
    shade[height > 0.5] = 0.0  # roofs are not where people stand; keep ground only
    return shade
