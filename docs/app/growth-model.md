# Growth and survival of new trees, at 2040

As of Dec 21, 2026. A first version. It is built and tested, and it is **off**: config
`growth.model` is `fixed`, so stored results `r8` and the app are unchanged.

Code: `pipeline/src/canopy_pipeline/growth.py`. Settings: `config/growth.json`. It follows
[ufp-alignment-plan.md](ufp-alignment-plan.md) ("Growth, survival and existing canopy: the model",
and Phase 3), with one change decided on Dec 15, 2026: the tool simulates **one year, 2040**, with
one heat build. The plan's second horizon ("when grown") is not built.

- [Open decisions](#open-decisions)
- [What changes](#what-changes)
- [The model](#the-model)
- [Inputs and their sources](#inputs-and-their-sources)
- [Stand-ins until the sites file says more](#stand-ins-until-the-sites-file-says-more)
- [Results: today's rule beside the 2040 model](#results-todays-rule-beside-the-2040-model)
- [Check: the two growth curves against trees Parks planted](#check-the-two-growth-curves-against-trees-parks-planted)
- [How it is wired](#how-it-is-wired)
- [What it does not do](#what-it-does-not-do)
- [Wording that has to change when it is switched on](#wording-that-has-to-change-when-it-is-switched-on)
- [Switching it on](#switching-it-on)

## Open decisions

Three choices are the owner's. Each is one named setting in `config/growth.json`. The default is
what the figures on this page use; the last column is what the other choice does in Bronx 2 with
all four switches on (default: +4.1 points of canopy).

| # | Decision | Setting | Default used | The other choice |
|---|---|---|---|---|
| 1 | Growth curve: fitted Queens curves, or growth observed on NYC street trees | `growth.curve` | `fitted` | `observed`: +2.4 points |
| 2 | Planting year: all by 2030, or spread to 2034 | `planting.firstYear`, `lastYear` | every tree planted in 2030, so 10 years old in 2040 | spread evenly over 2027 to 2034: +3.9 points. Spread over 2027 to 2030: +4.5 |
| 3 | Dead trees: replaced or not | `replacement.mode` | `none` | `next_year`: +5.1 points |

Notes on the defaults:

1. The fitted curves are the plan's central case. The plan's own test of which curve is honest
   (its check 2) was run on Dec 21, 2026 and is [written up below](#check-the-two-growth-curves-against-trees-parks-planted).
   Trunks of trees Parks planted in the three districts grew 1.0 cm a year, close to the fitted
   curves (1.1) and faster than the observed curve (0.7). Crowns measured in 2021 are too young to
   tell the two apart. The evidence favours `fitted`; the choice is still the owner's.
2. "All by 2030" is read as one planting year, 2030. Any tree planted earlier would be larger in
   2040 and a little less likely to be alive.
3. Not replacing is the conservative reading. NYC Parks' contracts carry a guarantee, so the truth
   is between the two.

## What changes

Under the rule in use, every new tree is drawn with a 27 ft crown and every tree survives. With
the model on:

- each new tree has its crown **in 2040**: 15 to 22 ft across at 10 years, which is 32% to 64% of
  the area of a 27 ft crown;
- each tree counts by its **chance of being alive** in 2040: 55% to 70%, by the kind of site;
- canopy, sidewalk shade and felt heat are therefore **expected values** for 2040.

The trees stand in the same places. Today's trees are left exactly as they are.

## The model

**Growth.** Three equations are chained per species: years after planting → trunk diameter →
crown diameter and height. A tree is planted at 5 cm trunk diameter, so each fitted curve starts
at the age where it reaches 5 cm (0.9 to 2.9 years in). The tool does not choose species. It uses
four size classes, each the plain average of two or three species.

Crown diameter, years after planting:

| Size class | Built from | 6 yr | 10 yr | 14 yr | 10 yr, observed growth |
|---|---|---:|---:|---:|---:|
| Large, fast | Japanese zelkova, pin oak | 5.0 m (17 ft) | **6.6 m (22 ft)** | 8.0 m (26 ft) | 4.8 m (16 ft) |
| Large, moderate | London plane, littleleaf linden | 4.3 m (14 ft) | **5.8 m (19 ft)** | 7.1 m (23 ft) | 4.1 m (14 ft) |
| Medium | Red maple, northern red oak | 3.8 m (13 ft) | **4.8 m (16 ft)** | 5.8 m (19 ft) | 4.1 m (13 ft) |
| Narrow or small | Ginkgo, Kwanzan cherry, crabapple | 3.8 m (12 ft) | **4.6 m (15 ft)** | 5.4 m (18 ft) | 3.9 m (13 ft) |

The bold column is what the default uses. Heights at 10 years are 7.9, 7.8, 7.0 and 5.8 m.
`uv run canopy growth` prints the table for any settings, and
`growth.crown_table(growth.load_growth())` returns it in meters.

The curves were recomputed from the published coefficients, not copied from the plan. At 10, 14,
20 and 40 years they agree with the plan's rounded table to the foot for the first three classes.
The plan's fourth row is ginkgo alone (13 ft at 10 years); this file averages ginkgo, cherry and
crabapple (15 ft), since all three are in range at this horizon.

"Observed growth" adds 0.7 cm of trunk a year to the planting size, the mean measured on NYC
street trees, and uses the same equations from trunk to crown.

**Survival.** The chance a tree is alive t years after planting is

    (1 − early × factor)^min(t, 5) × (1 − later × factor)^max(t − 5, 0)

| Case | Early (years 1 to 5) | Later | Street tree alive after 10 years |
|---|---:|---:|---:|
| Low mortality | 3% a year | 1% | 82% |
| **Central** (used) | 5% | 2% | 70% |
| High mortality | 9% | 4% | 51% |

`factor` multiplies the mortality rate, by the kind of site:

| Site type | Factor | Alive after 10 years, central | Used today for |
|---|---:|---:|---|
| Street tree, what it fronts not known | 1.0 | 70% | every street site |
| Parks, public housing, schoolyards, other public sites | 1.0 | 70% | open ground on public land |
| Yard of a house or apartment building | own rates | 55% | open ground on house and apartment lots |
| Commercial or institutional lot | 1.56 | 57% | open ground on those lots |
| Industrial lot | 1.39 | 61% | open ground on those lots |
| Paved ground opened up | 1.39 | 61% | every paved site, whatever the lot |
| Street tree fronting houses / apartments / industry / commerce | 0.64 / 1.09 / 1.39 / 1.56 | 80% / 68% / 61% / 57% | not used yet |
| Vacant public land | 1.70 | 54% | not used yet |

Yards follow Sacramento's giveaway trees: 15% are never planted, 6.6% a year die in the first
five years, then the case's later rate. It is evidence from another city.

**Canopy.** A cell under today's canopy adds nothing. Elsewhere, the chance a cell is under a new
crown is 1 − the product, over the trees whose crown reaches it, of (1 − the chance the tree
stands × the share of the cell its crown covers). So overlapping crowns are not counted twice, and
trees are treated as dying independently. Crowns at 2040 are only two to four cells wide on the
2 m grid, so a cell at a crown's edge counts by the share of it the crown covers. With one 27 ft
crown and no deaths this gives the rule in use to within 1% (a test holds it to 4%).

**Shade and heat.** The shade step casts each tree's shadow at its 2040 crown and height, and
multiplies the shadow's strength by the chance the tree stands. The heat step reads that shade,
so there is still one heat run per setting, now for 2040.

**Replacement.** With `replacement.mode` `next_year`, a tree that dies leaves its site empty
that year and a new tree takes its place the year after. A site then holds a tree of some age,
or is in its empty year; canopy and shade sum over those cases.

## Inputs and their sources

Every number is in `config/growth.json` with its source beside it.

| Input | Value | Source | Checked here |
|---|---|---|---|
| Growth equations, 21 species | `equations` | USDA Forest Service Urban Tree Database, Northeast region (reference city Queens, measured 2005): McPherson, van Doorn and Peper (2016), PSW-GTR-253; data doi:10.2737/RDS-2016-0005, table TS6, January 2020 release | Copied by `scripts/growth_inputs.py equations`. A test evaluates all 126 published range values; 125 agree to rounding |
| Size classes and their species | `sizeClasses` | The plan, after McPherson et al. (2011), Million Trees LA | Recomputed, see above |
| Planting size, 5 cm | `growth.plantingDbhCm` | An assumption in the plan, from NYC Parks' 2.5 to 3.5 inch planting caliper | No |
| Observed growth, 0.7 cm a year | `growth.observedDbhCmPerYear` | Mailloux et al. (2024), as quoted in the plan | Paper not re-read |
| Survival cases | `survival.cases` | Hilbert et al. (2019); Lu et al. (2010); City of Toronto (2026), as given in the plan | Papers not re-read. A test checks the central case against Lu's 74% at 8 to 9 years (it gives 71% to 73%) and the plan's 78%, 65%, 43% at 14 years |
| Site factors | `siteTypes` | Lu et al. (2010), survival by land use, as derived in the plan | Paper not re-read |
| Yard rates | `siteTypes` (yard) | Roman, Battles and McBride (2014), as quoted in the plan | Paper not re-read |
| Class mix by district | `classMix` | NYC Parks tree points in the data package (NYC Open Data hn5i-inap): 7,209 trees planted since 2016 | Counted by `scripts/growth_inputs.py mix` |
| Species to class | `speciesClass` | This file. A species with a Queens curve goes to the nearest class at 10 years; others by mature size | The by-size rows are an assumption for a forester to check |

One detail of the equations. The archive writes its most common form (`loglogw1`) with the error
term inside the logarithm, unlike its other forms. The archive's own published values follow
that, so the code does too. The usual reading changes a crown by under 1%.

The database is free to use with credit. It is not yet in `config/datasets.json`: that registry
is shown in the app's About the data, so it is listed with the wording below.

## Stand-ins until the sites file says more

Two things the model needs per site are not in the planting sites file yet
([planting-sites-contract.md](planting-sites-contract.md)). Until they are:

**Size class: a district mix.** Each site draws its class from what NYC Parks planted in its
district since 2016. Which site gets which class is fixed by the site's position, so it does not
change between settings or when candidates are rebuilt.

| District | Trees counted | Large, fast | Large, moderate | Medium | Narrow or small |
|---|---:|---:|---:|---:|---:|
| Bronx 2 | 1,953 | 18% | 27% | 35% | 21% |
| Brooklyn 5 | 3,607 | 14% | 24% | 30% | 33% |
| Queens 4 | 1,649 | 10% | 24% | 40% | 25% |

Yards, lots and paved ground use the same street-tree mix, for want of better evidence. Overhead
wires are not in the data.

**Site type: the land class.** Read from the site's land class and whether it is on paved ground
(`siteTypeOf`). Every street site gets one type, because the file does not say what a street site
fronts. The four street types by frontage, and vacant public land, are defined and unused.

**For the planting sites work.** When the file carries a size class and a site type, they reach
the pipeline as two candidate arrays, `growth_class` (an index into `sizeClasses`) and `site_type`
(an index into `siteTypes`), with 255 where the file says nothing. `growth.assign` already uses
them site by site and falls back to the stand-ins elsewhere (tested). The column names in the
file, and passing them through `scripts/build_app_data.py`, are still to do. A bed type would
enter as more site types, each with its own factor or its own `curve`.

**For the placement engines.** The layout does not change with the model: sites are still spaced
for, and checked against, the 27 ft crown (hard rule 5, and the score's `gain`). The 2040 crown
widths per class are the table above; an engine that wants to space by them can read
`growth.crown_table`.

## Results: today's rule beside the 2040 model

All four switches on. Produced on Dec 21, 2026 with `uv run canopy growth` on the built district
data behind results `r8`. Points are points of district canopy.

| | Bronx 2 (202) | Brooklyn 5 (305) | Queens 4 (404) |
|---|---:|---:|---:|
| Canopy today | 10.0% | 18.6% | 15.3% |
| New trees planted | 17,120 | 36,465 | 11,766 |
| **Rule in use** (27 ft crown, all alive) | **24.5%** (+14.5) | **30.1%** (+11.5) | **24.2%** (+8.8) |
| **2040 model as set** | **14.0%** (+4.1) | **21.7%** (+3.0) | **17.7%** (+2.3) |
| Trees expected alive in 2040 | 10,671 (62%) | 22,228 (61%) | 7,148 (61%) |
| Mean crown in 2040 | 17.6 ft | 17.2 ft | 17.1 ft |
| *One change at a time:* | | | |
| Growth as observed on NYC street trees | 12.4% (+2.4) | 20.5% (+1.8) | 16.7% (+1.4) |
| Planting spread over 2027 to 2034 | 13.8% (+3.9) | 21.5% (+2.9) | 17.5% (+2.2) |
| Planting spread over 2027 to 2030 | 14.5% (+4.5) | 22.0% (+3.4) | 17.9% (+2.6) |
| Dead trees replaced the next year | 15.1% (+5.1) | 22.5% (+3.8) | 18.2% (+2.9) |
| Low mortality | 14.9% (+5.0) | 22.3% (+3.7) | 18.2% (+2.8) |
| High mortality | 12.6% (+2.7) | 20.7% (+2.0) | 16.9% (+1.5) |

The model gives about a quarter of the canopy the tool shows now: 28% in Bronx 2, 26% in
Brooklyn 5 and Queens 4. Two things multiply: the mean crown has about 42% of the area of a 27 ft
crown, and about 61% of the trees are alive.

What each switch adds on its own, rule in use → 2040 model:

| Switch | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Street trees | +0.7 → +0.2 | +1.0 → +0.3 | +1.2 → +0.4 |
| Public land | +2.3 → +0.7 | +1.5 → +0.5 | +0.6 → +0.2 |
| Backyards and businesses | +1.2 → +0.3 | +4.0 → +1.0 | +2.8 → +0.7 |
| Paved ground | +10.4 → +2.8 | +5.0 → +1.3 | +4.3 → +1.1 |

The same setting was also built end to end (`canopy run`, all four steps) for each district under
both rules, in a scratch copy of the store. Sidewalk in shade, 1 to 5 p.m.:

| | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Today | 33.4% | 34.9% | 35.0% |
| Rule in use | 41.6% | 43.3% | 42.5% |
| 2040 model | 36.1% | 37.4% | 37.4% |

Shade is still the geometric stand-in and heat the synthetic one, so read these as a check that
the build runs and moves the right way, not as findings. Under the rule in use those builds wrote
the same `sites.json`, shade and heat files, byte for byte, as the stored `r8` results.

## Check: the two growth curves against trees Parks planted

This is the plan's check 2, run on Dec 21, 2026 with `uv run python scripts/growth_check.py`. It
uses the trees in the three districts whose planting date NYC Parks recorded, and sets each
beside the curve of its own size class. It reads the data in two ways.

**What it found.** Trunks grew about 1.0 cm a year, close to the fitted curves and well above the
0.7 cm of the observed curve. Crowns measured in 2021 cannot tell the curves apart: recorded
planting dates begin in 2015, so no tree was more than 5.5 years in the ground at the flight, and
half of the young trees have no mapped crown.

### Trunk diameter at a later inspection

Parks records a trunk diameter again when it inspects a tree. 1,616 trees were inspected between
half a year and 10.3 years after planting.

| Years since planting | Trees | Mean trunk diameter, cm | Still 3 in or less | Fitted curve, cm | Observed curve, cm |
|---|---:|---:|---:|---:|---:|
| 0 to 2 | 523 | 6.9 | 97% | 6.3 | 5.8 |
| 2 to 4 | 456 | 8.3 | 78% | 8.3 | 7.0 |
| 4 to 6 | 269 | 10.6 | 28% | 10.8 | 8.4 |
| 6 to 8 | 298 | 12.6 | 19% | 12.7 | 9.7 |
| 8 to 10 | 69 | 14.5 | 6% | 14.6 | 10.9 |

Trunk growth in cm a year, from a straight line through trunk diameter by years since planting:

| Size class | Trees | Measured | Fitted curve, same trees | Observed curve |
|---|---:|---:|---:|---:|
| All classes | 1,616 | 1.02 | 1.14 | 0.70 |
| Large, fast | 233 | 1.26 | 1.31 | 0.70 |
| Large, moderate | 435 | 1.17 | 1.25 | 0.70 |
| Medium | 517 | 0.94 | 0.99 | 0.70 |
| Narrow or small | 431 | 0.79 | 1.11 | 0.70 |

How to read it:

- From the second year on, measured trunks sit within 0.2 cm of the fitted curve. At 8 to 10
  years, the age the model uses, they are 14.5 cm against 14.6 fitted and 10.9 observed.
- The match in size is partly luck. Parks records new trees at 2.9 in (7.4 cm) on average and the
  curves start at 5 cm; measured growth is a little slower than fitted (1.02 against 1.14 cm a
  year), and the two differences cancel by year 2.
- The fitted curve is fast for the narrow or small class: 1.11 cm a year against 0.79 measured.
  For the other three classes it is within 0.1.

What limits it:

- Diameters are recorded in whole inches.
- An inspection may not always measure the trunk again. That would make measured growth look
  slower, not faster.
- Each age group is different trees, not the same trees followed over time.
- Only trees still in the inventory are counted, so trees that died are missing. The model applies
  the curve to survivors, which is the same group.
- The oldest group has 69 trees.
- These are trees Parks planted and manages. The check says nothing about yards or parking lots.

### Crowns measured in May 2021

1,754 trees with a recorded planting date were in the ground at the flight. 653 of them stand
under a neighbour's crown and are left out, because their own crown cannot be read. Of the other
1,101, 564 have a mapped crown of their own: a crown within 2 m of the tree point and centred on
it. An unmapped tree has a crown too small or thin for the lidar to pick up. The mean over all
trees is therefore a range: an unmapped crown counts as nothing at one end, and as 5.6 ft at the
other, the smallest crown the lidar usually maps (the 5th percentile of all mapped crowns).

| Years since planting | Trees | With a mapped crown | Mean crown where mapped, ft | Mean over all trees, ft | Fitted curve, ft | Observed curve, ft |
|---|---:|---:|---:|---:|---:|---:|
| 0 to 1 | 142 | 38% | 10.0 | 3.8 to 7.2 | 7.2 | 6.9 |
| 1 to 2 | 466 | 47% | 9.9 | 4.7 to 7.6 | 8.5 | 7.7 |
| 2 to 3 | 300 | 57% | 11.5 | 6.5 to 8.9 | 9.6 | 8.3 |
| 3 to 4 | 94 | 61% | 13.4 | 8.1 to 10.3 | 11.1 | 9.2 |
| 4 to 5 | 66 | 73% | 13.8 | 10.0 to 11.5 | 11.7 | 9.7 |
| 5 to 6 | 33 | 45% | 14.5 | 6.6 to 9.6 | 12.9 | 10.3 |

How to read it:

- **Size.** Where a crown is mapped it is wider than both curves say. Over all trees the fitted
  curve sits at the top of the range or up to 0.9 ft above it, and the observed curve sits inside
  the range or within 0.3 ft of it. The two curves are only 0.3 to 2.6 ft apart at these ages,
  and the range is 1.5 to 3.4 ft wide, so this does not separate them.
- **Growth.** From the first year to the fifth, the mean over all trees rises 1.1 to 1.6 ft a
  year, whichever end of the range is taken. The fitted curve rises 1.1 ft a year and the observed
  curve 0.7. This agrees with the trunks, on few trees: 66 in the fifth year.
- **The start.** Both curves give a new tree a crown of about 7 ft. Only 38% of trees in their
  first year have a mapped crown, so many new trees are narrower than that. The model may
  overstate a tree's crown in its first years, under either curve. By the fifth year the gap is
  0.2 to 1.7 ft.

What limits it:

- No tree is older than 5.5 years, and the model uses 10. The last row has 33 trees.
- The upper end of the range assumes no unmapped tree has a crown over 5.6 ft. A thin crown in
  mid-May, or a tree point more than 2 m from its tree, would also be unmapped.
- Each age group is different trees, planted in different years.

### What it means for open decision 1

Both readings put growth at the fitted rate or near it, and neither supports 0.7 cm a year for
trees Parks planted in these districts. The default stays `fitted`. Two things the check suggests
and this version does not act on: the fitted curve looks fast for the narrow or small class, and
crowns in the first few years may be narrower than either curve says.

## How it is wired

| Where | What |
|---|---|
| `config/app.json` `growth.model` | `fixed` (the rule in use) or `growth-2040-v1` |
| `config/growth.json` | Every setting and number of the model |
| `growth.py` | Curves, survival, class and site type per site, expected canopy |
| `select.py` `new_canopy_cells` | Canopy by whichever rule is set; used for a setting and for what each switch adds |
| `run.py` `step_shade` | With the model on, hands the shade engine each tree's 2040 crown and chance of standing |
| `shade/geometry.py` | `disc_fractions`, `crown_fractions`, `expected_log_transmittance` |
| `summary.json` | `engines.growth` always. With the model on, a `growth` block: the assumptions, trees planted, expected alive, mean crown, trees by class, and where class and site type came from |
| `sites.json` | With the model on, a `growth` block: per tree its class, site type, planting year, 2040 crown and height, and chance of being alive. The existing columns are unchanged |
| `uv run canopy growth [--district 202] [--markdown]` | The tables on this page. Stores nothing |
| `scripts/growth_inputs.py` | Rewrites the `equations` and `classMix` blocks from their sources |
| `scripts/growth_check.py [--markdown]` | The check of the two growth curves against trees Parks planted. Writes nothing |

Tests: `pipeline/tests/test_growth.py`.

## What it does not do

- **Today's trees.** They neither grow nor die. That is the plan's Phase 4, and it matters more
  than new planting for the 2040 figure.
- **A range in stored results.** A build uses one case. The low and high cases and the other
  choices are in `canopy growth` only.
- **The plan's check 1.** Reproducing the 27 ft mean from today's trees is not done. Its check 2
  is [above](#check-the-two-growth-curves-against-trees-parks-planted).
- **Small tree beds.** The plan would use observed growth for standard street beds and paved
  cutouts. Bed type is not in the data, so one curve applies everywhere. A site type can carry its
  own `curve` when it is.
- **Care.** The plan's "with neighbors caring for them" figure is not built.
- **Placement.** Sites are still spaced and checked for the 27 ft crown. Shadow footprints
  computed ahead for one crown (a Technion stamp library) are not used with the model on.
- **Trees that die together.** Storms, pests and drought are left out; each tree lives or dies on
  its own.
- **A schedule.** Planting years are an assumption, spread evenly and assigned by position.
- No species choice, soil, pruning or climate change. Growth in yards, parks and parking lots is
  assumed from street trees in Queens.

## Wording that has to change when it is switched on

Nothing below was changed. With the model on, each line would be wrong or missing.

| Where | Now | Why it changes |
|---|---|---|
| `config/app.json` `assumptions.short` (on every output) | "Trees at typical mature size, assumed to survive." | Trees are at their 2040 size and counted by survival |
| `config/app.json` `heatDisplay.label` | "… trees at maturity …" | The same |
| `app/src/panels/Results.tsx:157` (legend) | "New trees at mature size" | The same |
| `app/src/panels/Chrome.tsx:81` (About) | "drawn with a 27-foot crown" | Crowns are 15 to 22 ft, by class |
| `app/src/map/layers.ts:533` (hover on a tree) | "Medium: 8.2 m crown at maturity" | Should give the tree's class and 2040 crown from the `growth` block of `sites.json` |
| `app/src/map/layers.ts:177` (drawing, not wording) | Crown and height from `treeSizes` | Should draw `growth.crownDm` and `heightDm`, or the map shows 27 ft crowns beside 2040 figures |
| `app/src/panels/DetailPanel.tsx:24` | "17,120 new trees. Tree cover 10.0% today, 24.5% planted." | Needs "planted" beside "expected alive in 2040" (`summary.growth.expectedAlive`), and "in 2040" for the cover |
| A new line, map or results | none | The plan asks for one line saying how many trees would need replacing |
| `Results.tsx:43`, `DetailPanel.tsx:25`, `canopyGoal.label` | "30% by 2040" | No change: with the model on the date is finally right (plan issue 11) |
| `site/index.html:469, 474, 480, 494, 501` (landing page) | "at mature size" | The same as the legend |
| `config/datasets.json` `tree-sizes` (About the data) | "Typical mature tree dimensions … placeholder" | Register the Urban Tree Database, the tree points' new use, and the survival sources |
| `docs/app/README.md` Planting sites, the district table and "The 30% finding" | 24.5%, 30.1%, 24.2%; "drawn with a 27 ft crown" | Restate with 2040 figures |
| `config/app.json` `_about` texts for `treeSizes` and `siting` | "every tree drawn at treeSizes[size]" | Comments; true of the layout only |

## Switching it on

1. Settle the three open decisions in `config/growth.json`.
2. Set `growth.model` to `growth-2040-v1` in `config/app.json` and bump `resultsVersion`. The
   model is not part of a setting's hash, so without a new version old and new results would
   share addresses.
3. Run `scripts/build_app_data.py` again: the district files carry what each switch adds
   (`meta.stats.parts`), which follows the model.
4. `uv run canopy precompute`. Build times are unchanged (about a second a setting locally).
5. Make the wording changes above in the same release.

`canopy place` and the placement checks keep reporting canopy for the 27 ft crown, by design:
they compare layouts, not horizons.
