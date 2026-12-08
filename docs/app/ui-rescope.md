# Interface re-scope: three strategies, one screen

As of Dec 8, 2026. This note records a review of the landing page and the prototype tool against
the Product Brief (D4), the design the project owner locked that day, and what changed in this
repository. The Brief, the pipeline deck and the work plan carry the same design as proposed
edits.

The first decision of the day was four canopy strategies × two planting levels (to the 30% goal,
or full build-out) × three sliders: 216 settings per district. The same day the owner replaced it
with the locked design below. Planting levels and the four earlier strategies are gone.

## What the review found

- **The prototype had fallen behind the Brief.** It had seven priority sliders running 0 to 100, a
  free canopy target, a "Place trees" button that started a run, a 9 AM to 7 PM day and heat on a
  relative scale.
- **The Brief asked for more than a community board needs on one screen.** Read literally, it puts
  five sliders, named presets, three planting levels, a change map, A/B comparison, heat-stress
  bands, three labels on every heat view and a ten-row table on the main screen.
- **The landing page's mock-up was the right size**: a map, a short panel of choices and a legend.

## What was decided

| Topic | Product Brief | Locked Dec 8 |
|---|---|---|
| Canopy strategy | Decides which land gets trees first; three planting levels (modest, ambitious, full build-out) set how far it goes | **Three strategies, each including the one before it.** Street trees: a tree in every plantable street-tree site (NYC Parks acts). Streets and public land: then every plantable site on parks, public housing campuses, public schools and other public land (Parks and other public agencies). To the 30% goal: then private land in priority order until district canopy reaches 30%, and stop (everyone, including private owners). No planting level |
| Priorities | Five sliders (the five priority components), three positions each, plus named presets | **Three sliders**, each Off, On or ×2: Homes; Schools and care; Bus stops and busy sidewalks. No presets on screen |
| Priorities, role | Move trees toward the places that count | **A lens on every strategy**: priority places are on the map, and every strategy reports shade near each priority. **A lever in the third strategy only**: the sliders decide which private sites get trees first. In the first two every site gets a tree, so the sliders are shown switched off with a one-line reason |
| Priority components | Five | **Four**, inside the method and in About the data: residents at home, public housing, sensitive uses, time exposed. Homes gathers residents at home and public housing. Hard-to-cool housing was removed: no authority or dataset defines it |
| Main view | Today against planted, with the change map as the default; A/B comparison of two strategies | **Today / Planted / Change**, opening on Planted. No A/B view |
| Numbers on screen | Not specified | **One headline per step.** Everything else is in About the data |
| Heat | Heat-stress bands, a four-part label on every heat view, Simulated or Estimated tags | **A map of where it gets cooler and one sentence**, with a one-line statement of what it assumes. Bands and the UTCI label are in About the data. Every setting is simulated, so there is no Simulated or Estimated tag |
| Who would plant | Ten land types, each with who controls it, who would plant and plan actions | **Six groups on the map and one sentence.** The ten-row table is in About the data |

Strategy 1 is the floor because street trees are what the city has already committed to plant.
Say "the city's street-tree planting commitment" or "NYC Parks' street-tree planting program". The
30% canopy goal (citywide, by 2040) is the Urban Forest Plan's. Strategies 1 and 2 plant all of
their land and are not capped at 30%. If strategy 2 already reaches 30%, strategy 3 adds nothing
and says so; if every site is planted and the district is still short, it says it falls short.

Trees are placed, and counted, only inside the district line.

Unchanged from the Brief: no one places or moves trees by hand; every setting is worked out ahead
of time and stored; nothing is computed when a control moves; every result states that trees are at
mature size and assumed to survive, in today's climate and buildings, and that it is not a
forecast; shade covers 8 AM to 5 PM; individual homeowners are never named.

## What this does to the numbers

| | Brief | Morning of Dec 8 | Locked |
|---|---|---|---|
| Settings a board can reach, per district | 4 × 3 × 243 = 2,916 | 4 × 2 × 27 = 216 | 1 + 1 + 27 = **29** |
| All three districts | 8,748 | 648 | **87** |
| Configurations with simulated heat, per district | 48 named, plus baseline; the rest estimated | 32 named, plus baseline; the rest estimated | **All 29**, plus baseline (proposed) |
| One full heat build (1,480 tokens a configuration) | about 72,500 tokens | about 48,800 tokens | about **44,400** tokens |

The ladder in the placeholder data (`canopy precompute`, results `r5`). These are not real figures:

