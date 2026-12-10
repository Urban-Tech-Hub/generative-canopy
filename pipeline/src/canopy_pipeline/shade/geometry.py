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
