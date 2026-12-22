# Today's trees in 2040

As of Dec 22, 2026. A first version, **on since results `r14`** (config `baseline.model` is
`trend-2040-v1`). Tree cover, shade and heat all count today's trees as the model has them in
2040. The owner chose the settings and to switch it on (Dec 22, 2026). A review of the method against
the literature the same day proposes three corrections (see
[Decisions](#decisions-for-the-owner)); they are not decided or built.

Code: `pipeline/src/canopy_pipeline/baseline.py` (areas) and `baseline_map.py` (the map that
shade and heat use). Settings and measured inputs: `config/baseline.json`. It follows [ufp-alignment-plan.md](ufp-alignment-plan.md) ("Today's
trees", and Phase 4), at the one year the tool simulates, 2040.

- [Why](#why)
- [What it does](#what-it-does)
- [What was measured](#what-was-measured)
- [Results](#results)
- [How it joins the new trees](#how-it-joins-the-new-trees)
- [Shade and heat: today's trees on the map](#shade-and-heat-todays-trees-on-the-map)
- [What it leaves out](#what-it-leaves-out)
- [Decisions for the owner](#decisions-for-the-owner)
- [Running it](#running-it)
- [After a change to the settings](#after-a-change-to-the-settings)

## Why

The growth model ([growth-model.md](growth-model.md)) grows the trees the tool plants. Up to
results `r12`, today's trees were held exactly as the 2021 survey found them: none grew and none
died. So a figure such as "13.0% in 2040" for Bronx 2 was today's 10.0% unchanged, plus new
trees at their 2040 size.

That leaves out most of the change. Between the 2017 and 2021 lidar flights, with no help from
this tool, canopy rose from 8.5% to 10.0% in Bronx 2, from 17.1% to 18.6% in Brooklyn 5 and
from 14.5% to 15.3% in Queens 4. Carried to 2040, the change in today's trees is about as
large as everything the four switches plant, and larger in two of the three districts.

## What it does

For each kind of land in a district (the tool's land classes: street, park, 1–2 unit house and
so on), it takes two measured areas from the canopy change map of 2017 to 2021:

- **lost**: canopy in 2017 that was not canopy in 2021;
- **gained**: canopy in 2021 that was not canopy in 2017.

It turns them into a yearly rule and runs it for the 19 years from 2021 to 2040:

    canopy next year = canopy this year × (1 − share lost a year) + area gained a year

The share lost a year and the area gained a year are the pair that turn the 2017 canopy into
the 2021 canopy in four steps (`baseline.yearly`; a test checks this for every row). Under this
rule canopy does not grow without limit: it levels off where yearly loss equals yearly gain.

Two things are taken off or held back:

- **New planting is left out of the gain.** Some of the canopy gained between the flights came
  from trees planted in those years. The tool counts new planting itself, so 12% of the measured
  gain is left out (`gain.plantedShare`). The plan gives 10 to 13% citywide; the figure was not
  re-derived here.
- **Canopy stays between nothing and the land's area.**

The method is one of three (`projection.method`):

| Method | What it assumes | Reading |
|---|---|---|
| `trend` (as set) | The same share lost and the same area gained every year | Levels off. The cautious one: see "What it leaves out" on noise |
| `line` | The net change per year, unchanged | Higher wherever canopy is growing; has no ceiling but the land |
| `hold` | No change | What the tool does with the model off |

## What was measured

Source: the TNC / UVM tree canopy change map, 2017 to 2021, 6 inch cells (Zenodo
10.5281/zenodo.14053441), as it is in the data package (`canopy_change_2017_2021_6in_<cd>.tif`).
`scripts/baseline_inputs.py` counts its cells inside each district line by kind of land and
writes acres into `config/baseline.json` (`measured`). The kind of land is the tax lot's land
class, a Parks property where there is no lot, and street everywhere else. It reads every
fourth cell each way (2 ft cells); reading every second cell moved Queens 4's totals by less
than 0.1%.

Canopy in 2021 by this count is the tool's own figure for today: 10.0%, 18.6% and 15.3%.

"Lost a year" and "gained a year" are the fitted yearly rule. The last column is that land's
canopy in 2040 with the settings as they are.

**Bronx 2**

| Kind of land | Acres | Canopy 2017 | Canopy 2021 | Lost a year | Gained a year, acres | Today's trees in 2040 |
|---|---:|---:|---:|---:|---:|---:|
| Street (right of way) | 356 | 11.2% | 14.4% | 3.9% | 4.54 | 22.1% |
| NYC Parks property | 60 | 43.3% | 49.3% | 1.5% | 1.33 | 69.0% |
| NYCHA campus | 9 | 19.5% | 23.2% | 3.7% | 0.15 | 31.8% |
| Public schoolyard | 27 | 6.4% | 8.1% | 3.2% | 0.18 | 12.6% |
| Other City-owned site | 367 | 5.0% | 5.0% | 12.6% | 2.24 | 4.3% |
| State or federal site | 22 | 1.9% | 2.5% | 6.8% | 0.07 | 3.5% |
| 1–2 unit house | 42 | 11.3% | 13.0% | 7.8% | 0.56 | 14.8% |
| Multifamily building | 86 | 10.0% | 10.8% | 7.2% | 0.83 | 11.4% |
| Hospital, university or faith institution | 20 | 22.8% | 25.0% | 3.5% | 0.27 | 29.8% |
| Commercial lot or parking | 107 | 6.0% | 6.4% | 9.3% | 0.70 | 6.2% |
| Industrial and other | 323 | 2.4% | 3.3% | 6.6% | 1.33 | 4.9% |
| All land | 1,419 | 8.5% | 10.0% |  |  | 13.2% |

**Brooklyn 5**

| Kind of land | Acres | Canopy 2017 | Canopy 2021 | Lost a year | Gained a year, acres | Today's trees in 2040 |
|---|---:|---:|---:|---:|---:|---:|
| Street (right of way) | 1,020 | 19.5% | 23.0% | 3.2% | 15.86 | 32.1% |
| NYC Parks property | 185 | 35.8% | 40.3% | 2.3% | 3.68 | 53.0% |
| NYCHA campus | 138 | 48.8% | 51.0% | 1.8% | 1.94 | 56.6% |
| Public schoolyard | 79 | 10.7% | 12.0% | 3.4% | 0.56 | 15.0% |
| Other City-owned site | 120 | 13.5% | 16.0% | 4.8% | 1.56 | 20.9% |
| State or federal site | 61 | 2.3% | 3.2% | 4.1% | 0.19 | 5.2% |
| 1–2 unit house | 679 | 14.7% | 14.6% | 7.7% | 7.46 | 13.1% |
| Multifamily building | 390 | 15.6% | 16.0% | 5.5% | 3.80 | 15.6% |
| Hospital, university or faith institution | 213 | 19.9% | 20.2% | 4.3% | 2.04 | 19.8% |
| Commercial lot or parking | 382 | 7.1% | 7.8% | 5.4% | 2.22 | 8.9% |
| Industrial and other | 303 | 6.8% | 6.8% | 6.8% | 1.44 | 6.3% |
| All land | 3,570 | 17.1% | 18.6% |  |  | 22.1% |

**Queens 4**

| Kind of land | Acres | Canopy 2017 | Canopy 2021 | Lost a year | Gained a year, acres | Today's trees in 2040 |
|---|---:|---:|---:|---:|---:|---:|
| Street (right of way) | 477 | 21.1% | 23.2% | 3.1% | 5.71 | 27.9% |
| NYC Parks property | 28 | 43.2% | 48.3% | 1.6% | 0.56 | 64.8% |
| Public schoolyard | 35 | 6.9% | 8.4% | 4.7% | 0.26 | 11.6% |
| Other City-owned site | 11 | 11.0% | 12.0% | 3.1% | 0.07 | 14.1% |
| State or federal site | 31 | 18.9% | 19.2% | 8.5% | 0.52 | 17.8% |
| 1–2 unit house | 274 | 12.3% | 12.2% | 8.3% | 2.76 | 11.0% |
| Multifamily building | 398 | 10.1% | 10.3% | 8.4% | 3.58 | 9.6% |
| Hospital, university or faith institution | 33 | 10.4% | 11.3% | 4.8% | 0.24 | 12.6% |
| Commercial lot or parking | 165 | 5.5% | 5.3% | 9.6% | 0.80 | 4.6% |
| Industrial and other | 57 | 17.9% | 17.1% | 4.7% | 0.36 | 14.0% |
| All land | 1,509 | 14.5% | 15.3% |  |  | 16.6% |

What stands out:

- **Streets and parks gained the most and lost the least.** Street canopy rose by 2 to 3.5
  points of street land in four years in every district.
- **Houses are flat or falling.** 1–2 unit house lots lose about 8% of their canopy a year and
  gain it back, with no net gain in Brooklyn 5 or Queens 4.
- **Other City-owned sites in Bronx 2** (367 acres) lose 12.6% a year and stay at 5%.

## Results

Canopy in 2040 with all four switches on. The first row is the tool up to results `r12`; the
second is what it shows now. "New trees add" is the growth model as decided. From
`uv run canopy baseline --markdown`.

**Bronx 2**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (up to `r12`) | 10.0% | +0.0 | +3.0 | 13.0% |
| Model as set (in use) | 13.3% | +3.3 | +2.9 | 16.1% |
| One change: all the measured gain counted | 14.5% | +4.5 | +2.8 | 17.3% |
| One change: net change continues as a straight line | 15.2% | +5.2 | +2.8 | 18.0% |
| One change: new trees' canopy added in full | 13.3% | +3.3 | +3.0 | 16.2% |
| What if: loss on private land is halved | 14.7% | +4.7 |  |  |

**Brooklyn 5**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (up to `r12`) | 18.6% | +0.0 | +2.3 | 21.0% |
| Model as set (in use) | 22.1% | +3.5 | +2.2 | 24.3% |
| One change: all the measured gain counted | 23.9% | +5.3 | +2.2 | 26.1% |
| One change: net change continues as a straight line | 23.7% | +5.1 | +2.2 | 25.9% |
| One change: new trees' canopy added in full | 22.1% | +3.5 | +2.3 | 24.4% |
| What if: loss on private land is halved | 25.2% | +6.6 |  |  |

**Queens 4**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (up to `r12`) | 15.3% | +0.0 | +1.8 | 17.1% |
| Model as set (in use) | 16.6% | +1.3 | +1.7 | 18.4% |
| One change: all the measured gain counted | 18.1% | +2.7 | +1.7 | 19.8% |
| One change: net change continues as a straight line | 17.1% | +1.8 | +1.7 | 18.9% |
| One change: new trees' canopy added in full | 16.6% | +1.3 | +1.8 | 18.4% |
| What if: loss on private land is halved | 19.9% | +4.5 |  |  |

Read across the three districts:

| All four switches | Today | Today's trees in 2040 | New trees add | Canopy in 2040 | Shown up to `r12` |
|---|---:|---:|---:|---:|---:|
| Bronx 2 | 10.0% | 13.3% (+3.3) | +2.9 | 16.1% | 13.0% |
| Brooklyn 5 | 18.6% | 22.1% (+3.5) | +2.2 | 24.3% | 21.0% |
| Queens 4 | 15.3% | 16.6% (+1.3) | +1.7 | 18.4% | 17.1% |

No district reaches 30% in 2040 under any reading here.

The last row of each table is a what-if, not a setting: the same model with the measured loss
halved on private land (houses, multifamily, institutions, commercial and industrial lots). It
is the plan's preservation lever as a figure: worth 1.4 points in Bronx 2, 3.1 in Brooklyn 5
and 3.3 in Queens 4, more than planting adds in the last two.

## How it joins the new trees

With the model on, the canopy of a setting in 2040 is

    today's trees in 2040  +  new trees' canopy × share of today's open ground still open

- **Today's trees in 2040** is the tool's own figure for today's canopy times the district's
  measured change (`baseline.horizon_pct`), so the two never disagree about today.
- **New trees' canopy** is counted, as now, only over ground that is open today. By 2040 today's
  trees cover some of that ground, so the new canopy is scaled by the share of today's open
  ground still open (`baseline.open_ground_kept`): 0.96 in Bronx 2 and Brooklyn 5, 0.98 in
  Queens 4. This treats the spread of today's canopy as even across open ground, which it is not:
  it happens at crown edges, and new sites are spaced away from today's trees. `newTrees.overlap`
  `none` adds the new canopy in full; the difference is 0.1 point.
- A setting with **no new trees** shows today's trees in 2040, not today's canopy.

In stored results: `summary.json` gains a `baseline` block (model, year, method, today's canopy,
today's trees in 2040, the change, the share of new canopy kept, and the same by kind of land);
`canopy.afterPct`, `canopy.allPct`, `goal` and each switch's points in `parts` include it;
`parts.todaysTreesPct` is the figure with no new tree. `engines.baseline` names the model.

## Shade and heat: today's trees on the map

The model above gives areas: so many acres of canopy on each kind of land in 2040. Shade and
felt heat need a map of crowns. `baseline_map.py` makes one in the simplest way that agrees with
those areas. It is a simulation, not a forecast of any one tree:

- Every tree standing today keeps its place.
- The crowns on one kind of land are all made wider, or narrower, by the same ratio. The ratio
  is found by trial so that the crowns, as the shade engine draws them, together cover the area
  the model gives for that kind of land. Crowns overlap, so the ratio is more than the square
  root of the change in area.
- A tree whose crown widens grows taller by the same ratio, up to 25 m (`map.heightCapM`). A
  tree already taller keeps its height, and so does a tree whose crown narrows.
- Crown radius stays between 0.8 and 16 m, the limits the district build puts on today's crowns.
- Trees in the 300 m buffer outside the district line get the district's ratios.

For example, street trees: canopy × 1.54 in Bronx 2 needs crowns 1.29 times as wide; × 1.39 in
Brooklyn 5, 1.22 times; × 1.21 in Queens 4, 1.12 times. On house lots in Brooklyn 5 and Queens 4,
where canopy falls to 0.90 of today's, crowns are drawn 0.94 times as wide.

The district build draws these crowns' shadows exactly as it draws today's, and stores the
result beside today's shade (`pipeline-data/<v>/<cd>/then.npz`; for the browser
`shade_then.u8` and `trees_then.json`). The file carries a signature of the settings it was made
with, and the pipeline refuses one made with other settings. Then, for every setting:

- **Shade** starts from the shade of today's trees in 2040, and the new trees are added to it.
  The stored changed cells (`shade_pos.u32`, `shade_after.u8`) are against that shade, not
  today's. `summary.json` gives `shade.windowTodaysTrees` and `shade.todaysTreesByHour`: sidewalk
  shade with today's trees alone in 2040.
- **Heat** is computed from the whole change in shade since today: what today's trees do by
  2040 and what the new trees add. The surface mix under the heat engine (how much of each cell
  is green) is not changed.
- A setting with **no new trees** still differs from today in shade and heat.

Sidewalk in shade, 1 to 5 p.m., and the district's average felt heat:

| | Shade today | Today's trees alone, 2040 | All four switches, 2040 | Up to `r12` | Heat, all four | Up to `r12` |
|---|---:|---:|---:|---:|---:|---:|
| Bronx 2 | 33.4% | 39.1% | 41.1% | 35.6% | 1.7 °F cooler | 1.0 °F |
| Brooklyn 5 | 34.9% | 39.7% | 41.5% | 36.9% | 1.5 °F cooler | 0.7 °F |
| Queens 4 | 35.0% | 37.6% | 39.5% | 36.9% | 0.9 °F cooler | 0.5 °F |

Shade and heat are still the stand-in engines (geometric shade, synthetic heat), so these are
figures to judge the tool by, not findings.

In the app: with new trees on the map, today's trees are drawn at their simulated 2040 size
(hover gives both sizes); "Hold to see today" shows them as they are. The tree cover bar has
three parts (today, today's trees by 2040, with the new trees). Shade says what today's trees
alone come to. The opening panel, with no switch on, says what today's trees come to by 2040.

## What it leaves out

- **Where the new canopy really is.** On the map all of the change is drawn as wider or
  narrower crowns on the trees that stand today. Canopy gained where no tree stands today
  (seedlings, trees the City plants) has no place of its own, and canopy lost is not drawn as
  trees removed. District totals agree with the model; a single block may not.
- **The count of canopy and the map are two measures.** Tree cover comes from the areas (the
  canopy map), shade from crowns drawn as discs. They are made to change by the same factor on
  each kind of land, not to be the same picture.
- **Where trees are placed.** Planting sites and their scores still use today's shade and
  today's canopy. A site is not dropped because a neighbour's crown grows over it; the tree
  cover figure allows for that overlap as a share (see above), the map does not.
- **A Technion drop.** The shade of today's trees in 2040 is drawn by the build's own geometric
  engine. If today's shade is replaced by the lab's model, the 2040 shade needs the lab's model
  run on the 2040 crowns; the build skips its consistency check for such a district and the
  files should not be used until then.
- **Noise in the measured gain and loss.** Lidar noise, crown edges that moved and pruning all
  show up as both gain and loss, by about the same area. Net change is reliable; a loss rate
  here is not a tree-removal rate. In the `trend` method the extra churn pulls the projection
  towards today's canopy, so it errs low. The `line` method uses only the net change.
- **Two flights only.** One four-year interval sets the rates. The plan's alternative interval
  (2010 to 2017, from TNC's Growing Greener tables, Zenodo 20274414) is not in the data package
  and is not built, so the plan's check 3 (backcast from 2017 with the earlier rates) is not done.
- **Constant rates.** No storms, pests, heat or development, and no change in how fast the City
  plants or prunes.
- **Small classes.** A kind of land with a few acres in a district (NYCHA in Bronx 2: 9 acres)
  has rates set by a handful of trees.
- **The view.** Figures for the part of the district in view are not changed; the model is by
  district.
- **Today's trees are not aged one by one.** Trunk sizes and species are known only for street
  and park trees, so the model uses measured canopy change and not growth curves.

## Decisions for the owner

Put to the owner on a review page on Dec 22, 2026.

1. **How the measured change is carried to 2040.** Decided Dec 22, 2026: `trend`, the same
   share lost and the same area gained every year.
2. **Whether new planting is left out of the gain.** Decided Dec 22, 2026: left out. Today's
   trees means only the trees standing today; every new tree comes from a switch. The 12% is the
   plan's citywide estimate of the planted share, not a figure measured for these districts.
3. **Whether to switch it on before shade and heat can follow.** Decided Dec 22, 2026: switch
   it on, and compute every outcome from the full canopy of 2040, by simulation for now. That is
   the map described above.

**Reviewed on Dec 22, 2026: measured change, or published growth rates.** The owner asked why
today's trees do not grow by published rates, as the new trees do, and asked for a review of the
literature. The review, its figures and every source are on the methodology page
(`app/public/methodology.html`, section "Today's trees in 2040"). In short:

- The City's Urban Forest Plan projects existing canopy from the same two surveys, by property
  type (its endnote 6), and finds 30% in 2055 or later. Carried forward citywide, this model's
  rule gives about 27% in 2040, the same pace. Other cities do the same. Tree-by-tree models
  (i-Tree Forecast) are used for planted trees; Toronto's run of one on its standing trees
  projected a decline while the city measured growth.
- Published death rates for standing street trees are 2% to 4% a year (Philadelphia 3.7%,
  Boston 3.1%); none exists for New York. NYC Parks' removal counts imply 1.3% to 2.0%.
- Split by patch, the change map shows new trees were 14%, 9% and 12% of the gain in Bronx 2,
  Brooklyn 5 and Queens 4 (the flat 12% is close), whole patches of canopy were lost at 0.8% to
  1.2% a year, and the trees standing in 2017 came to 1.12, 1.07 and 1.03 times their canopy by
  2021.

A rough test of the other way, each tree standing today grown by the new-tree model's rates
(trunk 0.7 cm a year, crown from the USDA equations), with no species known and a size class drawn
from the district's planting mix. A tree that dies on City-managed land is replaced the next year:

| Canopy of today's trees in 2040, as a multiple of today's | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Measured change (in use) | 1.33 | 1.19 | 1.09 |
| Published growth, 1% of trees die a year | 1.23 | 1.12 | 1.16 |
| Published growth, 2% die a year | 1.06 | 0.96 | 0.99 |
| Published growth, 3% die a year | 0.91 | 0.82 | 0.84 |

**Proposed to the owner, not yet decided or built.** Keep the measured change as the engine, with
three corrections: take new trees out by the share measured per district and kind of land
(patches of 2021 canopy holding no 2017 canopy), in place of the flat 12%; draw the 2040 map
tree by tree, sharing each kind of land's change among its trees by the published growth curves;
and show beside the figure what published rates would give, with the cautions (two May surveys,
only the net change is firm, Tropical Storm Isaias and the MillionTreesNYC plantings fall in the
four years).

## Running it

```bash
uv run canopy baseline [--district 202] [--markdown]     # the tables on this page; stores nothing
uv run python scripts/baseline_inputs.py --package package   # re-measure from the data package
```

Tests: `pipeline/tests/test_baseline.py` (areas) and `test_baseline_map.py` (crowns, shade and
heat).

## After a change to the settings

The model is not part of a setting's hash, and the shade of today's trees in 2040 is a district
file. After any change to `config/baseline.json`:

1. Bump `resultsVersion` in `config/app.json`.
2. `uv run python scripts/build_app_data.py --todays-trees [--package DIR]`: redraws today's
   crowns and their shade for the districts already built (a few seconds each), after checking
   that the package reproduces the district's shade today. It needs the data package. A full
   build writes the same files.
3. `uv run canopy precompute`, then deploy the data and the app together.

To switch the model off, set `baseline.model` to `fixed` and bump `resultsVersion`; the app
follows the stored results and the config.
