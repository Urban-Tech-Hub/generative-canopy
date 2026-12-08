# Heat: simulated runs and estimates for slider settings

As of Dec 5, 2026. This note records the heat-layer decisions made in the Dec 5 working session,
the cost figures behind them, and the test the estimates must pass before they reach the public
tool. The Product Brief (D4) carries the same changes as suggestions.

## Decisions

| Decision | Source |
|---|---|
| Heat engine: Infrared.city **standard UTCI** | Product Brief |
| Pro license: 30,000 tokens a month, unused tokens kept to the end of the paid year; USD 5,000 quote | Product Brief |
| No user action ever starts an Infrared.city run. Every run is a batch submitted by the team | Dec 5 session |
| Priority settings are sliders with exactly 3 positions | Dec 5 session |
| Heat for slider settings between simulated configurations comes from a small model trained on our stored Infrared.city results, used for this tool only | Infrared.city agreed in writing, Dec 4 (Brief, Questions for Infrared.city) |
| Every result, simulated or estimated, is computed ahead of time; the public tool only displays stored results | Product Brief, unchanged |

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

**One full build** is the Brief's 48 configurations per district plus the baseline: 49 × 1,480 ≈
**72,500 tokens**. The Brief's production share (160,000) then covers about two builds, not two and
a half. Proposed Dec 8 ([ui-rescope.md](ui-rescope.md)): 32 named configurations per district (4
strategies × 4 priority settings × 2 levels) plus the baseline, 33 × 1,480 ≈ **48,800 tokens** per
full build. **One round of held-out checks** for the model is 10 runs per district at random slider
settings: about **15,000 tokens**.

## How settings between simulated configurations get heat

The 48 simulated configurations per district are the model's training data; no separate training
runs are needed. For any other slider setting, the model predicts the change in UTCI cell by cell
from three inputs:

- the shade gained over the afternoon heat window, from the same fast shade path the sliders use
  (1 to 6 PM when this was written; now 1 to 5 PM, a placeholder until the Infrared.city time
  period is set);
- the surface type under the cell;
- how much open sky the cell sees.

Cells with no new trees nearby keep Infrared.city's simulated baseline exactly. Named
configurations show their simulated result, not an estimate.

Keep the model this simple: it is easy to test and easy to explain ("each hour of new shade on
pavement lowers felt temperature by about X °C"). It is the "translation of shade into degrees of
felt temperature" the Brief already describes.

### Why it should hold

Infrared.city describes standard UTCI as "sun, shade and the heat of walls and pavements, with the
wind of the weather file." As far as that description goes, wind and air temperature are uniform
across the map, so a tree's effect is local and works mostly through shade: the easy case for a
model. Most of each map is simulated output; only cells near new trees are adjusted.

### What we can and cannot be confident about

| Result | Confidence | Why |
|---|---|---|
| Heat where trees are added | Expected to be good | The effect there is several degrees on a July afternoon; a model error of a fraction of a degree does not change the story |
| Near priority places | Probably good | Averages over many cells; effects are smaller than under the trees |
| District-wide averages | Weaker | Two strategies may differ by a few tenths of a degree, close to the model's error |
| Infrared.city's own accuracy | The larger uncertainty | It calls its output "screening-grade"; the Jan 29 cross-check with Technion and Tree Folio NYC tests it |

The current surrogate in `pipeline/src/canopy_pipeline/heat/surrogate.py` (r² 0.98) is trained on
the synthetic stand-in, which is built from the same inputs. That number says nothing about real
accuracy.

### Acceptance test

Run before slider settings show heat in public, and again after any rebuild:

1. Hold back 10 runs per district at random slider settings (about 15,000 tokens a round).
2. Compare the model with Infrared.city on those runs. Pass if:
   - the change in UTCI near priority places is within ±0.5 °C;
   - at least 90 % of map cells are within ±1 °C;
   - no reachable setting changes the order of strategies by heat.
3. If it fails: sliders still move placement, canopy and shade; the heat layer shows the nearest
   simulated configuration, labeled as such. The tool works either way.

The held-out runs are also exact results for their own settings, so none of the spend is wasted.

## How estimates are shown

Since Dec 8 ([ui-rescope.md](ui-rescope.md)) the heat step shows a map of where it gets cooler and
one sentence. The detail below is in About the data.

- On screen: the change in felt heat, rounded to what the acceptance test supports ("about 2 °C
  cooler", never "1.83 °C"). A change smaller than the measured error reads "about the same," with
  no number.
- In About the data: the UTCI label, the heat-stress bands (moderate 26–32 °C, strong 32–38 °C,
  very strong 38–46 °C), and whether the setting is "Simulated" or "Estimated from simulated runs."
  Error figures go on the methods page.

## How many settings there are

With the Brief's five priority components at 3 positions, boards can reach 3⁵ = 243 priority
settings per strategy and planting level: 4 × 3 × 243 = 2,916 per district, 8,748 in all. Placement,
shade and the heat estimate for all of them can be computed ahead in hours and stored for a few
tens of GB. Five positions were considered and dropped: 3,125 per strategy and level, about 112,500 in all, is
still estimable but no longer worth storing in full.

Since Dec 8 ([ui-rescope.md](ui-rescope.md)) boards see three sliders, not five, and two planting
levels, not three: 4 × 2 × 3³ = **216 settings per district**, 648 in all. All of them are built
ahead and stored (`uv run canopy precompute`, then `uv run canopy prebuild`).

## Changes needed in this repository

Updated Dec 8 for the re-scope ([ui-rescope.md](ui-rescope.md)).

- [x] Priority sliders: 3 positions each (Off, On, ×2), not 0–100 in steps of 5. There are three
  sliders, not five.
- [x] Priority types: four components (residents at home, public housing, sensitive uses, time
  exposed; the Brief's hard-to-cool housing was removed Dec 8, no authority defines it) are in
  `config/app.json → priorityComponents`, read from place layers and tax lots. The three sliders
  gather them: Homes; Schools and care; Bus stops and busy sidewalks. Playgrounds and shopping streets are shown as overlays only.
- [x] Canopy target: replaced by 2 planting levels, both rules: to the 30% citywide goal, or full
  build-out. Not the Brief's 3 (modest, ambitious, full build-out).
- [ ] Infrared.city through their Python SDK, from operator-run batches only; the budget guard
  counts tokens per tile (10 for standard UTCI), not calls; `preview_area` before every batch.
- [ ] Heat model: shade gained × surface type × open sky, trained on the simulated configurations;
  the held-out test above as a precompute step that writes its results to the methods page.
- [x] Prebuild every reachable setting and serve them as static files (`canopy prebuild`; the
  public app only reads stored files). The on-demand route is out of the AWS stack (Dec 8), and
  `deploy_app.sh results` runs `precompute` and `prebuild`.
- [x] UI, as re-scoped: the Heat view shows a map of where it gets cooler and one sentence, with
  "about the same" below the measured error. Heat-stress bands, the UTCI label and Simulated or
  Estimated are in About the data, not on every heat view. Degrees are on a made-up scale until
  Infrared.city results are in.
- [ ] Shade from Technion's street tables and curves ([technion-integration.md](technion-integration.md)):
  a new shade engine keyed by their street `oid`, and SAI reported on their 8 AM to 5 PM window.

## History

The Nov 3 architecture note for Infrared.city planned about 30 runs (3 baselines plus 27 presets)
with no API use. That predates the Pro license, which the Brief now budgets at 360,000 tokens.
