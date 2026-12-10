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
- [Layouts](#layouts)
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

**`sites_<layout>`**: every other site of one layout, for example `sites_B`. A file can hold
several layouts; config `siting.sites.layout` names the one the tool reads.

| Column | Required | Values | Meaning |
|---|---|---|---|
| `land_class` | yes | An id from config `landClasses`: `street`, `park`, `public_housing`, `public_school`, `other_public`, `state_federal`, `home`, `apartment`, `institution`, `commercial`, `industrial_other` | Who controls the ground. `street` is the right of way (a median, a traffic island) |
| `ground` | yes | `open` or `paved` | `paved`: the site stands on pavement that would have to be opened up. Paved sites belong to the Paved ground switch whatever their land class |
| `bbl` | yes | 10 digits, or empty | The tax lot the site stands on (MapPLUTO `BBL`). Empty for a site off every tax lot |
| `size` | no | An id from config `treeSizes` (`s`, `m`, `l`), or empty | Tree size for this site. Empty, or no column: config `siting.sites.size`. Also read on the street spaces layer |
| `step` | no | Text | The row of `planting_land.py`'s report the site is counted in. Not read by the tool |

Other columns are ignored. All values are text. Never put an owner's name in the file: the tool
names owner types and large public owners only, and takes those names from MapPLUTO itself.

Example rows of `sites_B` in Bronx 2:

| land_class | ground | bbl | step |
|---|---|---|---|
| `home` | `open` | `2026940097` | Residential yards |
| `other_public` | `paved` | `2027810500` | Depave: public land |
| `street` | `open` | | Medians and other rights of way |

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

Spacing is not a rule of the file. A layout may space its sites or leave that to the placement
engine ([Layouts](#layouts)).

## Checking a file

```bash
uv run python -I scripts/check_planting_sites.py                    # the files and layout the config names
uv run python -I scripts/check_planting_sites.py 202 --dir work/my_sites --layout dense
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

- Street candidates: every point of `parks_empty_street_spaces`, plus the `street` sites of the
  layout.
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

## Layouts

A layout is one answer to "where could trees stand", stored as a layer. `planting_land.py` writes
three, which differ in spacing and distance from buildings:

| Layer | Spacing | From buildings |
|---|---|---|
| `sites_A` | 27 ft everywhere (crowns touch) | 0 |
| `sites_B` | 30 ft on public land and in yards, 35 ft on other lots and paved ground | 10 ft |
| `sites_C` | 40 and 45 ft | 15 ft |

The tool reads `B`. To try another, write it as a new layer (any name after `sites_`), or write
whole files to another folder with `planting_land.py --out DIR`, then point config
`siting.sites.layout` or `siting.sites.dir` at it locally.

The placement engine applies its own spacing (config `siting.spacingM`: 3 m between street sites,
6 m elsewhere) on top of the layout's. With layouts A to C it changes almost nothing, because the
sites are already further apart than that. A layout of every candidate point before spacing would
hand the whole spacing decision to the engine. `planting_land.py` builds those points (one every
4 ft on plantable and wide paved ground, 0.6 to 1.8 million per district) and does not write them
out today.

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
| `<cd>_lots.csv` | One row per tax lot: `bbl`, `land_class`, `tier`, `owner_type`, `land_use`, land, canopy, TNC plantable and paved areas in square feet, and site counts per layout. No owner names |
| `<cd>_tnc_practical_canopy.gpkg` | TNC's polygons clipped to the district line, with `canopy_type` and `sqft` |
| `summary.json` | Per district: land and canopy areas, TNC's area by land class, street spaces, paved ground, and trees and canopy per layout and step. The source of the figures in the README's Planting sites section |

The tool does not read these. They are the record of the layer, and the starting point for its
methods note.
