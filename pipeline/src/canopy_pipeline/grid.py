"""Regular grids in a district's local metric frame.

Each district has its own transverse Mercator frame centred on the district (true north up,
meters), so the browser can draw everything as meter offsets from one lon/lat origin. Arrays are
indexed [row, col] with row 0 at the SOUTH edge (y grows with row); images sent to the browser
are flipped there.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np


@dataclass(frozen=True)
class Grid:
    x0: float  # west edge, meters in the district frame
    y0: float  # south edge
    cell: float
    nx: int
    ny: int

    @classmethod
    def from_dict(cls, d: dict) -> Grid:
        return cls(float(d["x0"]), float(d["y0"]), float(d["cell"]), int(d["nx"]), int(d["ny"]))

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def shape(self) -> tuple[int, int]:
        return (self.ny, self.nx)

    @property
    def size(self) -> int:
        return self.nx * self.ny

    def col_row(self, x, y):
        """Cell containing each point (may be out of range)."""
        c = np.floor((np.asarray(x) - self.x0) / self.cell).astype(np.int64)
        r = np.floor((np.asarray(y) - self.y0) / self.cell).astype(np.int64)
        return c, r

    def centers(self) -> tuple[np.ndarray, np.ndarray]:
        xs = self.x0 + (np.arange(self.nx) + 0.5) * self.cell
        ys = self.y0 + (np.arange(self.ny) + 0.5) * self.cell
        return xs, ys

    def coarsen(self, factor: int) -> Grid:
        assert self.nx % factor == 0 and self.ny % factor == 0, "grid not divisible"
        return Grid(self.x0, self.y0, self.cell * factor, self.nx // factor, self.ny // factor)


def block_mean(a: np.ndarray, factor: int) -> np.ndarray:
    """Average non-overlapping factor x factor blocks (shape must divide)."""
    ny, nx = a.shape
    return a.reshape(ny // factor, factor, nx // factor, factor).mean(axis=(1, 3))


def gaussian_blur(a: np.ndarray, sigma_cells: float) -> np.ndarray:
    """Separable Gaussian blur with edge padding, numpy only."""
    if sigma_cells <= 0:
        return a.astype(np.float32, copy=True)
    rad = max(1, round(3 * sigma_cells))
    k = np.exp(-0.5 * (np.arange(-rad, rad + 1) / sigma_cells) ** 2)
    k = (k / k.sum()).astype(np.float32)
    out = a.astype(np.float32)
    for axis in (0, 1):
        p = np.pad(out, [(rad, rad) if ax == axis else (0, 0) for ax in (0, 1)], mode="edge")
        acc = np.zeros_like(out)
        n = out.shape[axis]
        for i, w in enumerate(k):
            sl = [slice(None), slice(None)]
            sl[axis] = slice(i, i + n)
            acc += w * p[tuple(sl)]
        out = acc
    return out
