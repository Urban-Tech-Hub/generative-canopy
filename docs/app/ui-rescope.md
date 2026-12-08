# Interface re-scope: one simple screen

As of Dec 8, 2026. This note records a review of the landing page and the prototype tool against
the Product Brief (D4), the choices made in that review, and what changed in this repository. The
Brief, the pipeline deck and the work plan carry the same choices as proposed edits.

## What the review found

- **The prototype had fallen behind the Brief.** It had seven priority sliders running 0 to 100, a
  free canopy target, a "Place trees" button that started a run, a 9 AM to 7 PM day and heat on a
  relative scale.
- **The Brief asked for more than a community board needs on one screen.** Read literally, it puts
  five sliders, named presets, three planting levels, a change map, A/B comparison, heat-stress
  bands, three labels on every heat view and a ten-row table on the main screen.
- **The landing page's mock-up was the right size**: a map, a short panel of choices and a legend.

## What was decided

| Topic | Product Brief | Decided Dec 8 |
|---|---|---|
| Priorities | Five sliders (the five priority components), three positions each, plus named presets | **Three sliders**, three positions each (off, on, counted double): Homes; Schools and care; Bus stops and busy sidewalks. The five components stay inside the method and in About the data. No presets on screen |
| Planting level | Three: modest, ambitious, full build-out. The first two were shares still to be set | **Two, both rules**: plant down the list until the district reaches the citywide goal of 30% canopy, or full build-out (every plantable site). No share or tree count is invented |
| Canopy strategy | Decides which land gets trees first; full build-out is every site the strategy allows | **An order of land.** A strategy plants its own land first, then the rest, so every strategy can reach the goal. Strategies differ in who has to plant on the way there |
| Main view | Today against planted, with the change map as the default; A/B comparison of two strategies | **Today / Planted / Change**, opening on Planted. No A/B view |
| Numbers on screen | Not specified | **One headline per step.** Everything else is in About the data |
| Heat | Heat-stress bands, a four-part label on every heat view, Simulated or Estimated tags | **A map of where it gets cooler and one sentence**, with a one-line statement of what it assumes. Bands, the UTCI label and the Simulated or Estimated note are in About the data |
| Who would plant | Ten land types, each with who controls it, who would plant and plan actions | **Six groups on the map and one sentence.** The ten-row table is in About the data |

Unchanged from the Brief: no one places or moves trees by hand; every setting is worked out ahead
of time and stored; nothing is computed when a control moves; every result states that trees are at
mature size and assumed to survive, in today's climate and buildings, and that it is not a
forecast; shade covers 8 AM to 5 PM; individual homeowners are never named.

## What this does to the numbers

| | Brief | Now |
|---|---|---|
| Settings a board can reach, per district | 4 × 3 × 243 = 2,916 | 4 × 2 × 27 = **216** |
| All three districts | 8,748 | **648** |
| Named configurations with simulated heat, per district | 48 (4 strategies × 4 presets × 3 levels) | **32** proposed (4 strategies × 4 priority settings × 2 levels) |
| One full heat build (named configurations plus baseline, 1,480 tokens each) | about 72,500 tokens | about **48,800** tokens |

Two consequences to confirm:

- **At full build-out the priorities change very little**, because every plantable site gets a
  tree whatever the sliders say. The same holds across strategies, which now reach nearly the same
  full build-out (spacing and per-lot caps make it differ by a few tenths of a percent with the
  order). Full build-out may need one simulated run per district, not sixteen.
- **A strategy that orders all land always reaches the goal where the district can.** In the
  synthetic data all three districts can: full build-out is about 34% in Bronx CD2, 36% in Brooklyn
  CD5 and 31% in Queens CD4. Where full build-out falls short of 30%, the goal level plants every
  site and the tool says it falls short.

## What changed in this repository

**Landing page** (`site/index.html`, `site/assets/`, `scripts/build_renderings.py`)

- Step 01: "canopy strategy", the two-step planting level, three priority sliders, the Today /
  Planted / Change switch, a sun control that runs 8 AM to 5 PM.
