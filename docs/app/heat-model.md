# Heat: simulated runs for every setting

As of Dec 8, 2026. This note records the heat-layer decisions made in the Dec 5 working session and
the cost figures behind them. The Product Brief (D4) carries the same changes as suggestions.

> **Update, Dec 8, 2026.** The locked design ([ui-rescope.md](ui-rescope.md)) leaves 29 settings
> per district, 87 in all. That is few enough to simulate every one, so the heat estimate for
> slider settings, its acceptance test and the Simulated or Estimated label are dropped (proposed,
> to settle with the heat budget). The surrogate model and `canopy train` are gone from the code,
> and every stored setting reports heat `basis` "simulated".
>
> **Update, later on Dec 8.** The prototype was rebuilt around four switches
> ([ui-rescope.md](ui-rescope.md)): 16 settings per district, one of them the district today. One
> full build is then the 15 settings with trees plus the baseline, 16 × 1,480 ≈ **23,680 tokens**,
> inside one month of the Pro license (30,000). With three switches it was 8 × 1,480 ≈ 11,840. The
> figures of 29 settings and 44,400 tokens below are the earlier design's.

## Decisions

| Decision | Source |
|---|---|
| Heat engine: Infrared.city **standard UTCI** | Product Brief |
| Pro license: 30,000 tokens a month, unused tokens kept to the end of the paid year; USD 5,000 quote | Product Brief |
| No user action ever starts an Infrared.city run. Every run is a batch submitted by the team | Dec 5 session |
| Priority settings are sliders with exactly 3 positions | Dec 5 session |
| ~~Heat for slider settings between simulated configurations comes from a small model trained on our stored Infrared.city results~~ Superseded Dec 8: every setting is simulated | Infrared.city agreed in writing, Dec 4; dropped Dec 8 ([ui-rescope.md](ui-rescope.md)) |
| Every result is computed ahead of time; the public tool only displays stored results | Product Brief, unchanged |

## What a run costs

