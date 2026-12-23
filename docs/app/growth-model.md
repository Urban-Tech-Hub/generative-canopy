# Growth and survival of new trees, at 2040

As of Dec 21, 2026. A first version, and it is **on**: config `growth.model` is `growth-2040-v1`
since results `r10`. Up to `r8` the tool used the **fixed rule**: every new tree drawn with a 27 ft
crown, and every tree alive. This page compares the two.

Code: `pipeline/src/canopy_pipeline/growth.py`. Settings: `config/growth.json`. It follows
[ufp-alignment-plan.md](ufp-alignment-plan.md) ("Growth, survival and existing canopy: the model",
and Phase 3), with one change decided on Dec 15, 2026: the tool simulates **one year, 2040**, with
one heat build. The plan's second horizon ("when grown") is not built. The owner made the model's
three decisions on Dec 21, 2026; they are the settings in `config/growth.json` and every figure on
this page uses them.

- [Decisions](#decisions)
- [What changes](#what-changes)
- [The model](#the-model)
- [Inputs and their sources](#inputs-and-their-sources)
- [Stand-ins until the sites file says more](#stand-ins-until-the-sites-file-says-more)
- [Results: the fixed rule beside the 2040 model](#results-the-fixed-rule-beside-the-2040-model)
- [Check: the two growth curves against trees Parks planted](#check-the-two-growth-curves-against-trees-parks-planted)
- [How it is wired](#how-it-is-wired)
- [What it does not do](#what-it-does-not-do)
- [Wording changed with the switch](#wording-changed-with-the-switch)
- [How it was switched on](#how-it-was-switched-on)

## Decisions

Decided by the owner on Dec 21, 2026. Each is one named setting in `config/growth.json`. The last
column is what the choice set aside would give in Bronx 2 with all four switches on, where the
settings as decided give +3.0 points of canopy.

| # | Decision | Setting | Decided | Set aside |
|---|---|---|---|---|
| 1 | How fast new trees grow | `growth.curve` | `observed`: trunks gain 0.7 cm a year, the rate measured on NYC street trees | `fitted`, the Queens curves: +4.8 points |
| 2 | When the trees are planted | `planting.firstYear`, `lastYear` | spread evenly over 2027 to 2034, so trees are 6 to 13 years old in 2040 | every tree in 2030: +3.1 points. Spread over 2027 to 2030: +3.5 |
| 3 | Whether a dead tree is replaced | `replacement.mode` | `next_year`: replaced the year after it dies | `none`: +2.3 points |

Notes:

1. The owner chose the slower rate as the more conservative one from the literature. The plan's
   check 2 is [written up below](#check-the-two-growth-curves-against-trees-parks-planted):
   trunks of trees Parks planted in the three districts grew 1.0 cm a year, closer to the fitted
   curves (1.1) than to 0.7. So for trees Parks plants, this setting is on the cautious side.
2. 2027 to 2034 is the span of NYC Parks' nine-year planting program. The model gives each site a
   year by its position. That spreads the ages evenly; it is not a schedule.
3. Replacement applies to every kind of site. NYC Parks' contracts carry a guarantee, but nobody
   is obliged to replant a yard or a parking lot, so this setting is on the generous side there.
   A version that replaces on streets and public land only is not built.

## What changes

Under the fixed rule, every new tree was drawn with a 27 ft crown and every tree survived. With
the model on:

- each new tree has its crown **in 2040**: 10 to 18 ft across at 6 to 13 years old, which is 14%
  to 43% of the area of a 27 ft crown;
- each tree counts by its **chance of being alive** in 2040, and a tree that dies is **replaced
  the next year** by a new young tree. In 2040 about 62% of sites hold the tree first planted,
  and 93% to 96% hold a tree of some age, by district;
- canopy, sidewalk shade and felt heat are therefore **expected values** for 2040.

The trees stand in the same places. This model leaves today's trees exactly as they are; since
results `r14` a second model carries them to 2040 ([todays-trees-model.md](todays-trees-model.md)).

## The model

**Growth.** Three equations are chained per species: years after planting → trunk diameter →
crown diameter and height. A tree is planted at 5 cm trunk diameter, so each fitted curve starts
at the age where it reaches 5 cm (0.9 to 2.9 years in). The tool does not choose species. It uses
four size classes, each the plain average of two or three species.

Crown diameter, years after planting. The model uses the first three columns, by the tree's age
in 2040:

| Size class | Built from | 6 yr | 10 yr | 13 yr | 10 yr, fitted curves |
|---|---|---:|---:|---:|---:|
| Large, fast | Japanese zelkova, pin oak | 3.8 m (12.5 ft) | 4.8 m (15.6 ft) | 5.4 m (17.8 ft) | 6.6 m (21.6 ft) |
| Large, moderate | London plane, littleleaf linden | 3.1 m (10.2 ft) | 4.1 m (13.5 ft) | 4.8 m (15.7 ft) | 5.8 m (19.1 ft) |
| Medium | Red maple, northern red oak | 3.3 m (10.9 ft) | 4.1 m (13.4 ft) | 4.7 m (15.3 ft) | 4.8 m (15.9 ft) |
| Narrow or small | Ginkgo, Kwanzan cherry, crabapple | 3.3 m (10.7 ft) | 3.9 m (12.8 ft) | 4.4 m (14.3 ft) | 4.6 m (15.2 ft) |

Heights at 10 years are 6.1, 6.4, 6.3 and 4.9 m. `uv run canopy growth` prints the table for any
settings, and `growth.crown_table(growth.load_growth())` returns it in meters.

**The growth in use** adds 0.7 cm of trunk a year to the planting size, the mean measured on NYC
street trees, and uses the Queens equations from trunk to crown and height. The fitted curves take
trunk diameter by age from the Queens equations too; they are the choice set aside.

The fitted curves were recomputed from the published coefficients, not copied from the plan. At
10, 14, 20 and 40 years they agree with the plan's rounded table to the foot for the first three classes.
The plan's fourth row is ginkgo alone (13 ft at 10 years); this file averages ginkgo, cherry and
crabapple (15 ft), since all three are in range at this horizon.

**Survival.** The chance a tree is alive t years after planting is

    (1 − early × factor)^min(t, 5) × (1 − later × factor)^max(t − 5, 0)

| Case | Early (years 1 to 5) | Later | Street tree alive after 10 years |
|---|---:|---:|---:|
| Low mortality | 3% a year | 1% | 82% |
| **Central** (used) | 5% | 2% | 70% |
| High mortality | 9% | 4% | 51% |

With planting spread over 2027 to 2034, a street tree first planted is alive in 2040 with a
chance of 66% (planted 2027) to 76% (planted 2034).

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
trees are treated as dying independently. Crowns at 2040 are only one and a half to three cells wide on
the 2 m grid, so a cell at a crown's edge counts by the share of it the crown covers. With one 27 ft
crown and no deaths this gives the fixed rule to within 1% (a test holds it to 4%).

**Shade and heat.** The shade step casts each tree's shadow at its 2040 crown and height, and
multiplies the shadow's strength by the chance the tree stands. The heat step reads that shade,
so there is still one heat run per setting, now for 2040.

**Replacement.** A tree that dies leaves its site empty that year, and a new tree takes its place
the year after (`replacement.mode` `next_year`). A site then holds a tree of some age, or is in
its empty year; canopy and shade sum over those cases. On a street, 98% of sites hold a tree in
2040. In yards it is 83%, because 15% of owners are taken never to plant. With `none`, a dead
tree leaves its site empty for good.

## Inputs and their sources

Every number is in `config/growth.json` with its source beside it.

| Input | Value | Source | Checked here |
|---|---|---|---|
| Growth equations, 21 species | `equations` | USDA Forest Service Urban Tree Database, Northeast region (reference city Queens, measured 2005): McPherson, van Doorn and Peper (2016), PSW-GTR-253; data doi:10.2737/RDS-2016-0005, table TS6, January 2020 release | Copied by `scripts/growth_inputs.py equations`. A test evaluates all 126 published range values; 125 agree to rounding |
| Size classes and their species | `sizeClasses` | The plan, after McPherson et al. (2011), Million Trees LA | Recomputed, see above |
| Planting size, 5 cm | `growth.plantingDbhCm` | An assumption in the plan, from NYC Parks' 2.5 to 3.5 inch planting caliper | No |
| Observed growth, 0.7 cm a year | `growth.observedDbhCmPerYear` | Mailloux et al. (2024), as quoted in the plan | Read on Dec 22, 2026: 0.699 ± 0.594 cm a year, the mean over 126,362 street trees alive in both censuses (survivors only). Growth falls with trunk size and differs about threefold by species |
| Survival cases | `survival.cases` | Hilbert et al. (2019); Lu et al. (2010); City of Toronto (2026), as given in the plan | Papers not re-read. A test checks the central case against Lu's 74% at 8 to 9 years (it gives 71% to 73%) and the plan's 78%, 65%, 43% at 14 years |
| Site factors | `siteTypes` | Lu et al. (2010), survival by land use, as derived in the plan | Paper not re-read |
| Yard rates | `siteTypes` (yard) | Roman, Battles and McBride (2014), as quoted in the plan | Paper not re-read |
| Class mix by district | `classMix` | NYC Parks tree points in the data package (NYC Open Data hn5i-inap): 7,209 trees planted since 2016 | Counted by `scripts/growth_inputs.py mix` |
| Species to class | `speciesClass` | This file. A species with a Queens curve goes to the nearest class at 10 years; others by mature size | The by-size rows are an assumption for a forester to check |

One detail of the equations. The archive writes its most common form (`loglogw1`) with the error
term inside the logarithm, unlike its other forms. The archive's own published values follow
that, so the code does too. The usual reading changes a crown by under 1%.

The database is free to use with credit. It is registered in `config/datasets.json`
(`urban-tree-database`), with the survival studies (`tree-survival-studies`), so both show in the
app's About the data.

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

## Results: the fixed rule beside the 2040 model

All four switches on. Produced on Dec 21, 2026 with `uv run canopy growth` on the built district
data behind results `r8` and `r10`, with the settings as decided. Points are points of district canopy.
Since results `r13` the placement engine chooses from every spot and plants fewer trees
(15,099, 32,788 and 10,689), so the tool's 2040 figures are 12.7%, 20.8% and 17.0%; the tables
on this page were not rerun.

| | Bronx 2 (202) | Brooklyn 5 (305) | Queens 4 (404) |
|---|---:|---:|---:|
| Canopy today | 10.0% | 18.6% | 15.3% |
| New trees planted | 17,120 | 36,465 | 11,766 |
| **Fixed rule** (27 ft crown, all alive) | **24.5%** (+14.5) | **30.1%** (+11.5) | **24.2%** (+8.8) |
| **2040 model as decided** | **13.0%** (+3.0) | **21.0%** (+2.3) | **17.1%** (+1.8) |
| Sites holding a tree in 2040 | 16,469 (96%) | 33,917 (93%) | 10,924 (93%) |
| Sites still holding the tree first planted | 10,826 (63%) | 22,533 (62%) | 7,250 (62%) |
| Replacement plantings by 2040, on top of the first | 7,312 | 14,706 | 4,745 |
| Mean crown of a first-planted tree in 2040 | 13.3 ft | 13.2 ft | 13.1 ft |
| *One change at a time, to a choice set aside:* | | | |
| Growth by the fitted Queens curves | 14.8% (+4.8) | 22.3% (+3.6) | 18.1% (+2.8) |
| Every tree planted in 2030 | 13.0% (+3.1) | 21.0% (+2.4) | 17.2% (+1.8) |
| Planting spread over 2027 to 2030 | 13.5% (+3.5) | 21.3% (+2.7) | 17.4% (+2.1) |
| Dead trees not replaced | 12.3% (+2.3) | 20.4% (+1.8) | 16.7% (+1.4) |
| Low mortality | 13.3% (+3.3) | 21.2% (+2.5) | 17.3% (+1.9) |
| High mortality | 12.4% (+2.5) | 20.6% (+1.9) | 16.8% (+1.5) |

The model gives about a fifth of the canopy the tool shows now: 21% in Bronx 2, 20% in Brooklyn 5
and Queens 4. The main reason is crown size. A first-planted tree's crown in 2040 has about 24% of
the area of a 27 ft crown, and a replacement tree is younger and smaller still. Replacement keeps
nearly every site occupied, so survival matters less than it would without it.

What each switch adds on its own, fixed rule → 2040 model:

| Switch | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Street trees | +0.7 → +0.1 | +1.0 → +0.2 | +1.2 → +0.3 |
| Public land | +2.3 → +0.5 | +1.5 → +0.3 | +0.6 → +0.1 |
| Backyards and businesses | +1.2 → +0.2 | +4.0 → +0.7 | +2.8 → +0.5 |
| Paved ground | +10.4 → +2.1 | +5.0 → +1.0 | +4.3 → +0.9 |

The same setting was also built end to end (`canopy run`, all four steps) for each district under
both rules, in a scratch copy of the store. Sidewalk in shade, 1 to 5 p.m.:

| | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Today | 33.4% | 34.9% | 35.0% |
| Fixed rule | 41.6% | 43.3% | 42.5% |
| 2040 model as decided | 35.6% | 36.9% | 36.9% |

Shade is still the geometric stand-in and heat the synthetic one, so read these as a check that
the build runs and moves the right way, not as findings. Under the fixed rule those builds wrote
the same `sites.json`, shade and heat files, byte for byte, as the stored `r8` results.

## Check: the two growth curves against trees Parks planted

This is the plan's check 2, run on Dec 21, 2026 with `uv run python scripts/growth_check.py`,
before the owner chose the growth curve. In its tables "fitted curve" is the Queens curves and
"observed curve" is the 0.7 cm a year now in use. It uses the trees in the three districts whose planting date NYC Parks recorded, and sets each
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

### What it means for decision 1

Both readings put growth at the fitted rate or near it, and neither supports 0.7 cm a year for
trees Parks planted in these districts. The owner chose 0.7 cm a year all the same, as the more
conservative rate from the literature. For trees Parks plants, the model is therefore cautious on
growth: at 8 to 10 years it gives a trunk of 10.9 cm where 14.5 cm was measured. The check says
nothing about yards or parking lots.

Two things the check suggests and this version does not act on: the fitted curves look fast for
the narrow or small class, and crowns in the first few years may be narrower than either curve
says.

## How it is wired

| Where | What |
|---|---|
| `config/app.json` `growth.model` | `fixed` (the fixed rule) or `growth-2040-v1` |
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

- **Today's trees.** This model does not touch them. A second model carries them to 2040, on
  since results `r14` (Dec 22, 2026): [todays-trees-model.md](todays-trees-model.md). By the canopy
  change measured from 2017 to 2021, it matters about as much as the planting.
- **A range in stored results.** A build uses one case. The low and high cases and the choices
  set aside are in `canopy growth` only.
- **The plan's check 1.** Reproducing the 27 ft mean from today's trees is not done. Its check 2
  is [above](#check-the-two-growth-curves-against-trees-parks-planted).
- **Growth by bed type.** The plan would use the slower growth for standard street beds and
  paved cutouts and the fitted curves elsewhere. Bed type is not in the data, so the slower growth
  applies everywhere. A site type can carry its own `curve` when it is.
- **Replacement by owner.** Dead trees are replaced on every kind of site, yards and parking lots
  included. The count of replacement plantings is not in the summary.
- **Care.** The plan's "with neighbors caring for them" figure is not built.
- **Placement.** Sites are still spaced and checked for the 27 ft crown. Shadow footprints
  computed ahead for one crown (a Technion stamp library) are not used with the model on.
- **Trees that die together.** Storms, pests and drought are left out; each tree lives or dies on
  its own.
- **A schedule.** Planting years are an assumption, spread evenly and assigned by position.
- No species choice, soil, pruning or climate change. Growth in yards, parks and parking lots is
  assumed from street trees in Queens.

## Wording changed with the switch

Changed in the same commit as the switch:

| Where | Was | Now |
|---|---|---|
| `config/app.json` `assumptions.short` (on every output) | "Trees at typical mature size, assumed to survive." | "New trees at the size they reach by 2040, planted from 2027 to 2034, counted by their chance of living, and replaced if they die. Today's trees, climate and buildings stay as they are. Not a forecast." |
| `config/app.json` `heatDisplay.label` | "… trees at maturity …" | "… new trees at their 2040 size …" |
| Map legend (`Results.tsx`) | "New trees at mature size" | "New trees at their 2040 size" |
| About (`Chrome.tsx`) | "drawn with a 27-foot crown" | Each new tree is drawn at its 2040 size, a crown 10 to 18 feet across; growth and survival come from published studies. "No budget and no years" is now "no budget and no planting schedule" |
| Hover on a new tree (`headlines.ts` `newTreeLines`) | "Medium: 8.2 m crown at maturity" | Planting year, 2040 crown and size class, the chance the tree is alive in 2040, and that it is replaced if it dies |
| Map drawing (`layers.ts` `newTrees`) | Crown and height from `treeSizes` | Each tree's `growth.crownDm` and `heightDm` from `sites.json`: the tree planted first, at its 2040 size |
| Detail panel (`DetailPanel.tsx`, `headlines.ts` `growthLine`) | "Tree cover 10.0% today, 24.5% planted." | "Tree cover 10.0% today, 13.0% in 2040. Planting is spread over 2027 to 2034. A tree that dies is replaced the next year, which takes about 7,312 replacement plantings by 2040. About 16,469 of the sites hold a living tree in 2040." The count of replacement plantings came with results `r12` |
| About the data (`config/datasets.json`) | "Typical mature tree dimensions … placeholder" | The 27 ft crown is listed for spacing only; the Urban Tree Database and the survival studies are registered; the tree points list their new use |

Left as it was:

| Where | Why |
|---|---|
| "30% by 2040" (`Results.tsx`, `DetailPanel.tsx`, `canopyGoal.label`) | With the model on the date is right (plan issue 11) |
| The map draws the tree planted first at every site | A site whose first tree died holds a younger, smaller replacement. Canopy, shade and heat count that; the drawing does not |
| The mock-up pictures on the landing page | The landing page (`site/index.html`) now says 2040 size where it said mature size, and no longer says the tool does not model growth. Its pictures were not redrawn and still show large crowns |

## How it was switched on

Done on Dec 21, 2026:

1. `growth.model` set to `growth-2040-v1` in `config/app.json`, and `resultsVersion` to `r10`. The
   model is not part of a setting's hash, so without a new version old and new results would
   share addresses. `r9` is skipped: a build of another change, not merged, had used that name.
2. `uv run python scripts/build_app_data.py --stats-only`: the district files carry what each
   switch adds (`meta.stats.parts`), which follows the model. This mode rewrites that and
   `config.json` from the district files already built, and needs no data package. Run with the
   fixed rule, it reproduces the stored `r8` files byte for byte.
3. `uv run canopy precompute`: all 48 settings. Build times are unchanged (about a second a
   setting locally).
4. The wording changes above, in the same commit.

**Results `r12` (Dec 22, 2026).** `summary.json` gained `growth.expectedReplantings`: the
replacement trees planted by 2040, on top of `treesPlanted` (`growth.replantings`, per site). A
tree that dies in 2040 itself is replaced in 2041 and is not counted, nor is a yard that was never
planted. No other figure changed. `r11` is skipped, for the same reason as `r9`: a build of another
change, not merged, uses that name.

To go back to the fixed rule, set `growth.model` to `fixed` and bump `resultsVersion` again.

`canopy place` and the placement checks keep reporting canopy for the 27 ft crown, by design:
they compare layouts, not horizons.
