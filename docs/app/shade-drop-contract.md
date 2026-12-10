# Shade drop contract, `gc-shade-drop/0`

**Draft for agreement with the Technion Big Data Architectural Lab.** This is how shade computed by
the lab's model gets into the Generative Canopy planning tool. The lab runs their model and drops
files. The tool ingests them, and from then on its "today" shade and its per-tree shade come from
the lab instead of the tool's geometric stand-in. Anything here can change before the first real
drop; the version string changes with it.

**Optional route.** This was drafted before we saw Technion's calculator, which works per street,
not per raster cell. The main exchange is now the street tables and shade curves described in
[technion-integration.md](technion-integration.md). This contract applies only if the lab also
shares hourly shade rasters for the map.

**Update, Dec 7, 2026.** We now ask for the baseline only: today's shade for the ten hours 8 AM to
5 PM (item T7 in technion-integration.md). Stamps are no longer asked for, and the hours below
(9 to 19) change with the next version of this contract.

## What we send you: the kit

For each district, `uv run canopy technion-kit` writes `outbox/technion/<district>/`:

**`grid.json`** describes the frame, the grid, the day and the sun.

| Key | Meaning |
|---|---|
| `crs` | PROJ string of the tool's local frame: transverse Mercator on WGS84, in meters, centered on `origin` |
| `grid` | `x0`, `y0` (south-west corner, m), `cell` (2.0 m), `nx`, `ny`, `extent` [xmin, ymin, xmax, ymax]. Covers the district plus a 300 m buffer |
| `designDay` | `2026-07-21`, America/New_York, UTC−4 |
| `hours` | `[9, 10, …, 19]`: one result per hour, at the top of the hour, local daylight time |
| `sun` | elevation and azimuth (degrees, clockwise from north) at each hour, as the tool computes them. Please use these, so both sides agree on the sun |
| `treeSizes` | crown diameter and height for the small, medium and large trees (placeholders for now) |
| `dataVersion` | the version of the district files the ids below belong to |

Bronx CD 2 example: `nx` 1840, `ny` 2180, extent −1650, −2160 to 2030, 2200 m.

**`candidates.csv`** lists every site where the tool may place a tree:

```
id,x_m,y_m,crown_diameter_m,height_m
0,-1056.42,1388.16,11,14
```

Coordinates are in the `crs` frame. Ids are 0-based and stay stable within a `dataVersion`.
Bronx CD 2 has 47,247 candidates.

To work in EPSG:2263 instead, transform with the PROJ string, for example in Python:

```python
from pyproj import Transformer
t = Transformer.from_crs(grid["crs"], "EPSG:2263", always_xy=True)  # meters in, US feet out
```

## What you send back: a drop

A drop is one folder per district and delivery. Upload `manifest.json` **last**: its arrival
marks the drop as complete. Upload to `s3://<data bucket>/inbox/technion/<drop-id>/` if you have
upload access; otherwise send the folder and we place it.

```
inbox/technion/<drop-id>/
  manifest.json
  baseline_h09.tif … baseline_h19.tif     (or .npy)
  stamps.npz                              (optional)
```

`<drop-id>` is any name, for example `2027-01-15-bx2`.

### `manifest.json`

```json
{
  "contract": "gc-shade-drop/0",
  "district": "202",
  "designDay": "2026-07-21",
  "hours": [9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19],
  "model": {"name": "your model name", "version": "1.2", "notes": "anything useful"},
  "baseline": {
    "format": "geotiff",
    "files": {"9": "baseline_h09.tif", "10": "baseline_h10.tif", "...": "...", "19": "baseline_h19.tif"}
  },
  "stamps": {"file": "stamps.npz"}
}
```

`district` is one of `202`, `305` or `404`. `designDay` and `hours` must match the kit exactly.
`model` is stored with every result computed from the drop and shown in the app. Leave out
`stamps` if you send only the baseline.

### Baseline: today's shade, one raster per hour

