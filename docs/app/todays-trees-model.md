# Today's trees in 2040

As of Dec 22, 2026. **On since results `r14`** (config `baseline.model` is `trend-2040-v1`),
corrected in three ways in `r15` after a review of the method against the literature the same
day. Tree cover, shade and heat all count today's trees as the model has them in 2040. The
owner chose the settings, to switch it on, and the three corrections (see
[Decisions](#decisions-for-the-owner)). The account for readers outside the team, with every
source, is the methodology page (`app/public/methodology.html`).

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
- [Beside the figure: what published rates would give](#beside-the-figure-what-published-rates-would-give)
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

- **Trees new since 2017 are left out of the gain.** Only the trees standing today are grown;
  every new tree comes from a switch. Canopy gained on a patch of 2021 canopy that holds no
  canopy of 2017 is a tree that was not there in 2017, and each kind of land leaves out its own
  measured share of such gain (`gain.planted` `measured`; the acres are `gainedNew` in the
  measured block). See the table under [What was measured](#what-was-measured). Results `r14`
  left out 12% everywhere (`gain.planted` `share`, `gain.plantedShare`).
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

**Gain from trees new since 2017.** The script also joins the 2021 canopy into patches (cells
touching at a side or a corner) and counts the gain on patches that hold no 2017 canopy. This is
the rule The Nature Conservancy uses to separate new trees from the growth of existing ones
(about 10% of gain citywide for 2017 to 2021). A tree planted beside an older crown is counted
as growth, so the share is a floor. Share of each land's gain, which the model leaves out:

| Kind of land | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Street (right of way) | 10% | 8% | 8% |
| NYC Parks property | 5% | 7% | 3% |
| NYCHA campus | 4% | 3% |  |
| Public schoolyard | 10% | 13% | 17% |
| Other City-owned site | 24% | 12% | 12% |
| State or federal site | 12% | 11% | 8% |
| 1–2 unit house | 13% | 11% | 15% |
| Multifamily building | 7% | 8% | 17% |
| Hospital, university or faith institution | 8% | 8% | 8% |
| Commercial lot or parking | 17% | 10% | 17% |
| Industrial and other | 31% | 13% | 8% |
| All land | 14% | 9% | 12% |

"Lost a year" and "gained a year" are the fitted yearly rule. The last column is that land's
canopy in 2040 with the settings as they are.

**Bronx 2**

| Kind of land | Acres | Canopy 2017 | Canopy 2021 | Lost a year | Gained a year, acres | Today's trees in 2040 |
|---|---:|---:|---:|---:|---:|---:|
| Street (right of way) | 356 | 11.2% | 14.4% | 3.9% | 4.54 | 22.5% |
| NYC Parks property | 60 | 43.3% | 49.3% | 1.5% | 1.33 | 71.5% |
| NYCHA campus | 9 | 19.5% | 23.2% | 3.7% | 0.15 | 33.8% |
| Public schoolyard | 27 | 6.4% | 8.1% | 3.2% | 0.18 | 12.8% |
| Other City-owned site | 367 | 5.0% | 5.0% | 12.6% | 2.24 | 3.8% |
| State or federal site | 22 | 1.9% | 2.5% | 6.8% | 0.07 | 3.5% |
| 1–2 unit house | 42 | 11.3% | 13.0% | 7.8% | 0.56 | 14.7% |
| Multifamily building | 86 | 10.0% | 10.8% | 7.2% | 0.83 | 11.9% |
| Hospital, university or faith institution | 20 | 22.8% | 25.0% | 3.5% | 0.27 | 30.7% |
| Commercial lot or parking | 107 | 6.0% | 6.4% | 9.3% | 0.70 | 6.0% |
| Industrial and other | 323 | 2.4% | 3.3% | 6.6% | 1.33 | 4.0% |
| All land | 1,419 | 8.5% | 10.0% |  |  | 13.1% |

**Brooklyn 5**

| Kind of land | Acres | Canopy 2017 | Canopy 2021 | Lost a year | Gained a year, acres | Today's trees in 2040 |
|---|---:|---:|---:|---:|---:|---:|
| Street (right of way) | 1,020 | 19.5% | 23.0% | 3.2% | 15.86 | 33.0% |
| NYC Parks property | 185 | 35.8% | 40.3% | 2.3% | 3.68 | 54.5% |
| NYCHA campus | 138 | 48.8% | 51.0% | 1.8% | 1.94 | 58.8% |
| Public schoolyard | 79 | 10.7% | 12.0% | 3.4% | 0.56 | 14.9% |
| Other City-owned site | 120 | 13.5% | 16.0% | 4.8% | 1.56 | 20.9% |
| State or federal site | 61 | 2.3% | 3.2% | 4.1% | 0.19 | 5.2% |
| 1–2 unit house | 679 | 14.7% | 14.6% | 7.7% | 7.46 | 13.2% |
| Multifamily building | 390 | 15.6% | 16.0% | 5.5% | 3.80 | 16.1% |
| Hospital, university or faith institution | 213 | 19.9% | 20.2% | 4.3% | 2.04 | 20.3% |
| Commercial lot or parking | 382 | 7.1% | 7.8% | 5.4% | 2.22 | 9.0% |
| Industrial and other | 303 | 6.8% | 6.8% | 6.8% | 1.44 | 6.3% |
| All land | 3,570 | 17.1% | 18.6% |  |  | 22.6% |

**Queens 4**

| Kind of land | Acres | Canopy 2017 | Canopy 2021 | Lost a year | Gained a year, acres | Today's trees in 2040 |
|---|---:|---:|---:|---:|---:|---:|
| Street (right of way) | 477 | 21.1% | 23.2% | 3.1% | 5.71 | 28.7% |
| NYC Parks property | 28 | 43.2% | 48.3% | 1.6% | 0.56 | 67.9% |
| Public schoolyard | 35 | 6.9% | 8.4% | 4.7% | 0.26 | 11.2% |
| Other City-owned site | 11 | 11.0% | 12.0% | 3.1% | 0.07 | 14.2% |
| State or federal site | 31 | 18.9% | 19.2% | 8.5% | 0.52 | 18.5% |
| 1–2 unit house | 274 | 12.3% | 12.2% | 8.3% | 2.76 | 10.7% |
| Multifamily building | 398 | 10.1% | 10.3% | 8.4% | 3.58 | 9.2% |
| Hospital, university or faith institution | 33 | 10.4% | 11.3% | 4.8% | 0.24 | 12.9% |
| Commercial lot or parking | 165 | 5.5% | 5.3% | 9.6% | 0.80 | 4.4% |
| Industrial and other | 57 | 17.9% | 17.1% | 4.7% | 0.36 | 14.3% |
| All land | 1,509 | 14.5% | 15.3% |  |  | 16.7% |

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
| Model as set (in use) | 13.2% | +3.2 | +2.9 | 16.0% |
| One change: all the measured gain counted | 14.5% | +4.5 | +2.8 | 17.3% |
| One change: 12% of the gain left out everywhere (results `r14`) | 13.3% | +3.3 | +2.9 | 16.1% |
| One change: net change continues as a straight line | 14.9% | +4.9 | +2.8 | 17.7% |
| One change: new trees' canopy added in full | 13.2% | +3.2 | +3.0 | 16.2% |
| What if: loss on private land is halved | 14.5% | +4.6 |  |  |

**Brooklyn 5**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (up to `r12`) | 18.6% | +0.0 | +2.3 | 21.0% |
| Model as set (in use) | 22.6% | +4.0 | +2.2 | 24.8% |
| One change: all the measured gain counted | 23.9% | +5.3 | +2.2 | 26.1% |
| One change: 12% of the gain left out everywhere (results `r14`) | 22.1% | +3.5 | +2.2 | 24.3% |
| One change: net change continues as a straight line | 24.4% | +5.8 | +2.1 | 26.6% |
| One change: new trees' canopy added in full | 22.6% | +4.0 | +2.3 | 24.9% |
| What if: loss on private land is halved | 25.8% | +7.1 |  |  |

**Queens 4**

| Today's trees | Their canopy in 2040 | Change | New trees add, all four switches | Canopy in 2040 |
|---|---:|---:|---:|---:|
| Held as they are (up to `r12`) | 15.3% | +0.0 | +1.8 | 17.1% |
| Model as set (in use) | 16.8% | +1.4 | +1.7 | 18.5% |
| One change: all the measured gain counted | 18.1% | +2.7 | +1.7 | 19.8% |
| One change: 12% of the gain left out everywhere (results `r14`) | 16.6% | +1.3 | +1.7 | 18.4% |
| One change: net change continues as a straight line | 17.2% | +1.9 | +1.7 | 18.9% |
| One change: new trees' canopy added in full | 16.8% | +1.4 | +1.8 | 18.5% |
| What if: loss on private land is halved | 19.9% | +4.6 |  |  |

Read across the three districts:

| All four switches | Today | Today's trees in 2040 | New trees add | Canopy in 2040 | In `r14` | Shown up to `r12` |
|---|---:|---:|---:|---:|---:|---:|
| Bronx 2 | 10.0% | 13.2% (+3.2) | +2.9 | 16.0% | 16.1% | 13.0% |
| Brooklyn 5 | 18.6% | 22.6% (+4.0) | +2.2 | 24.8% | 24.3% | 21.0% |
| Queens 4 | 15.3% | 16.8% (+1.4) | +1.7 | 18.5% | 18.4% | 17.1% |

No district reaches 30% in 2040 under any reading here.

The last row of each table is a what-if, not a setting: the same model with the measured loss
halved on private land (houses, multifamily, institutions, commercial and industrial lots). It
is the plan's preservation lever as a figure: worth about 1.4 points in Bronx 2, 3.1 in Brooklyn 5
and 3.2 in Queens 4, more than planting adds in the last two.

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
- **Where a kind of land gains canopy**, every tree on it is given the same trunk growth, and
  its crown and height follow the USDA Urban Tree Database curves from trunk to crown that the
  new trees use (`config/growth.json`). The tree's trunk today is read off the curve at its
  crown. A young tree's crown widens much more from that growth than an old tree's; a tree at
  the end of its curve stays as it is. The trunk growth is found by trial so that the crowns,
  as the shade engine draws them, together cover the area the model gives for that kind of
  land (`map.crowns` `grown`).
- **Where a kind of land loses canopy**, its crowns are all narrowed by one ratio and keep
  their height. The curves say nothing about loss, and no tree is taken off the map.
- Today's trees have no species on record. Each takes the curve of one of the four size
  classes, drawn by where it stands (so it never changes between builds) from the district's
  planting mix, among the classes whose curve reaches a crown as wide as the tree's.
- A tree does not grow past 25 m (`map.heightCapM`); a tree already taller keeps its height.
- Crown radius stays between 0.8 and 16 m, the limits the district build puts on today's crowns.
- Trees in the 300 m buffer outside the district line are treated as the district's.
- If the curves end short of the area asked for, the rest is made up by one ratio. This does
  not happen in the three districts.

Results `r14` used one ratio for every crown on a kind of land (`map.crowns` `scaled`).

The trunk growth behind the crowns drawn, in cm a year (the build log and `meta.json`,
`then.byClass[].trunkCmPerYear`):

| | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| Street trees: canopy in 2040 as a multiple of today's | 1.57 | 1.43 | 1.24 |
| Street trees: trunk growth that gives it | 0.72 | 0.68 | 0.41 |
| Park trees: canopy multiple | 1.45 | 1.35 | 1.40 |
| Park trees: trunk growth that gives it | 2.14 | 1.69 | 1.94 |
| House lots | 0.15 | narrowed × 0.95 | narrowed × 0.93 |

The street figures are a check on the measured change: NYC street trees grew 0.70 cm a year
between the 2005 and 2015 censuses (Mailloux et al. 2024), and two of the three districts come
out there with no fitting to that figure. The park figures are not growth rates. Park crowns
already overlap, so a great deal of growth is needed to cover new ground with discs, and the
measured gain in parks may include understory and edges the crown map does not hold.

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

| | Shade today | Today's trees alone, 2040 | All four switches, 2040 | In `r14` | Up to `r12` | Heat, all four | In `r14` | Up to `r12` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Bronx 2 | 33.4% | 40.4% | 42.4% | 41.1% | 35.6% | 1.8 °F cooler | 1.7 °F | 1.0 °F |
| Brooklyn 5 | 34.9% | 41.1% | 42.9% | 41.5% | 36.9% | 1.7 °F cooler | 1.5 °F | 0.7 °F |
| Queens 4 | 35.0% | 38.4% | 40.2% | 39.5% | 36.9% | 1.0 °F cooler | 0.9 °F | 0.5 °F |

Drawn tree by tree, the same canopy shades more sidewalk than it did with one ratio (`r14`):
the small trees that grow most are street trees between larger ones.

Shade and heat are still the stand-in engines (geometric shade, synthetic heat), so these are
figures to judge the tool by, not findings.

In the app: with new trees on the map, today's trees are drawn at their simulated 2040 size
(hover gives both sizes); "Hold to see today" shows them as they are. The tree cover bar has
three parts (today, today's trees by 2040, with the new trees). Shade says what today's trees
alone come to. The opening panel, with no switch on, says what today's trees come to by 2040.

## What it leaves out

- **Where the new canopy really is.** On the map all of the change is drawn on the trees that
  stand today. Canopy lost is not drawn as trees removed: every tree on that land is narrowed.
  District totals agree with the model; a single block may not.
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
- **Today's trees are aged only on the map.** The canopy figures come from measured canopy
  change. The growth curves decide how a kind of land's gain is shared among its trees, with a
  size class drawn for each tree because species are not on record.

## Beside the figure: what published rates would give

The review found that growth and death rates published for city trees give a different answer
from the measured change, so the tool shows both. The district build grows every tree standing
today in the district by the published rates (`baseline_map.published_factors`, settings in
`config/baseline.json` `published`): trunk 0.7 cm a year through the same curves; 1, 2 or 3
trees in 100 dying each year; a dead tree on land the City manages replaced the next year by a
young tree, and not replaced elsewhere. Which trees die is drawn by where each stands, so the
figures do not change between builds. It is a comparison only: no result uses it.

| Today's trees in 2040 | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---:|---:|---:|
| The model (in use) | 13.2% | 22.6% | 16.8% |
| Published rates, 1 in 100 dies a year | 12.7% | 22.0% | 18.7% |
| Published rates, 2 in 100 die a year | 10.9% | 18.9% | 16.0% |
| Published rates, 3 in 100 die a year | 9.4% | 16.1% | 13.7% |
| Today | 10.0% | 18.6% | 15.3% |

The multiples are kept in the district's `meta.json` (`then.published`); `summary.json` carries
them as tree cover (`baseline.published.cases`), and Detailed outcomes gives the range in a
sentence after the figure for today's trees. Studies of standing street trees in other
Northeast cities find 2% to 4% dying a year; none exists for New York, where NYC Parks' removal
counts come to 1.3% to 2.0%.

## Decisions for the owner

Put to the owner on a review page on Dec 22, 2026.

1. **How the measured change is carried to 2040.** Decided Dec 22, 2026: `trend`, the same
   share lost and the same area gained every year.
2. **Whether new planting is left out of the gain.** Decided Dec 22, 2026: left out. Today's
   trees means only the trees standing today; every new tree comes from a switch. Since `r15`
   the share left out is measured for each kind of land in each district (decision 4).
3. **Whether to switch it on before shade and heat can follow.** Decided Dec 22, 2026: switch
   it on, and compute every outcome from the full canopy of 2040, by simulation for now. That is
   the map described above.

4. **Measured change, or published growth rates.** Decided Dec 22, 2026, after a review of the
   literature the owner asked for: keep the measured change, with three corrections, built in
   results `r15`. Take new trees out by the share measured per district and kind of land; draw
   the 2040 map tree by tree along the published growth curves; show beside the figure what
   published rates would give, with the cautions.

The review, in short (figures and every source are on the methodology page, section "Today's
trees in 2040"):

- The City's Urban Forest Plan projects existing canopy from the same two surveys, by property
  type (its endnote 6), and finds 30% in 2055 or later. Carried forward citywide, this model's
  rule gives about 27% in 2040, the same pace. Other cities do the same. Tree-by-tree models
  (i-Tree Forecast) are used for planted trees; Toronto's run of one on its standing trees
  projected a decline while the city measured growth.
- Published death rates for standing street trees are 2% to 4% a year (Philadelphia 3.7%,
  Boston 3.1%); none exists for New York. NYC Parks' removal counts imply 1.3% to 2.0%.
- Split by patch, the change map shows whole patches of canopy were lost at 0.8% to 1.2% a
  year, and the trees standing in 2017 came to 1.12, 1.07 and 1.03 times their canopy by 2021.
- Cautions that go with the measured change: two May surveys, only the net change is firm, and
  Tropical Storm Isaias and the MillionTreesNYC plantings fall in the four years.

## Running it

```bash
uv run canopy baseline [--district 202] [--markdown]     # the tables on this page; stores nothing
uv run python scripts/baseline_inputs.py --package package   # re-measure from the data package (needs scipy, a project dependency since r15)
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
