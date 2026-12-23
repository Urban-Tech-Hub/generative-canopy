"""Building blocks of the per-district data build, shared by scripts/build_app_data.py (real
geometry), the tests (a tiny made-up district) and the Technion ingest (re-baselining), so all
three produce data the same way."""

from __future__ import annotations

import numpy as np

from .grid import Grid, block_mean, gaussian_blur
from .heat import normalize, standin_raw
from .shade.geometry import Sun, crown_offsets, full_shade, stamp_indices
from .store import Store, read_json, read_npz, write_array, write_json, write_npz


def baseline_shade(grid: Grid, height: np.ndarray, trees: dict, suns: list[dict], cfg: dict, log=None) -> np.ndarray:
    """uint8 [hours, ny, nx] shade today from buildings and existing trees."""
    out = np.zeros((len(suns),) + grid.shape, np.uint8)
    for hi, s in enumerate(suns):
        sh = full_shade(grid, height, trees, Sun(s["elevation"], s["azimuth"]), cfg["crownShadeFactor"], cfg["crownBaseFraction"])
        out[hi] = np.round(sh * 255).astype(np.uint8)
        if log:
            log(s, sh)
    return out


def heat_inputs(grid: Grid, ground, road, sidewalk, green, in_aoi, base_win: np.ndarray, seed: int) -> dict:
    """10 m static surface features, then the baseline (heat_baseline)."""
    f = round(10 / grid.cell)
    g10 = grid.coarsen(f)
    gfrac = block_mean(ground.astype(np.float32), f)
    h = {
        "road": block_mean(road.astype(np.float32), f),
        "sidewalk": block_mean(sidewalk.astype(np.float32), f),
        "green": block_mean(green.astype(np.float32), f),
        "bfrac": 1 - gfrac,
    }
    h["imperv"] = np.clip(1 - h["green"] - h["bfrac"], 0, 1)
    h["bfrac_n"] = gaussian_blur(h["bfrac"], 1.5)
    h["ground_n"] = (gfrac * f * f).round().astype(np.uint8)
    rng = np.random.default_rng(seed)
    noise = gaussian_blur(rng.normal(0, 1, g10.shape).astype(np.float32), 3)
    h["noise"] = (0.02 * noise / max(float(noise.std()), 1e-6)).astype(np.float32)
    aoi10 = block_mean(in_aoi.astype(np.float32), f) > 0.5
    h["cells"] = np.flatnonzero((aoi10 & (h["bfrac"] < 0.7)).reshape(-1)).astype(np.uint32)
    for k in ("road", "sidewalk", "green", "bfrac", "imperv", "bfrac_n"):
        h[k] = h[k].astype(np.float32)
    return heat_baseline(h, grid, ground, base_win)


def heat_baseline(h: dict, grid: Grid, ground, base_win: np.ndarray) -> dict:
    """Baseline sun exposure per 10 m cell and the baseline stand-in heat, normalized so the
    district's baseline spans 0..1 (2nd to 98th percentile)."""
    f = round(10 / grid.cell)
    win_mean = base_win.astype(np.float32).mean(axis=0) / 255
    gn = h["ground_n"].astype(np.float32)
    h["base_shade10"] = np.where(gn > 0, block_mean(win_mean * ground, f) * f * f / np.maximum(gn, 1), 0).astype(np.float32)
    sun_exp = np.where(gn > 0, 1 - h["base_shade10"], 0).astype(np.float32)
    raw = standin_raw(h, sun_exp)
    vals = raw.reshape(-1)[h["cells"].astype(np.int64)]
    h["lo"], h["hi"] = np.float32(np.percentile(vals, 2)), np.float32(np.percentile(vals, 98))
    if h["hi"] - h["lo"] < 1e-3:
        h["hi"] = np.float32(h["lo"] + 1e-3)
    h["base_value"] = normalize(h, raw)
    return h


GAIN_STAMP_CELLS = 4_000_000  # shadow cells stamped at once in shade_gain


