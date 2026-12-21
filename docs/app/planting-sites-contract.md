# Planting sites file

As of Dec 10, 2026. Format 1. Code: `pipeline/src/canopy_pipeline/sites.py` (the rules),
`pipeline/src/canopy_pipeline/landclass.py` (the owner split).

The planting sites file is what the planting land layer hands the tool. It lists every place in a
district where a new tree could stand. `scripts/planting_land.py` writes it,
`scripts/check_planting_sites.py` checks it, and `scripts/build_app_data.py` reads it and turns
each site into a candidate for the placement engine ([placement-api.md](placement-api.md)).

Anything that produces a file in this format can feed the tool: a changed
`planting_land.py`, a notebook, or another method entirely.

- [The file](#the-file)
- [Layers and columns](#layers-and-columns)
- [Rules](#rules)
- [Checking a file](#checking-a-file)
- [How the tool reads it](#how-the-tool-reads-it)
- [Who decides what](#who-decides-what)
- [Changing the owner split](#changing-the-owner-split)
- [Files that travel with it](#files-that-travel-with-it)

## The file

| | |
|---|---|
| Name | `<cd>_tree_sites.gpkg`, one per community district (`202`, `305`, `404`) |
| Where | The folder config `siting.sites.dir` names, by default `work/planting_land/out/` (ignored by git) |
| Format | GeoPackage, point layers |
| CRS | EPSG:2263 (NAD83 / New York Long Island, US survey feet), as in the data package |
| Extent | Sites inside the district line. Sites outside it are read and never planted |

## Layers and columns

**`parks_empty_street_spaces`**: street-tree sites in tree beds that exist today. One point per
space NYC Parks records as Empty (Forestry Planting Spaces, NYC Open Data 82zj-84is). Every site in
this layer is land class `street` on open ground. No column is required.

**`sites_<layout>`**: every other site. The tool reads `sites_all`: every spot a tree could
stand, with no spacing applied ([Who decides what](#who-decides-what)). A file can hold other
layers of the same form, under other names; config `siting.sites.layout` names the one the tool
reads.

| Column | Required | Values | Meaning |
|---|---|---|---|
| `land_class` | yes | An id from config `landClasses`: `street`, `park`, `public_housing`, `public_school`, `other_public`, `state_federal`, `home`, `apartment`, `institution`, `commercial`, `industrial_other` | Who controls the ground. `street` is the right of way (a median, a traffic island) |
| `ground` | yes | `open` or `paved` | `paved`: the site stands on pavement that would have to be opened up. Paved sites belong to the Paved ground switch whatever their land class |
| `bbl` | yes | 10 digits, or empty | The tax lot the site stands on (MapPLUTO `BBL`). Empty for a site off every tax lot |
| `size` | no | An id from config `treeSizes` (`s`, `m`, `l`), or empty | Tree size for this site. Empty, or no column: config `siting.sites.size`. Also read on the street spaces layer |

Other columns are ignored. All values are text. Never put an owner's name in the file: the tool
names owner types and large public owners only, and takes those names from MapPLUTO itself.

Example rows of `sites_all` in Bronx 2:

| land_class | ground | bbl |
|---|---|---|
| `home` | `open` | `2026940097` |
| `other_public` | `paved` | `2027810500` |
| `street` | `open` | |

## Rules

`canopy_pipeline.sites.problems` tests these on the columns alone:

1. The columns `land_class`, `ground` and `bbl` are present.
2. `land_class` is a config `landClasses` id.
3. `ground` is `open` or `paved`.
4. `bbl` is empty or 10 digits.
5. A site off every tax lot has land class `street` or `park`.
6. A street site is off every tax lot and on open ground.
7. A site on paved ground is on a tax lot.
8. `size`, when present, is empty or a config `treeSizes` id.
9. Coordinates are finite, and no two sites share a point.

`scripts/check_planting_sites.py` adds the ones that need the map:

10. Each layer is in EPSG:2263 and holds only points.
11. Every `bbl` is a tax lot in the district's package (`vectors_<cd>.gpkg`, layer `mappluto`).

Spacing is not a rule of the file, and the file the tool reads applies none
([Who decides what](#who-decides-what)).

## Checking a file

```bash
uv run python -I scripts/check_planting_sites.py                    # the files and layout the config names
uv run python -I scripts/check_planting_sites.py 202 --dir work/my_sites --layout trial
```

It prints the sites by land class and ground, the closest pair, and then:

- **problems**, which fail the check (exit 1): a broken rule above;
- **notes**, which do not: sites outside the district line, sites inside a building footprint, and
  sites whose `land_class` differs from their tax lot's class.

Run it before opening a pull request that changes the layer, and paste its output into the pull
request. `build_app_data.py` applies rules 1 to 9 again and refuses a file that breaks one.

## How the tool reads it

`scripts/build_app_data.py` (`planned_sites`) turns the two layers into the candidates of
`pipeline-data/v1/<cd>/candidates.npz`:

- Street candidates: every point of `parks_empty_street_spaces` (each marked as an existing bed),
  plus the `street` sites of the layout (medians and other rights of way).
- Lot candidates: the sites with a `bbl`. **Their land class is the tax lot's**, worked out from
  MapPLUTO by `canopy_pipeline.landclass.lot_classes`, not the file's `land_class`. So the trees,
  the lots on the map and the who-would-plant figures always agree.
- Park candidates: sites with no `bbl` and land class `park`.
- A site whose `bbl` is not in the package is dropped, and the build log counts them.
- `ground = paved` sets the candidate's paved flag.
- Coordinates are reprojected to the district's local frame in meters.

The build then adds what the score needs: shade gain, closeness to priority places and felt heat.

After a change to the sites, rebuild and check the effect:

```bash
uv run python scripts/build_app_data.py --cd 202
uv run canopy place --district 202
```

A change that alters results needs a new `resultsVersion` (`config/app.json`) before anything is
stored for others. That step is the project lead's.

## Who decides what

The file and the placement engine split the work in one place, and neither needs the other's
code.

| | The planting sites file | The placement engine |
|---|---|---|
| Decides | Where a tree could stand, and what kind of ground that is | How far apart trees go, and which spots get one |
| Code | `scripts/planting_land.py`, `canopy_pipeline.landclass` | `pipeline/src/canopy_pipeline/placement/` |
| Config | `landClasses`, `whoGroups`, `landTiers` | `siting.spacingM`, `siting.maxPerLot`, `selection`, `engines.placement` |
| Specification | This page | [placement-api.md](placement-api.md) |

So `sites_all` holds every spot: one point every 4 ft on TNC's plantable ground and on paved
ground at least 14 ft wide, none within 10 ft of a building (`SITE_SETBACK_FT`), 0.3 to 1.3 million
per district. Most of them will never hold a tree. The engine keeps trees 30 to 35 ft apart
(config `siting.spacingM`) and chooses among them.

A change to where trees could stand (new ground, a new land class, a different setback) is a
change to the file. A change to spacing or to the choice is a change to the engine or its config.
Neither needs an edit on the other side: rebuild the district files and run `canopy place`.

`planting_land.py` also prints how many trees the land would hold at three spacings (27 ft; 30 to
35 ft; 40 to 45 ft), taking spots in grid order. That is its own quick estimate, so a change to
the land rules can be judged without running the tool. The tool's trees come from the engine.

To try a different set of sites, write whole files to another folder with
`planting_land.py --out DIR` and point config `siting.sites.dir` at it locally.

Until Dec 21, 2026 the file was spaced before the engine saw it (layers `sites_A`, `sites_B`,
`sites_C`), which left the engine almost nothing to choose.

## Changing the owner split

The land class of a tax lot is decided in one function, `canopy_pipeline.landclass.lot_classes`,
from four MapPLUTO columns (`OwnerName`, `OwnerType`, `LandUse`, `BldgClass`). Its docstring lists
the seven rules in order. Both the planting land layer and the tool's district files call it.

To change it:

1. Edit the rule, and add a row for the case to `test_owner_split` in
   `pipeline/tests/test_sites.py`.
2. A new land class also needs an entry in `config/app.json`: `landClasses` (with its
   `whoPlants`), the `classes` of one `landTiers` entry, and `LOT_CLASSES` in `landclass.py`.
   `test_land_classes_match_the_config` fails until the three agree.
3. Rebuild: `planting_land.py`, `check_planting_sites.py`, `build_app_data.py`.
4. Compare `summary.json` before and after, and TNC's own owner table
   (`planting_land.py` prints both side by side).

## Files that travel with it

`planting_land.py` also writes, in the same folder:

| File | Contents |
|---|---|
| `<cd>_lots.csv` | One row per tax lot: `bbl`, `land_class`, `tier`, `owner_type`, `land_use`, land, canopy, TNC plantable and paved areas in square feet, and the script's estimate of trees at three spacings. No owner names |
| `<cd>_tnc_practical_canopy.gpkg` | TNC's polygons clipped to the district line, with `canopy_type` and `sqft` |
| `summary.json` | Per district: land and canopy areas, TNC's area by land class, street spaces, paved ground, and the script's estimate of trees and canopy at three spacings. The source of the figures in the README's Planting sites section |

The tool does not read these. They are the record of the layer, and the starting point for its
methods note.