| District | Street trees | Streets and public land | To the 30% goal | Every site |
|---|---|---|---|---|
| Bronx CD2 | 3,910 trees, 15.2% | 11,141 trees, 29.8% | 11,245 trees, 30.0% (104 private) | 34.5% |
| Brooklyn CD5 | 14,067 trees, 25.7% | 19,271 trees, 29.8% | 19,445 trees, 30.0% (174 private) | 36.1% |
| Queens CD4 | 8,281 trees, 24.8% | 9,028 trees, 26.1% | 11,910 trees, 30.0% (2,882 private) | 30.7% |

Keeping trees inside the district line cut tree counts by 24% (Bronx CD2), 24% (Brooklyn CD5) and
36% (Queens CD4) against the earlier build. Canopy barely moved, because only canopy inside the
district ever counted.

## What changed in this repository

**Landing page** (`site/index.html`, `site/assets/`, `scripts/build_renderings.py`)

- Step 01: the three strategies, three priority sliders with a note that they apply to the third
  strategy, the Today / Planted / Change switch, a sun control that runs 8 AM to 5 PM. The mock-up's
  example figures match the placeholder result for Bronx CD2.
- Step 02: three priorities as a lens on every strategy and a lever in the third, with pins and
  legend numbered 1 to 3.
- Step 03: shade from 8 a.m. to 5 p.m., crediting the BDAR lab at the Technion for shade analysis on
  streets and sidewalks.
- Step 04: one map of where it gets cooler and an example of the sentence the tool will show.
- Step 05: the six groups, and the three strategies by who would act.

**Configuration** (`config/app.json`, schema 4, results `r5`)

- `strategies` (three, each with `land`, `stop` and `prioritiesApply`), `landTiers` (street, public,
  private, the fixed order every strategy plants in), `priorities` (the three sliders, each
  gathering some of `priorityComponents`), `whoGroups`, `heatDisplay`, `shadeIndices`,
  `assumptions`, `delivery`. `plantingLevels` and `landOrder` are gone.
- Hours are 8 to 17. The heat window is 1 to 5 p.m., a placeholder until the Infrared.city time
  period is set.

**Pipeline** (`pipeline/`)

- A setting is district, strategy (`streets`, `public` or `goal`) and three slider positions. The
  sliders apply only to `goal`; for the others they are set to Off before hashing, so each has one
  setting per district.
- `select.py` plants street sites, then public land, then private land. Street and public sites are
  ranked with fixed weights, so the trees of each strategy include those of the one before. Private
  sites are ranked with the sliders; with every slider Off, by new shade and heat alone. Only sites
  inside the district line are eligible.
- `summary.json` reports canopy against the goal, the ladder of all three strategies, shade near
  each priority, felt heat in degrees with heat-stress bands, the ten land types and the six groups.
  Shade and heat figures cover the district only. Heat `basis` is always `simulated`.
- `canopy precompute` builds all 29 settings per district; `canopy prebuild` only fills gaps. The
  heat surrogate and `canopy train` are gone.

**App** (`app/`): being brought in line on Dec 8. The panel has the district, the three strategies
and three sliders, shown switched off with a one-line reason outside the third strategy. Every
control applies at once; there is no button and no progress display. About the data holds the
detail: shade near each priority, the Technion credit and its limit, the UTCI label, bands, how
much room is left beyond 30%, and the ten-row table of who would plant.

**Data build** (`scripts/build_app_data.py`)

- Four priority components are read from tax lots and place layers. All are approximate or
  synthetic; see [datasets.md](datasets.md).
- Each district's `meta.json` records the candidates inside the district and the ladder.

**Stack** (`infra/app/`): no public compute route. The stack serves stored files only
([known-issues.md](known-issues.md), issue 1).

## Still open

1. **The citation for the street-tree commitment.** It must not be attributed to the Urban Forest
   Plan until verified ([WAITING-ON-YOU.md](WAITING-ON-YOU.md)).
2. **Real planting-space and priority-place data.** The four components and the candidate sites run
   on stand-in data.
3. **In placeholder data the third strategy adds little** in Bronx CD2 and Brooklyn CD5 (fewer than
   200 private trees), because public land nearly reaches 30% there. Real data may change that.
4. **Names** of the strategies and sliders are working names.
5. **The heat budget** for simulating all 30 configurations per district (about 44,400 tokens a
   build) is still to be settled.
6. **Technion's Shade Index and Shade Availability Index are not connected.** The shade headline
   is the tool's own figure, the share of sidewalk in shade. No engine reads the lab's street tables
   yet ([technion-integration.md](technion-integration.md)).
7. **The browser does not draw new-crown shadows yet**, and shade is drawn on sidewalks only.
8. **Degrees are on a made-up scale.** The stand-in heat engine's values are spread over 24 to
   46 °C so the interface can be judged. Real values arrive with Infrared.city results.
9. **A summary by block or neighborhood** (the Brief's "unit of summary") is not built.
10. **The four earlier strategies and the DASL students' final material** are set aside for now,
    to revisit when the material arrives.