From Infrared.city's [pricing page](https://infrared.city/pricing) (updated Nov 21, 2026) and
[SDK docs](https://infrared.city/docs/sdk/), read Dec 5:

- Standard UTCI costs **10 tokens per 512 m tile**; one tile is one billed job. The local-wind
  variant costs 50 tokens per tile.
- A job covers one time period: a date span with a daily hour range, from one hour to a season.
  It returns one UTCI map for that period, with 1 m cells. The SDK docs show one time period per
  request, so a second period is a second run.
- No result cache: a repeated run is billed again. The pipeline must hash every request.
- The SDK counts tiles and tokens for free before a run (`preview_area`), reads 128 m of
  geometry past each tile, and takes at most 100 tiles a run.

Tiles counted over the district boundaries in 512 m steps (`build/app-data` boundaries):

| District | Land area | Tiles | Range by grid start | Tokens per configuration |
|---|---|---|---|---|
| Bronx CD2 | 5.7 km² | 36 | 36–42 | 360 |
| Queens CD4 | 6.1 km² | 38 | 36–40 | 380 |
| Brooklyn CD5 | 14.4 km² | 74 | 74–80 | 740 |
| All three | 26.2 km² | 148 | 146–162 | **1,480** |

The Brief estimated about 1,300 tokens per configuration (125–130 tiles). The count above is from
the boundaries themselves; `preview_area` settles it once the key is live.

| Period | Tokens | Configurations across all three districts |
|---|---|---|
| One month | 30,000 | 20 |
| January to May | 150,000 | about 100 |
| License year | 360,000 | about 240 |

January to May assumes the license year starts January 1; tokens arrive monthly. Extra tokens on Pro
cost €0.02 each (the pricing page lists Pro at €6,000 a year; our quote is USD 5,000).

**One full build** under the locked design is all 29 settings per district plus the baseline:
30 × 1,480 ≈ **44,400 tokens**, proposed Dec 8 ([ui-rescope.md](ui-rescope.md)). The Brief's
production share (160,000) covers about three and a half builds. For comparison, the Brief's 48
configurations plus the baseline came to about 72,500 tokens a build. There is no model, so no
held-out runs are needed.

## How sure the heat figures are

| Result | Confidence | Why |
|---|---|---|
| Heat where trees are added | Expected to be good | The effect there is several degrees on a July afternoon |
| Near priority places | Probably good | Averages over many cells; effects are smaller than under the trees |
| District-wide averages | Weaker | Two strategies may differ by a few tenths of a degree |
| Infrared.city's own accuracy | The larger uncertainty | It calls its output "screening-grade"; the Jan 29 cross-check with Technion and Tree Folio NYC tests it |

## How heat is shown

Since Dec 8 ([ui-rescope.md](ui-rescope.md)) the heat step shows a map of where it gets cooler and
one sentence. The detail below is in About the data.

- On screen: the change in felt heat, rounded ("about 2 °C cooler", never "1.83 °C"). A change
  smaller than `heatDisplay.aboutTheSameC` (0.5 °C, a placeholder) reads "about the same," with no
  number.
- In About the data: the UTCI label and the heat-stress bands (moderate 26–32 °C, strong
  32–38 °C, very strong 38–46 °C). Every setting is simulated, so there is no Simulated or
  Estimated label.

## How many settings there are

Under the locked design ([ui-rescope.md](ui-rescope.md)) a board picks one of three strategies.
The three sliders (3 positions each) apply only to the third, so there are 1 + 1 + 3³ = **29
settings per district**, 87 in all. All of them are built ahead, fully simulated and stored
(`uv run canopy precompute`; `uv run canopy prebuild` only fills gaps).

Earlier counts, for the record: the Brief's 4 strategies × 3 planting levels × 3⁵ = 2,916 per
district (8,748 in all), and the first Dec 8 proposal's 4 × 2 × 3³ = 216 (648 in all).

## Changes needed in this repository

Updated Dec 8 for the re-scope ([ui-rescope.md](ui-rescope.md)).

- [x] Priority sliders: 3 positions each (Off, On, ×2), not 0–100 in steps of 5. There are three
  sliders, not five.
- [x] Priority types: four components (residents at home, public housing, sensitive uses, time
  exposed; the Brief's hard-to-cool housing was removed Dec 8, no authority defines it) are in
  `config/app.json → priorityComponents`, read from place layers and tax lots. The three sliders
  gather them: Homes; Schools and care; Bus stops and busy sidewalks. Playgrounds and shopping streets are shown as overlays only.
- [x] Canopy target: replaced by three canopy strategies, each including the one before; the
  third stops at the 30% citywide goal. No planting levels.
- [ ] Infrared.city through their Python SDK, from operator-run batches only; the budget guard
  counts tokens per tile (10 for standard UTCI), not calls; `preview_area` before every batch.
- [x] No heat model: every setting is simulated. The surrogate and `canopy train` are removed
  (Dec 8).
- [x] Build every reachable setting ahead and serve them as static files (`canopy precompute`
  builds all 29 per district; `canopy prebuild` only fills gaps). The on-demand route is out of the
  AWS stack (Dec 8), and `deploy_app.sh results` runs both.
- [x] UI, as re-scoped: the Heat view shows a map of where it gets cooler and one sentence, with
  "about the same" below 0.5 °C. Heat-stress bands and the UTCI label are in About the data, not
  on every heat view. Degrees are on a made-up scale until
  Infrared.city results are in.
- [ ] Shade from Technion's street tables and curves ([technion-integration.md](technion-integration.md)):
  a new shade engine keyed by their street `oid`, and SAI reported on their 8 AM to 5 PM window.

## History

The Nov 3 architecture note for Infrared.city planned about 30 runs (3 baselines plus 27 presets)
with no API use. That predates the Pro license, which the Brief now budgets at 360,000 tokens.