def shade_gain(grid: Grid, cand: dict, base_full: np.ndarray, sidewalk, ground, suns: list[dict], cfg: dict) -> np.ndarray:
    """Per candidate: m2-hours of new shade it would cast on ground that is sunny today, with
    sidewalks counting fully and other ground a quarter."""
    sw = sidewalk.reshape(-1)
    gr = ground.reshape(-1)
    n = len(cand["x"])
    gain = np.zeros(n, np.float64)
    sf = cfg["crownShadeFactor"]
    for si, size in enumerate(cfg["treeSizes"]):
        members = np.flatnonzero(cand["size"] == si)
        if not len(members):
            continue
        # A shadow is stamped from the tree's grid cell, so candidates of one size in one cell
        # share a gain: work it out once per cell, a slice of cells at a time to bound memory.
        col, row = grid.col_row(cand["x"][members], cand["y"][members])
        _, first, back = np.unique(row * (2**31) + col, return_index=True, return_inverse=True)
        ux, uy = cand["x"][members][first], cand["y"][members][first]
        per_cell = np.zeros(len(first), np.float64)
        for hi, s in enumerate(suns):
            offs = crown_offsets(size["crownDiameterM"] / 2, size["heightM"], Sun(s["elevation"], s["azimuth"]), grid.cell, cfg["crownBaseFraction"])
            left = 1 - base_full[hi].reshape(-1).astype(np.float32) / 255
            step = max(1, GAIN_STAMP_CELLS // max(len(offs[0]), 1))
            for a in range(0, len(first), step):
                idx, owner = stamp_indices(grid, ux[a:a + step], uy[a:a + step], offs)
                wgt = np.where(sw[idx], 1.0, np.where(gr[idx], 0.25, 0.0))
                per_cell[a:a + step] += np.bincount(
                    owner, weights=left[idx] * wgt * sf * grid.cell**2, minlength=len(ux[a:a + step]))
        gain[members] = per_cell[back]
    return gain.astype(np.float32)


def heat_at(grid: Grid, heat: dict, x, y) -> np.ndarray:
    """Baseline heat (uint8) at each point's 10 m cell."""
    f = round(10 / grid.cell)
    g10 = grid.coarsen(f)
    c, r = g10.col_row(x, y)
    v = heat["base_value"].reshape(-1)
    return np.round(v[np.clip(r, 0, g10.ny - 1) * g10.nx + np.clip(c, 0, g10.nx - 1)] * 255).astype(np.uint8)


def rebaseline(store: Store, cfg: dict, district_id: str, base_full: np.ndarray, source: dict) -> dict:
    """Replace a district's baseline shade (e.g. with the Technion model's) and recompute
    everything derived from it: sidewalk shade, baseline heat, each site's shade gain and the
    browser's 'today' files. The previous files are kept with a .prev suffix.

    base_full: uint8 [hours, ny, nx] on the district's 2 m grid, row 0 = south.
    """
    v = cfg["dataVersion"]
    pp, dp = f"pipeline-data/{v}/{district_id}/", f"data/{v}/{district_id}/"
    meta = read_json(store, pp + "meta.json")
    grid = Grid.from_dict(meta["grid2"])
    hours = cfg["hours"]
    if base_full.shape != (len(hours),) + grid.shape:
        raise ValueError(f"baseline shape {base_full.shape}, expected {(len(hours),) + grid.shape}")
    win = [hours.index(x) for x in hours if cfg["heatWindow"]["from"] <= x <= cfg["heatWindow"]["to"]]

    keys = ["grid.npz", "heat.npz", "candidates.npz"]
    for k in keys:
        store.write_bytes(pp + k.replace(".npz", ".prev.npz"), store.read_bytes(pp + k))
    for k in ("shade_base.u8", "heat_base.u8"):
        if store.exists(dp + k):
            store.write_bytes(dp + k.replace(".u8", ".prev.u8"), store.read_bytes(dp + k))

    g = read_npz(store, pp + "grid.npz")
    h = read_npz(store, pp + "heat.npz")
    c = read_npz(store, pp + "candidates.npz")
    ground = g["ground"].astype(bool)
    sw_cells = g["sw_cells"].astype(np.int64)
    sidewalk = np.zeros(grid.size, bool)
    sidewalk[sw_cells] = True
    sidewalk = sidewalk.reshape(grid.shape)
    base_full = base_full.copy()
    base_full[:, ~ground] = 0

    g["base_sw"] = base_full.reshape(len(hours), -1)[:, sw_cells]
    g["base_win"] = base_full[win]
    h = heat_baseline(h, grid, ground, g["base_win"])
    c["gain"] = shade_gain(grid, c, base_full, sidewalk, ground, meta["sun"], cfg)
    c["heat"] = heat_at(grid, h, c["x"], c["y"])
    write_npz(store, pp + "grid.npz", **g)
    write_npz(store, pp + "heat.npz", **h)
    write_npz(store, pp + "candidates.npz", **c)

    write_array(store, dp + "shade_base.u8", g["base_sw"])
    cells = h["cells"].astype(np.int64)
    write_array(store, dp + "heat_base.u8", np.round(h["base_value"].reshape(-1)[cells] * 255).astype(np.uint8))
    meta["baseline"] = {"shade": source}
    write_json(store, pp + "meta.json", meta)
    if store.exists(dp + "meta.json"):
        write_json(store, dp + "meta.json", meta)

    from .district import clear_cache

    clear_cache()
    return {"sidewalkShadeByHour": [float(x) for x in g["base_sw"].mean(axis=1) / 255]}
