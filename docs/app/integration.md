# Integration points

As of Dec 10, 2026.

Where work done outside the core of the tool plugs in. Each point has a format or an interface,
a check that fails loudly when it is broken, and one page that specifies it. If your change fits
one of these, you should not need to edit anything else.

```
 sources                      planting land layer                 tool data build             pipeline (per setting)            browser
 ───────                      ───────────────────                 ───────────────             ──────────────────────            ───────
 NYC Open Data, DCP,   ──►    scripts/planting_land.py    ──►     scripts/build_app_data.py   select ► shade ► heat ► summarize  app/
 TNC, Technion                canopy_pipeline.landclass           (candidates, grids,          │        │       │
   │                                 │                             priority places)            │        │       └ heat engine    [5]
   │                                 ▼                                    ▲                    │        └ shade engine           [4]
   └ [1] dataset registry     [2] planting sites file  ───────────────────┘                    └ [3] placement engine
     config/datasets.json         <cd>_tree_sites.gpkg                                             canopy_pipeline.placement
```

| # | Point | You change it when | Specified in | Checked by |
|---|---|---|---|---|
| 1 | **Dataset registry**, `config/datasets.json` | You add, replace or retire a data source | [datasets.md](datasets.md) (rendered from the registry) | `scripts/render_datasets.py --check`; the data build refuses a source that is not registered (`USES` in `build_app_data.py`) |
| 2 | **Planting sites file**, `<cd>_tree_sites.gpkg`, and the **owner split**, `canopy_pipeline.landclass` | You change where trees could stand, or who controls a lot | [planting-sites-contract.md](planting-sites-contract.md) | `scripts/check_planting_sites.py`; `pipeline/tests/test_sites.py` |
| 3 | **Placement engine**, `canopy_pipeline.placement` | You change which candidate sites get a tree | [placement-api.md](placement-api.md) | `placement.problems` on every layout; `pipeline/tests/test_placement.py`; `canopy place` |
| 4 | **Shade engine**, `canopy_pipeline.shade`; Technion raster drops | You change how shade is computed, or bring in the lab's results | [shade-drop-contract.md](shade-drop-contract.md), [technion-integration.md](technion-integration.md) | `pipeline/tests/test_technion.py`, `test_geometry.py` |
| 5 | **Heat engine**, `canopy_pipeline.heat` | You wire Infrared.city or change the stand-in | [heat-model.md](heat-model.md) | `pipeline/tests/test_pipeline.py` |

Points 1 to 3 are documented for contributors as of this date. Points 4 and 5 have the same shape
(a registry of engines chosen by config `engines`) and are the project lead's for now.

## Rules that hold across all of them

- **`config/app.json` is the single source** for land classes, land tiers, tree sizes, switches and
  engine choices. The data build, the pipeline and the app all read it. Ids used in files must be
  ids from it.
- **A change that alters results needs a new `resultsVersion`.** Stored results are never
  overwritten, and the browser asks for them by a hash that includes the version. Contributors do
  not bump it in a feature pull request; say in the pull request that results change, and the
  project lead bumps it when the results are rebuilt.
- **Units.** Files exchanged between people are in EPSG:2263, feet, like the data package. Inside
  the pipeline everything is meters in each district's own frame, on a 2 m grid with row 0 at the
  south edge.
- **No private owner names, anywhere.** Not in files, not in logs committed to the repository, not
  in pull requests. Land class and BBL are enough.
- **The district line.** Trees are placed and counted only inside it. The 300 m around it is there
  because its buildings and trees shade the district.
- **Every source is registered and credited.** TNC's layers are CC BY-NC-SA: non-commercial, with
  credit, and anything derived carries the same license.

## Not an integration point yet

These come up in the January work and have no interface today. Propose one in an issue before
building against the internals.

- **Technion's street and sidewalk segments** as a shared unit for priority places, canopy per
  segment and reporting ([technion-integration.md](technion-integration.md), "The shared unit").
  The tool works on 2 m cells and has no segment layer.
- **Tree size classes and growth.** A first model is on since results `r10`
  ([growth-model.md](growth-model.md), Dec 21, 2026). Sites are still spaced by the three numbers
  in config `treeSizes`, with every planned site at `m`. The model takes a size class and a site type
  per site once the planting sites file carries them (its section "Stand-ins until the sites file
  says more"); the columns are not specified yet.
- **Dense candidates** for the placement engine ([placement-api.md](placement-api.md),
  "Limits of version 1").
