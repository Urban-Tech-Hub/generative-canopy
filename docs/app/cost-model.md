# What the new trees would cost, and who would pay

As of Dec 22, 2026. A first version, and it is **on**: config `cost.model` is `cost-2040-v1` since
results `r16`. Before that the tool said nothing about cost.

Code: `pipeline/src/canopy_pipeline/cost.py`. Prices and their sources: `config/costs.json`. The
account for readers of the tool, with every source, is the methodology page
(`app/public/methodology.html`, section "What it would cost"). This page is the technical note
beside it.

- [Decisions](#decisions)
- [The model](#the-model)
- [Prices and where they come from](#prices-and-where-they-come-from)
- [Results](#results)
- [How it is wired](#how-it-is-wired)
- [What it does not do](#what-it-does-not-do)
- [What would improve it](#what-would-improve-it)

## Decisions

The owner asked for the panel on Dec 22, 2026, was shown six decisions with a recommended option
for each, and said to build it without changing any. Each is a setting, so it can be changed
without touching code.

| Decision | As built | Where it is set |
|---|---|---|
| Where the cost appears | A sixth topic of its own, "What it would cost" | `app/src/panels/Results.tsx` |
| What it covers | Planting, replacing trees that die, and care, through 2040 | `config/costs.json` `scope` |
| Which dollars | Those of the year spent, 2025 prices rising 3% a year | `escalation.ratePerYear` (`0` gives today's dollars) |
| A tree on private land | Planted by a crew, the same size of tree as everywhere else | `planting.kinds.private` |
| Paved ground, where evidence is missing | Shown, with a wide stand-in range marked as a placeholder | `pavement` |
| One number or a range | A rounded low-to-high range; the middle only in Detailed outcomes | `Results.tsx`, `DetailPanel.tsx` |

## The model

The growth model ([growth-model.md](growth-model.md)) already fixes, for every site, the year its
tree is planted, the chance a tree dies in each year of its life, and that a dead tree is replaced
the following year. The cost model walks the same history year by year (`site_schedule`) and counts,
for each calendar year from the planting year to 2040:

- first plantings (the share of such sites that get a tree; 85% for yards);
- replacement plantings that are paid for;
- replacement plantings the planting contractor owes, because the tree that died was in its first
  two years (public land only);
- living trees past the years the planting contract covers, which need paid care.

Then, for a site of land type `c` planted in year `y`:

```
cost = first × price[kind of c] × rise(y)
     + first × pavement × rise(y)                        if the site is paved
     + Σ t  paid replacements[t] × price[kind of c] × rise(t)
     + Σ t  trees needing care[t] × care[public or private] × rise(t)
rise(t) = (1 + ratePerYear) ^ (t − baseYear)
```

Every price has a low, a middle and a high value; the three are carried through separately, so the
low total uses every low price and the high total every high price. A paid and an owed replacement
together add up to the growth model's `expectedReplantings` (tested).

Costs are summed by the ten land types of `config/app.json` `whoPlants` (which also carry who would
pay) and by the six groups of the map.

## Prices and where they come from

All in 2025 dollars. `config/costs.json` holds the full basis of each.

| Price | Low | Middle | High | Standing |
|---|---|---|---|---|
| Planting at the curb | $2,800 | $3,110 | $3,700 | NYC Parks' own figures (testimony, March 2025; Tree Fund form, 2023) |
| Planting on public grounds | $1,400 | $1,800 | $3,110 | Indirect: 44% and 58% of the street price, from one 2013 to 2014 program budget |
| Planting on private land | $1,500 | $1,750 | $2,000 | Reported: one arborist firm's prices (Crain's, 2024) |
| Opening paved ground, per tree | $750 | $2,500 | $12,500 | A stand-in. No New York source; the middle has no source at all |
| Care of a public tree, a year | $15 | $25 | $40 | Parks' pruning budget; USFS Northeast guide (2007) |
| Care of a private tree, a year | $10 | $30 | $60 | USFS Northeast guide (2007) |

Sources that could not be opened, and so are not relied on: the Staten Island Advance article of
April 2022 on the $3,500 price, and The City's April 2026 report on the Urban Forest Plan. Two
figures were seen only as search results and are marked so on the methodology page: the fiscal 2025
pruning budget and tree count, and the two ends of the pavement range.

## Results

Results `r16`, every switch on. The four money columns after "Middle" are parts of the middle
figure. Placements are synthetic, so these show the size of the numbers.

| District | New trees | On paved ground | Cost, low to high | Middle | Planting | Opening pavement | Replacing | Care | On public budgets |
|---|---|---|---|---|---|---|---|---|---|
| Bronx 2 | 15,099 | 10,252 | $48 to 220 million | $80 million | $33 million | $30 million | $12 million | $4.2 million | 59% |
| Brooklyn 5 | 32,788 | 13,289 | $100 to 340 million | $150 million | $71 million | $39 million | $29 million | $10 million | 34% |
| Queens 4 | 10,689 | 4,735 | $34 to 120 million | $51 million | $24 million | $14 million | $9.9 million | $3.4 million | 27% |

Each switch on its own:

| Switch alone | Bronx 2 | Brooklyn 5 | Queens 4 |
|---|---|---|---|
| Street trees | 805 trees, $3.4 to 4.7 million | 3,157 trees, $13 to 18 million | 1,517 trees, $6.4 to 8.8 million |
| Public land | 2,591 trees, $5.7 to 13 million | 4,683 trees, $10 to 23 million | 888 trees, $1.9 to 4.4 million |
| Backyards and businesses | 1,451 trees, $3.9 to 6 million | 11,659 trees, $29 to 45 million | 3,549 trees, $8.6 to 13 million |
| Paved ground | 10,252 trees, $35 to 200 million | 13,289 trees, $48 to 260 million | 4,735 trees, $17 to 91 million |

A site's cost does not depend on which other switches are on, so a combination costs what its
switches cost added together. The paved-ground switch carries most of the range: its high figure is
five to six times its low, against less than twice for street trees.

## How it is wired

- `config/app.json` `cost.model`: `off` or `cost-2040-v1`. The model needs `growth.model` on; with
  the fixed rule there are no planting years or deaths to price, and no cost is written.
- `run.py` `step_summarize` adds a `cost` block to `summary.json` when the model is on and the
  setting has trees: `total`, `parts` (planting, pavement, replacing, care), `byLand`, `byGroup`,
  `publicShare`, the counts of paid and owed replacements, and the settings used. Types:
  `app/src/lib/types.ts`.
- The app shows the range in the "What it would cost" topic with the split by who would pay, and
  the table by land type and by what the money is for in Detailed outcomes. On the map the topic
  colors new trees by the land they stand on, like "Who would plant". The figure is for the whole
  district; it is not worked out for the part of the map in view.
- The cost is not part of a setting's hash. Changing a price, the rate or the scope needs a new
  `resultsVersion` and a rebuild (`uv run python scripts/build_app_data.py --stats-only`, then
  `uv run canopy precompute`), and the figures on the methodology page and on this page updated.
- `pipeline/Dockerfile` copies `config/costs.json` next to the package.
- Tests: `pipeline/tests/test_cost.py`, `app/src/lib/format.test.ts`.

## What it does not do

- It is not a budget. It prices every tree of a setting; it knows nothing of what money exists.
- It does not count taking down dead trees, sidewalk repair, design or staff time on private land,
  or anything after 2040.
- It prices by kind of ground only: no difference between boroughs, species or bed size.
- The contractor's two-year guarantee is assumed on all public land, not only for NYC Parks.
- Yard trees: the growth model's yard survival comes from a study of giveaway trees (15% never
  planted), while the price is a crew's. The cost counts the 85% that go in the ground.
- In view: not worked out; the sites file carries no cost per tree.

## What would improve it

1. **A real price for opening paved ground**, per tree or per square foot, from NYC DEP's green
   infrastructure unit costs, the Trust for Public Land's schoolyard budgets or NYC Parks' own
   depaving work. This one number decides most of the range.
2. NYC Parks' price for a tree in a park or on other public grounds.
3. NYC Parks' per-tree pruning cost (asked for by Council members at the fiscal 2027 hearing).
4. What NYCHA and the School Construction Authority pay per tree today.
