# Placement engine API

As of Dec 10, 2026. Version 1. Code: `pipeline/src/canopy_pipeline/placement/`.

A placement engine decides which candidate sites in a district get a tree. It is the first of the
pipeline's four steps, and like shade and heat it can be replaced without touching the others.
This page is the specification: what an engine receives, what it returns, the rules it must keep,
and how to add and compare engines.

- [In one minute](#in-one-minute)
- [What an engine receives](#what-an-engine-receives)
- [What it returns](#what-it-returns)
- [Hard rules](#hard-rules)
- [What the pipeline does with a layout](#what-the-pipeline-does-with-a-layout)
- [Adding an engine](#adding-an-engine)
- [Comparing engines](#comparing-engines)
- [Seeing a layout](#seeing-a-layout)
- [Limits of version 1](#limits-of-version-1)

## In one minute

```python
# pipeline/src/canopy_pipeline/placement/my_engine.py
import numpy as np

from .common import eligible, scores, take_in_order
from .engines import PlacementEngine, register


@register
class MyEngine(PlacementEngine):
    name = "my-engine-v1"

    def place(self, dd):
        ok = eligible(dd, self.cfg)                 # candidates an engine may plant
        sc = scores(dd, self.cfg, ok)               # the tool's site score, 0..1
        order = np.flatnonzero(ok)[np.argsort(-sc[ok], kind="stable")]
        return take_in_order(dd, self.cfg, order)   # keeps the hard rules for you
```

Add `from . import my_engine` at the bottom of `placement/engines.py`, then:

```bash
uv run canopy place --district 202          # your engine beside the others
uv run pytest -q pipeline/tests/test_placement.py   # the contract test now covers it
```

## What an engine receives

`place(self, dd)` gets one district as a `DistrictData` (`pipeline/src/canopy_pipeline/district.py`).
`self.cfg` is `config/app.json`; `self.params` is the engine's own settings, the object at config
`placement.<engine name>` (empty when absent).

An engine is called once per district and never sees a setting: it lays out every land tier
together, as if all four switches were on.

**Candidate sites, `dd.cand`.** A dict of numpy arrays, one entry per candidate. Candidates come
from the planting sites file ([planting-sites-contract.md](planting-sites-contract.md)) through
`scripts/build_app_data.py`. An index into these arrays is the identity of a site.

| Key | Type | Meaning |
|---|---|---|
| `x`, `y` | float32 | Meters east and north of the district origin (the frame in `dd.meta["crs"]`) |
| `cls` | uint8 | Land class, an index into config `landClasses` (0 is `street`) |
| `size` | uint8 | Tree size, an index into config `treeSizes` (crown diameter and height) |
| `lot` | int32 | Tax lot, an index into the district's lots; -1 off every lot |
| `paved` | uint8 | 1 if the site stands on paved ground that would be opened up |
| `bed` | uint8 | 1 for an existing street-tree bed (NYC Parks' empty planting spaces): a fixed place. 0 for one of the many spots on other ground |
| `gain` | float32 | New shade the tree would cast on ground that is sunny today, in m²-hours over 8 AM to 5 PM; sidewalk counts fully, other ground a quarter |
| `prox` | uint8, [n, 4] | Closeness to each priority component (config `priorityComponents` order): 255 at the place, 0 at its radius or beyond |
| `heat` | uint8 | Felt heat today at the site, 0 (coolest in the district) to 255 |
| `owner` | int32 | Index into the named public owners, -1 otherwise. Not for placement |

`config.candidate_tiers(cfg, dd.cand)` gives each candidate's land tier (0 street, 1 public,
2 private, 3 paved): a site on paved ground is in the paved tier whatever its land class.

**The district.** All grids are `[row, col]` with row 0 at the south edge.

| Attribute | Meaning |
|---|---|
| `dd.grid` | The 2 m grid: `x0`, `y0`, `cell`, `nx`, `ny`, and `col_row(x, y)` |
| `dd.cd` | bool grid: inside the district line. The 300 m around it is context only |
| `dd.canopy` | bool grid: under tree canopy today (2021) |
| `dd.ground` | bool grid: not a building |
| `dd.sw_cells`, `dd.base_sw` | Sidewalk cells (flat indices) and their shade today per hour, 0..255 |
| `dd.sw_near` | Per sidewalk cell, a bit per priority component it is near |
| `dd.hours`, `dd.suns` | The ten hours, and the sun's elevation and azimuth at each |
| `dd.canopy_today_pct`, `dd.cd_cells` | District canopy today, and the district's cell count |

**The candidates are every spot a tree could stand, not a layout.** Outside the street beds they
lie 4 ft apart, 0.3 to 1.3 million per district, and the planting sites file applies no spacing
([planting-sites-contract.md](planting-sites-contract.md), "Who decides what"). Spacing them and
choosing among them is the engine's whole job.

**Config the rules read.** `siting.spacingM` (meters: `streetBed` for an existing bed, `paved`
for a site on paved ground, then by land class, then `default`; `spacing_m` applies it),
`siting.maxPerLot` (by land class; no entry, no cap), `treeSizes`, `landTiers`, `selection.score`.

**Helpers, `placement/common.py`.** `eligible`, `in_district`, `spacing_m`, `lot_cap`,
`crown_discs` and `crown_cells` (a crown's footprint on the grid), `canopy_added`, `score_parts`
and `scores`, and `take_in_order` (one greedy pass over an order you choose). Use any or none.

## What it returns

A 1-D integer numpy array: the indices into `dd.cand` of the sites that get a tree, each at most
once, in any order. Nothing else. The pipeline works out the tier of each.

The result must be **deterministic**: the same district and config give the same array. Seed any
random generator from the district id and config, never from the clock.

## Hard rules

`placement.problems(dd, cfg, idx)` returns the rules a layout breaks, as sentences. The pipeline
calls it on every layout, and a layout that breaks one stops the build (`PlacementError`), so no
broken layout reaches stored results.

1. `idx` holds whole numbers that index `dd.cand`, each at most once.
2. Every site is eligible: inside the district line, on a land class that has a land tier.
3. No two sites stand closer than the larger of their two spacings (`siting.spacingM`).
4. No tax lot takes more trees than its cap (`siting.maxPerLot`).
5. Every crown adds canopy: at least a quarter of it stands over ground with no canopy today
   (`common.MIN_NEW_CANOPY_SHARE`).

Everything else is the engine's choice: which sites, in what order, by what objective.

Two properties hold by construction and need no check. No tree is placed in the buffer (rule 2).
A combination of switches is exactly its switches added together, because a switch only filters
the one layout by land tier.

## What the pipeline does with a layout

- `placement.place_district(dd, cfg, engine=None)` runs the engine config `engines.placement`
  names (or the one passed), checks the rules, sorts the sites by land tier, and keeps the result
  with the district. It returns a `Placement`: `engine`, `idx`, `tier`, `seconds`.
- `select.select_sites` takes the trees of the tiers whose switch is on. Shade and heat run on those.
- The where-to-start bands (`select.start_bands`) rank a setting's trees by the tool's site score,
  whatever engine placed them.
- `summary.json` records the engine's name under `engines.select`.

The engine is not part of a setting's hash. A change of engine, or of an engine's behavior,
therefore needs a new `resultsVersion` in `config/app.json` before results are stored for others.
Give a changed algorithm a new name or version suffix as well.

## Adding an engine

1. Write a module in `placement/` with a `PlacementEngine` subclass, a unique `name`, and
   `@register` ([In one minute](#in-one-minute)).
2. Import it at the bottom of `placement/engines.py`.
3. Run `uv run pytest -q pipeline`. `test_every_engine_keeps_the_contract` runs on every registered
   engine: the hard rules, determinism, and that switches add up.
4. Run `uv run canopy place` and put the table in the pull request.
5. To make it the tool's engine, set `engines.placement` and bump `resultsVersion`. That is a
   decision for the project lead, in its own pull request.

Engines registered today:

| Name | What it does |
|---|---|
| `switches-v1` | The tool's engine. One greedy pass: land tiers in order (street, public, private, paved), best site score first inside a tier, ties by index |
| `unranked-v0` | The same pass with no score, taking candidates in stored order. A floor to compare against, and the shortest example |

## Comparing engines

```bash
uv run canopy place [--district 202 ...] [--engine NAME ...] [--geojson DIR]
```

Runs each engine on each district and prints one row per engine. It stores nothing. It exits 1 if
any engine breaks a rule, and prints the rules broken.

```
202 Bronx 2: 918,895 candidate sites, 918,861 eligible; canopy today 10.0%
engine             trees   street   public  private    paved  canopy   +pts  shade gain  score  min m    sec  rules
switches-v1       15,099      805    2,591    1,451   10,252   23.0%   13.0   2,147,218  0.348    3.2    0.9  ok
unranked-v0       17,128      810    2,983    1,637   11,698   24.4%   14.5   2,296,861  0.331    3.2    0.8  ok
```

| Column | Meaning (`placement.metrics`) |
|---|---|
| trees, and one column per land tier | New trees with every switch on |
| canopy, +pts | District canopy with those trees, and the points added. Crowns are counted together, overlaps once. Every tree is at the crown it is spaced for (27 ft) and alive, so engines compare on the same footing; the app shows each tree at its 2040 size ([growth-model.md](growth-model.md)), which gives lower figures |
| shade gain | Sum of `gain` over the trees, m²-hours. Shadows of neighbors that overlap are counted twice, so it is an upper bound and not the shade step's figure |
| score | Mean site score (config `selection.score`) |
| min m | Smallest distance between two new trees |
| sec | Time the engine took |

**Read the example before designing an engine.** `switches-v1` takes the best-scoring spots
first. `unranked-v0` ignores the score and takes spots in the order they are stored, which is row
by row. The rows pack tighter: 2,000 more trees, more canopy and more shade in total. Best first
puts each tree in a better spot (score 0.348 against 0.331) and leaves gaps between them. Neither
is good at both. Brooklyn 5 and Queens 4 show the same: 32,788 against 36,594 trees, and 10,689
against 11,709.

## Seeing a layout

`--geojson DIR` writes each layout as `DIR/<district>_<engine>.geojson`: points in longitude and
latitude with `candidate`, `tier`, `land_class`, `size`, `paved` and `score`. Open it in QGIS or
drop it on geojson.io.

To see an engine in the tool itself, on your own machine:

```bash
# set engines.placement.precompute in config/app.json to your engine, then
uv run canopy precompute --district 202 --force
uv run canopy serve --app app/dist            # http://127.0.0.1:8787
```

`--force` overwrites the stored settings in your local `build/app-data`. That folder is ignored by
git and only a maintainer uploads it. Do not commit the config change unless the pull request is
about changing the tool's engine.

## Limits of version 1

These are known, and each is a reasonable subject for a proposal (open an issue first).

- **A greedy pass packs loosely.** Both engines take spots one at a time and never move a tree
  once placed. Taking the best spot first leaves gaps too small for another tree, which is why
  `switches-v1` plants fewer trees than a pass in grid order.
- **An engine chooses among points; it cannot place a tree anywhere else.** An engine that works
  on polygons of plantable ground would need those polygons in `DistrictData`.
- **Tree size comes with the candidate.** An engine cannot yet choose a size class for a site. The
  size is a column of the sites file, or config `siting.sites.size` where the file gives none.
- **`gain` is per tree.** It ignores the shadow of other new trees, so an engine that maximizes its
  sum will over-plant where shadows overlap. The shade step computes the true figure, per setting.
- **One layout per district.** An engine cannot return a different layout for a different
  combination of switches. That is by design: it is what makes switches add up.