The value is the **fraction of the ground in shade**, at the hour's sun position: 0 means full
sun, 1 means full shade. It covers shade from buildings, terrain and today's trees (2021 leaf-on
canopy) as cast on the ground.

Either format works:

- **GeoTIFF** (`"format": "geotiff"`): any CRS and resolution, as long as the CRS is set. EPSG:2263
  at 0.5 m, matching the data package, is expected. Band 1 is read; nodata is treated as no
  shade. The tool averages it onto its 2 m grid. Values may be 0–1, 0–100 or 0–255; the scale is
  read from the file's largest value (over 1.5 means 0–100, over 100.5 means 0–255).
- **NPY** (`"format": "npy"`): already on the kit's grid, shape `[ny, nx]`, float, 0–1, with
  **row 0 at the north edge** (`y = y0 + ny × cell`) and column 0 at the west edge (`x0`).

### Stamps: shade from each new tree (optional)

Without stamps, the tool draws each new tree's shadow with its own geometric model on top of
your baseline. With stamps, it uses yours.

A stamp is the shade a single tree, standing at a candidate site, casts on the ground at one
hour: the fraction of each 2 m cell it shades, ignoring every other new tree. The tool combines
trees and baseline per cell as `after = 1 − (1 − baseline) × Π(1 − stamp)`, so overlapping
shadows do not double count.

`stamps.npz` (written with `numpy.savez` or `numpy.savez_compressed`) holds three arrays per
hour index `h`. `h = 0` is 9 AM and `h = 10` is 7 PM. Together the three arrays are a CSR layout
over candidate ids:

| Array | dtype | Length | Meaning |
|---|---|---|---|
| `ptr_<h>` | int32 or int64 | number of candidates + 1 | candidate `i`'s cells are `cell_<h>[ptr[i]:ptr[i+1]]`; `ptr[0] = 0` and `ptr[-1] = len(cell_<h>)` |
| `cell_<h>` | int32 or int64 | total cells | flat cell index `row × nx + col`, **row 0 at the north edge**, as in NPY files |
| `val_<h>` | uint8 | total cells | shade fraction × 255 |

A candidate with no cells (`ptr[i] == ptr[i+1]`) falls back to the tool's geometric shadow, so a
partial delivery is fine. The ingest checks lengths, order, dtype and grid bounds, and rejects
the drop with a reason if any check fails.

Sketch:

```python
ptr, cells, vals = [0], [], []
for i in range(n_candidates):
    c, v = shadow_of_tree(i, hour)        # flat cell indices (row 0 = north) and 0..1 fractions
    cells.append(c); vals.append(np.round(v * 255).astype(np.uint8)); ptr.append(ptr[-1] + len(c))
arrays[f"ptr_{h}"] = np.array(ptr); arrays[f"cell_{h}"] = np.concatenate(cells); arrays[f"val_{h}"] = np.concatenate(vals)
```

## What happens on our side

1. The ingest checks the manifest and every file, then writes `_ingest_report.json` into the drop
   folder: `ok`, any `problems`, and sidewalk shade by hour as a sanity check.
2. On success, it re-baselines the district. Sidewalk shade, the heat baseline, the site scores
   and the browser's "today" files all move to your shade. The previous files are kept as
   `*.prev.*`.
3. An operator then sets `engines.shade` to `technion-drop` in `config/app.json`, bumps
   `resultsVersion` (old results stay cached under their old hashes but stop being used), runs
   precompute and redeploys. From then on, every scenario uses your baseline and, where present,
   your stamps.

## Questions for the lab

1. Can you produce stamps for all candidate sites? There are 47,247 in Bronx CD 2, 114,531 in
   Brooklyn CD 5 and 37,379 in Queens CD 4, each at 11 hours. If not, which subset matters most?
2. Ground-level shade, or shade at pedestrian height (about 1.5 m)? The tool currently means the
   ground.
3. Are the placeholder tree sizes reasonable, or should the kit carry species-specific crowns from
   your model?
4. Would you rather upload with your own scoped AWS credentials, or send the files to us?
