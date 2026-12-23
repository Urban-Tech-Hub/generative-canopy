"""Shade plug-ins. Each engine turns a set of new trees into hourly shade on the district's
sidewalks and the mean shade change over the heat window (which feeds the heat step).

    geometric      synthetic stand-in: shadow geometry from building heights and crowns
    technion-drop  baseline shade, and optionally per-site shadow footprints, computed by the
                   Technion lab and dropped into S3 (see docs/app/shade-drop-contract.md)

Add an engine by subclassing ShadeEngine and registering it in ENGINES.

With config baseline.model on, the new trees are added to the shade of today's trees at their
size in the horizon year (canopy_pipeline.baseline_map) instead of today's shade, whatever the
engine. The change handed to the heat step is still measured from today's shade, so it holds
both what today's trees do by then and what the new trees add.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import numpy as np

from .. import baseline_map
from ..store import Store, read_npz
from .geometry import expected_log_transmittance, tree_log_transmittance

if TYPE_CHECKING:
    from ..district import DistrictData


@dataclass
class ShadeResult:
    engine: str
    # uint32 positions into dd.sw_cells whose shade the new trees change at some hour: against
    # today's shade, or with config baseline.model on against the shade of today's trees in
    # the horizon year
    sw_pos: np.ndarray
    sw_after: np.ndarray  # uint8 [hours, len(sw_pos)] shade after, 0..255
    win_cells: np.ndarray  # int64 flat 2 m grid cells whose window-mean shade differs from today's
    win_delta: np.ndarray  # float32 mean over heat-window hours of (after - today), -1..1


class ShadeEngine:
    name = "base"

    def __init__(self, store: Store, cfg: dict):
        self.store, self.cfg = store, cfg

    # --- what an engine customises ----------------------------------------------------------
    def baseline(self, dd: DistrictData) -> tuple[np.ndarray, np.ndarray]:
        """(base_sw [hours, n_sw] uint8, base_win [win_hours, ny, nx] uint8)."""
        return dd.base_sw, dd.base_win

    def new_tree_shade(self, dd: DistrictData, hour_i: int, sites: dict) -> tuple[np.ndarray, np.ndarray]:
        """(cells, shade 0..1) cast by the new trees at one hour, cells unique.

        sites holds x and y per tree and either r and h (crown radius and height: every tree
        stands) or stands (canopy_pipeline.growth: the trees that may stand on each site in the
        horizon year, with their chances; the shade is then an expected value)."""
        if "stands" in sites:
            cells, logt = expected_log_transmittance(
                dd.grid, sites["x"], sites["y"], sites["stands"], dd.suns[hour_i],
                self.cfg["crownShadeFactor"], self.cfg["crownBaseFraction"],
            )
            return cells, 1 - np.exp(logt)
        cells, logt = tree_log_transmittance(
            dd.grid, sites["x"], sites["y"], sites["r"], sites["h"], dd.suns[hour_i],
            self.cfg["crownShadeFactor"], self.cfg["crownBaseFraction"],
        )
        return cells, 1 - np.exp(logt)

    # --- shared composition -----------------------------------------------------------------
    def scenario(self, dd: DistrictData, sites: dict | None) -> ShadeResult:
        """The shade of one setting. sites None: no new trees, which only differs from today
        with config baseline.model on."""
        today_win = self.baseline(dd)[1]
        then = baseline_map.then_base(self.store, self.cfg, dd)
        # the shade the new trees are added to
        base_sw, base_win = then if then is not None else self.baseline(dd)
        ground = dd.ground.reshape(-1)
        n_sw = len(dd.sw_cells)
        changed_sw: dict[int, tuple[np.ndarray, np.ndarray]] = {}
        win_parts_c, win_parts_v = [], []
        for hi, hour in enumerate(dd.hours):
            if sites is None:
                break
            cells, new = self.new_tree_shade(dd, hi, sites)
            keep = ground[cells]
            cells, new = cells[keep], new[keep]
            if len(cells) == 0:
                continue
            pos = np.searchsorted(dd.sw_cells, cells)
            pos_c = np.minimum(pos, n_sw - 1)
            on_sw = (pos < n_sw) & (dd.sw_cells[pos_c] == cells)
            p = pos_c[on_sw]
            before = base_sw[hi, p].astype(np.float32) / 255
            after = 1 - (1 - before) * (1 - new[on_sw])
            changed_sw[hi] = (p, after)
            if hour in dd.win_hours:
                wi = dd.win_hours.index(hour)
                b = base_win[wi].reshape(-1)[cells].astype(np.float32) / 255
                a = 1 - (1 - b) * (1 - new)
                win_parts_c.append(cells)
                win_parts_v.append(a - b)

        if changed_sw:
            sw_pos = np.unique(np.concatenate([v[0] for v in changed_sw.values()]))
        else:
            sw_pos = np.zeros(0, np.int64)
        sw_after = base_sw[:, sw_pos].copy()
        for hi, (p, after) in changed_sw.items():
            j = np.searchsorted(sw_pos, p)
            sw_after[hi, j] = np.clip(np.round(after * 255), 0, 255).astype(np.uint8)

        if then is not None:
            # what today's trees change by the horizon year, everywhere, plus the new trees
            if "then_win_delta" not in dd.extra:
                d = (base_win.astype(np.float32) - today_win.astype(np.float32)).mean(axis=0) / 255
                dd.extra["then_win_delta"] = d.reshape(-1)
            delta = dd.extra["then_win_delta"].copy()
            for cells, v in zip(win_parts_c, win_parts_v, strict=True):
                delta[cells] += v / len(dd.win_hours)  # cells are unique within one hour
            win_cells = np.flatnonzero(delta != 0)
            win_delta = delta[win_cells].astype(np.float32)
        elif win_parts_c:
            allc = np.concatenate(win_parts_c)
            win_cells, inv = np.unique(allc, return_inverse=True)
            win_delta = (np.bincount(inv, weights=np.concatenate(win_parts_v)) / len(dd.win_hours)).astype(np.float32)
        else:
            win_cells, win_delta = np.zeros(0, np.int64), np.zeros(0, np.float32)
        return ShadeResult(self.name, sw_pos.astype(np.uint32), sw_after, win_cells, win_delta)


class GeometricShade(ShadeEngine):
    name = "geometric"


class TechnionDropShade(ShadeEngine):
    """Uses files the Technion lab dropped and shade/technion.py ingested. The ingest already
    re-baselined the district (baseline shade is theirs); this engine adds their per-candidate
    shadow footprints when they supply them:

    pipeline-data/<v>/<d>/shade/technion/stamps.npz   optional per-candidate shadow footprints

    Candidates missing from the stamp library fall back to the geometric footprint, and the
    result records how many did so it is visible in the summary.
    """

    name = "technion-drop"

    def _dir(self, dd: DistrictData) -> str:
        return f"pipeline-data/{self.cfg['dataVersion']}/{dd.id}/shade/technion/"

    def _stamps(self, dd):
        key = "technion_stamps"
        if key not in dd.extra:
            p = self._dir(dd) + "stamps.npz"
            dd.extra[key] = read_npz(self.store, p) if self.store.exists(p) else None
        return dd.extra[key]

    def new_tree_shade(self, dd, hour_i, sites):
        lib = self._stamps(dd)
        if lib is None or "cand" not in sites:
            return super().new_tree_shade(dd, hour_i, sites)
        # stamps.npz: offsets[hour] is a CSR layout over candidate ids:
        #   ptr_<h> (n_cand+1), cell_<h> (flat cells, row 0 = south: the ingest flips the
        #   delivered north-up order), val_<h> (uint8 shade 0..255)
        ptr, cell, val = lib[f"ptr_{hour_i}"], lib[f"cell_{hour_i}"], lib[f"val_{hour_i}"]
        cand = np.asarray(sites["cand"], np.int64)
        have = (ptr[cand + 1] - ptr[cand]) > 0
        parts_c, parts_l = [], []
        for ci in cand[have]:
            s, e = ptr[ci], ptr[ci + 1]
            parts_c.append(cell[s:e].astype(np.int64))
            parts_l.append(np.log(np.clip(1 - val[s:e].astype(np.float32) / 255, 1e-4, 1)))
        missing = {k: np.asarray(v)[~have] for k, v in sites.items() if k in ("x", "y", "r", "h")}
        if len(missing["x"]):
            c2, l2 = tree_log_transmittance(
                dd.grid, missing["x"], missing["y"], missing["r"], missing["h"], dd.suns[hour_i],
                self.cfg["crownShadeFactor"], self.cfg["crownBaseFraction"],
            )
            parts_c.append(c2)
            parts_l.append(l2)
        if not parts_c:
            return np.zeros(0, np.int64), np.zeros(0, np.float32)
        allc = np.concatenate(parts_c)
        cells, inv = np.unique(allc, return_inverse=True)
        logt = np.bincount(inv, weights=np.concatenate(parts_l))
        return cells, (1 - np.exp(logt)).astype(np.float32)


ENGINES: dict[str, type[ShadeEngine]] = {
    GeometricShade.name: GeometricShade,
    TechnionDropShade.name: TechnionDropShade,
}


def get_engine(name: str, store: Store, cfg: dict) -> ShadeEngine:
    try:
        return ENGINES[name](store, cfg)
    except KeyError:
        raise ValueError(f"unknown shade engine {name!r}; have {sorted(ENGINES)}") from None
