# Today's trees in 2040

As of Dec 22, 2026. A first version. It is built and tested, and it is **off**: config
`baseline.model` is `fixed`, so stored results `r12` and the app are unchanged.

Code: `pipeline/src/canopy_pipeline/baseline.py`. Settings and measured inputs:
`config/baseline.json`. It follows [ufp-alignment-plan.md](ufp-alignment-plan.md) ("Today's
trees", and Phase 4), at the one year the tool simulates, 2040.

- [Why](#why)
- [What it does](#what-it-does)
- [What was measured](#what-was-measured)
- [Results](#results)
- [How it joins the new trees](#how-it-joins-the-new-trees)
- [What it leaves out](#what-it-leaves-out)
- [Decisions for the owner](#decisions-for-the-owner)
- [Running it](#running-it)
- [Switching it on](#switching-it-on)

## Why

The growth model ([growth-model.md](growth-model.md)) grows the trees the tool plants. Today's
trees are held exactly as the 2021 survey found them: none grows and none dies. So a figure such
as "13.0% in 2040" for Bronx 2 is today's 10.0% unchanged, plus new trees at their 2040 size.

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

Canopy in 2040 with all four switches on. The first row is the tool as it is. "New trees add"
is the growth model as decided (results `r12`). From `uv run canopy baseline --markdown`.

**Bronx 2**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (in use) | 10.0% | +0.0 | +3.0 | 13.0% |
| Model as set | 13.3% | +3.3 | +2.9 | 16.1% |
| One change: all the measured gain counted | 14.5% | +4.5 | +2.8 | 17.3% |
| One change: net change continues as a straight line | 15.2% | +5.2 | +2.8 | 18.0% |
| One change: new trees' canopy added in full | 13.3% | +3.3 | +3.0 | 16.2% |
| What if: loss on private land is halved | 14.7% | +4.7 |  |  |

**Brooklyn 5**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (in use) | 18.6% | +0.0 | +2.3 | 21.0% |
| Model as set | 22.1% | +3.5 | +2.2 | 24.3% |
| One change: all the measured gain counted | 23.9% | +5.3 | +2.2 | 26.1% |
| One change: net change continues as a straight line | 23.7% | +5.1 | +2.2 | 25.9% |
| One change: new trees' canopy added in full | 22.1% | +3.5 | +2.3 | 24.4% |
| What if: loss on private land is halved | 25.2% | +6.6 |  |  |

**Queens 4**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (in use) | 15.3% | +0.0 | +1.8 | 17.1% |
| Model as set | 16.6% | +1.3 | +1.7 | 18.4% |
| One change: all the measured gain counted | 18.1% | +2.7 | +1.7 | 19.8% |
| One change: net change continues as a straight line | 17.1% | +1.8 | +1.7 | 18.9% |
| One change: new trees' canopy added in full | 16.6% | +1.3 | +1.8 | 18.4% |
| What if: loss on private land is halved | 19.9% | +4.5 |  |  |

Read across the three districts:

| All four switches | Today | Today's trees in 2040 | New trees add | Canopy in 2040 | Now shown |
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
- A setting with **no switches on** shows today's trees in 2040, not today's canopy.

In stored results: `summary.json` gains a `baseline` block (model, year, method, today's canopy,
today's trees in 2040, the change, the share of new canopy kept, and the same by kind of land);
`canopy.afterPct`, `canopy.allPct`, `goal` and each switch's points in `parts` include it;
`parts.todaysTreesPct` is the figure with no new tree. `engines.baseline` names the model.

## What it leaves out

- **Shade and heat.** The model gives areas, not a map. Shade and felt heat still see today's
  trees exactly as they stand, so with the model on the canopy figure counts their growth and
  the shade and heat figures do not. Growing today's crowns on the map is a separate, larger job
  (see "Decisions").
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

Each is one named setting, and none is made yet. The settings as they stand are proposals.

1. **How the measured change is carried to 2040**: `trend` (as set, levels off, cautious),
   `line` (straight line, higher), or keep holding today's canopy.
2. **Whether new planting is left out of the gain**: 12% left out (as set), or all the measured
   gain counted. Counting it all adds 1.2 to 1.8 points.
3. **Whether to switch it on before shade and heat can follow.** On now: the canopy figure for
   2040 counts today's trees and says shade and heat do not. Later: wait until today's crowns
   can also be grown on the map.

## Running it

```bash
uv run canopy baseline [--district 202] [--markdown]     # the tables on this page; stores nothing
uv run python scripts/baseline_inputs.py --package package   # re-measure from the data package
```

Tests: `pipeline/tests/test_baseline.py`.

## Switching it on

1. Set `baseline.model` to `trend-2040-v1` in `config/app.json` and bump `resultsVersion`: the
   model is not part of a setting's hash.
2. `uv run python scripts/build_app_data.py --stats-only`, then `uv run canopy precompute`.
3. Change the app in the same commit. At least: the detail panel sentence and the tree cover
   bar (today, today's trees in 2040, new trees); the state with no switches on, which now shows
   a 2040 figure; the line under every result ("Today's trees ... stay as they are" is no longer
   true for canopy, and still true for shade and heat); About and About the data (the canopy
   change map has a new use).