- Step 02: three priorities, with pins and legend numbered 1 to 3.
- Step 03: shade from 8 a.m. to 5 p.m., crediting the BDAR lab at the Technion for shade analysis on
  streets and sidewalks.
- Step 04: one map of where it gets cooler and an example of the sentence the tool will show.
  "Relative scale", "10-meter grid" and "1 to 6 p.m." are gone.
- Step 05: the six groups.
- Limits: "Does not predict temperatures" is now "Does not forecast a day's temperature".

**Configuration** (`config/app.json`, schema 3, results `r3`)

- `priorities` (the three sliders, each gathering some of `priorityComponents`), `plantingLevels`
  (`goal`, `full`), `strategies[].landOrder`, `whoGroups` (six, gathering the ten `whoPlants` land
  types), `heatDisplay`, `shadeIndices`, `assumptions`, `delivery`.
- Hours are 8 to 17. The heat window is 1 to 5 p.m., a placeholder until the Infrared.city time
  period is set.

**Pipeline** (`pipeline/`)

- A setting is district, strategy, level and three slider positions; nothing is rounded.
- `select.py` ranks sites by the strategy's land order, then by score, and stops at the goal or at
  the end of the list. The goal level is always the top of the full build-out list.
- `summary.json` reports canopy against the goal, shade near each priority, felt heat in degrees
  with heat-stress bands and whether it is simulated or estimated, the ten land types and the six
  groups.
- `canopy precompute` builds the named configurations; `canopy prebuild` builds every other
  setting. `canopy serve` only serves stored files unless started with `--on-demand`, which is for
  development.

**App** (`app/`)

- The right-hand panel has district, canopy strategy, planting level and three sliders. Every
  control applies at once; there is no button and no progress display.
- The left-hand side has the title card with trees and canopy, and one headline for the step on
  screen with the assumptions line under it.
- About the data holds the detail: shade near each priority, the Technion credit and its limit,
  the UTCI label, bands, Simulated or Estimated, and the ten-row table of who would plant.
- Removed: the canopy target slider, "Place trees", the run status, the shade chart, the tables in
  the results panel, the 3D / Plan switch, the play button and the afternoon-average checkbox.

**Data build** (`scripts/build_app_data.py`)

- Priority components are read from tax lots and place layers: residents at home (the district's
  top quarter of lots by residential units), hard-to-cool housing (a labeled proxy: building
  classes A, B and C built before 1970), public housing, sensitive uses and time exposed. All are
  approximate or synthetic; see [datasets.md](datasets.md).

## Still open

1. **The public stack still defines the route that computes a setting on request**
   ([known-issues.md](known-issues.md), issue 1). With 216 settings per district it is not needed.
   The app does not call it, and the API now refuses it while `delivery.onDemand` is off in
   `config/app.json`. Taking the route and its pipeline out of `infra/app/template.yaml` is a
   decision for the project lead.
2. **Technion's Shade Index and Shade Availability Index are not connected.** The shade headline
   is the tool's own figure, the share of sidewalk in shade, and About the data says so. No engine
   reads the lab's street tables yet ([technion-integration.md](technion-integration.md)).
3. **The browser does not draw new-crown shadows yet**, and shade is drawn on sidewalks only.
4. **Degrees are on a made-up scale.** The stand-in heat engine's values are spread over 24 to
   46 °C so the interface can be judged. Real values arrive with Infrared.city results.
5. **Names are placeholders**: the four strategies, their land orders and score weights, and the
   wording of the three sliders and their positions.
6. **How the three sliders gather the five components** is a first proposal: Homes gathers
   residents at home, hard-to-cool housing and public housing; Schools and care is sensitive uses;
   Bus stops and busy sidewalks is time exposed.
7. **A summary by block or neighborhood** (the Brief's "unit of summary") is not built.
8. **Which named configurations are simulated** (32 per district proposed above) is for the heat
   budget to settle.
