# Interface re-scope: three strategies, one screen

As of Dec 8, 2026. This note records a review of the landing page and the prototype tool against
the Product Brief (D4), the design the project owner locked that day, and what changed in this
repository. The Brief, the pipeline deck and the work plan carry the same design as proposed
edits.

The first decision of the day was four canopy strategies × two planting levels (to the 30% goal,
or full build-out) × three sliders: 216 settings per district. The same day the owner replaced it
with the locked design below. Planting levels and the four earlier strategies are gone.

## Update, later on Dec 8: four switches

After trying the prototype the owner asked for a rebuild, and then for a fourth switch. It was deployed
to staging that evening and the landing page was rewritten and published to match; the Brief, deck
and work plan still describe the design below. Everything from "What the review found" on is left as written.

| Topic | Locked earlier on Dec 8 | Now |
|---|---|---|
| Canopy strategy | Three strategies, each including the one before | **Four switches, any combination**: Street trees; Public land; Backyards and businesses; Paved ground. Each plants every plantable site of its kind. A board can see what private land or depaving adds on its own, or without the street program |
| Paved ground | Not in the tool | Parking lots and paved yards on any lot, public or private, opened up and planted. A lot site belongs to it when it stands on pavement at least 12 feet wide (land cover 2021, other impervious), so the first three switches plant open ground only. Who would plant still follows who controls the lot |
| The 30% goal | Where the third strategy stops | **A yardstick on every setting**: a bar with canopy today, this combination and all four together, and a mark at the citywide 30%. Nothing stops there, and the tool says so when even all four fall short |
| Priorities | Three sliders, Off, On or ×2, steering private sites in the third strategy | **No control.** The three priorities are the same for everyone. They set the sidewalks the Priorities step reports on (one headline: sidewalk in shade near priority places) and a small part of the where-to-start order |
| Where to start | Not in the tool | In the Priorities step, new trees are colored in four equal bands by one fixed score (new shade on sunny sidewalks, heat today, nearness to the priorities). The tool models no budget and no years, so this is an order, not a schedule |
| Settings | 29 per district, 87 in all | **16 per district, 48 in all** (2⁴; nothing switched on is the district today). Config schema 5, results `r7` |
| The buffer | Drawn like the district | The 300 m around the district is kept for the shade its buildings and trees cast inside, drawn pale under a wash, with a bolder district line. Nothing is planted or counted there |

How it places trees: one pass per district fixes where every tree would stand, over all four
kinds of land. A switch takes every tree of its kind from that pass, so a tree stands in the same
place whichever other switches are on and a combination is exactly its switches added together
(`pipeline/src/canopy_pipeline/select.py`).

Placeholder results (`canopy precompute`, results `r7`): new trees and points of canopy each
switch adds. The sites are stand-ins on a regular grid, so these are not real figures; only the
split between open and paved ground comes from real land cover.

| District | Today | Street trees | Public land | Backyards and businesses | Paved ground | All four |
|---|---|---|---|---|---|---|
| Bronx 2 | 10.0% | 3,921 (+5.2) | 1,840 (+3.9) | 908 (+1.6) | 7,205 (+14.5) | 34.5% |
| Brooklyn 5 | 18.6% | 14,076 (+7.1) | 3,437 (+2.7) | 5,202 (+3.3) | 7,052 (+4.7) | 36.0% |
| Queens 4 | 15.3% | 8,294 (+9.5) | 227 (+0.4) | 1,598 (+1.9) | 2,853 (+3.8) | 30.6% |

Still open, for the owner (rows 16 and 17 in [WAITING-ON-YOU.md](WAITING-ON-YOU.md)): a
neighborhood (NTA) view, and whether the time control stays.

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

Strategy 1 is the floor because street trees are what NYC Parks already plants block by block. Its
Neighborhood Tree Planting Program, begun in 2025, takes up every new street-tree planting
opportunity in a neighborhood, working through neighborhoods over nine years and starting where heat
vulnerability is highest (Urban Forest Plan, p. 70; PDF page 73). Say "NYC Parks' Neighborhood Tree
Planting Program". The plan describes that program and builds on it (action 9.3, p. 73). It does not
set it, gives no number of street trees to plant and states that it commits no funding (p. 50), so
nothing should say the plan sets a street-tree commitment. The 30% canopy goal (citywide, by 2040) is
the one the Urban Forest Plan sets out (p. 15). The plan has no goal for a community district, a
neighborhood or a borough. Strategies 1 and 2 plant all of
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

1. **The citation for the street-tree basis.** Checked against the Urban Forest Plan on Dec 8: the
   plan sets no street-tree commitment. The tool and the landing page now name NYC Parks'
   Neighborhood Tree Planting Program (plan p. 70). Whether Parks publishes a schedule or a tree
   count for the three districts is still to find ([WAITING-ON-YOU.md](WAITING-ON-YOU.md), row 10).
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

## Update, Dec 9: real planting sites

The stand-in sites are gone. Street trees are NYC Parks' empty street spaces; the other switches
plant sites placed on TNC's plantable ground and on wide paved ground at the proposed spacing
(scenario B). Results are `r8`; the r7 table above is out of date. All four switches: Bronx 2
17,120 trees, 10.0% → 24.5%; Brooklyn 5 36,465 trees, 18.6% → 30.1%; Queens 4 11,766 trees,
15.3% → 24.2%. Without paved ground: 14.2%, 25.1% and 19.9%. See the README, Planting sites.
In the Shade, Heat and Who would plant views every crown is now drawn as a see-through outline.

## Update, Dec 9: simplifying the views and the results panel

Decided by the owner in a design interview on Dec 9, and built the same day. The figures on the
cards only show a change in words ("3 in 10 → 4 in 10") when it is at least 5 points; smaller
rises read "4 in 10, a little more than today", so rounding never makes a jump.

| Question | Decision | Owner's note |
|---|---|---|
| Map views | Four tabs stay; each shows its best picture. The Today / Planted / Change switch goes. Priorities: where to start. Shade: sidewalks that gain shade. Heat: where it gets cooler. Who would plant: trees coloured by who acts | |
| Comparing with today | One "hold to see today" control | Make it clear the control must be held; say how it works on a phone |
| Shade and heat | Stay two views | Apples and oranges; hard to reconcile in space and time |
| Hour slider | Stays, in the Shade view only | |
| Who would plant | Its own map view, solid coloured crowns | |
| Results panel | A plain headline and outcome cards; the rest of today's panel moves to a "Detailed outcomes" panel that opens on demand | |
| What leads | Trees and tree cover against the 30% goal | |
| In view / Whole district | A chip that appears when zoomed in | |
| Figures | Plain counts ("1 in 3 sidewalks"), °F | |
| Where to start | Kept in the Priorities view | |
| First screen is for | Community board members | |

## Update, Dec 9 (later): after the owner tried it

The owner found the first build harder to read than before, and asked for these changes, all built:

- Choices on the left (district, switches), results on the right.
- The view tabs and the results are one panel: four topics, one open at a time, each with only its
  own figure, legend and controls. The tab bar and the bottom legend are gone; the hour slider sits
  in the Shade topic.
- Shade and Heat looked broken: their change-only maps were nearly empty (with street trees and
  public land in Bronx 2, about 3% of sidewalk gains shade). They now show the whole layer with the
  new trees, and mark the change on it: newly shaded sidewalk in its own color, and an outline on
  each heat cell that gets cooler.
- Who would plant colors the new trees only, not the land, and leads with who would plant the most
  (NYC Parks, NYCHA, schools and other public agencies, homeowners, institutions and businesses).
- Shares as a percent increase over today instead of "4 in 10".
- The goal and private-land line under the yardstick is gone.
- The plant-first ordering (where to start) is removed for now. The pipeline still computes it
  (`sites.start`); nothing shows it.

## Update, Dec 9 (evening): second round

- Shade and Heat: new trees green, today's trees gray, both see-through. The heat-cell outlines are
  gone. The Heat view now shows only where it gets cooler, in blue (the owner's choice: blue should
  mean "gets cooler"). Hold to see today shows today's felt-heat surface, cool blue to hot red, so
  the range of heat is still there for comparison.
- The hour slider is under a closed "Change the hour" in the Shade topic.
- A Whole district / In view switch at the top of the results replaces the map chip. In view
  covers the new trees (and who would plant them), shade at the hour and the heat change on all
  ground in view; Priority places stays a district figure and says so. Tree cover stays a district
  figure.
- Jump to: about a dozen places per district (neighborhoods with the least tree cover, with the
  Heat Vulnerability Index; subway stations by number of lines; DOT plazas; the largest parks),
  from `scripts/build_jump_to.py`.
- "Clear choices and start a new scenario" turns every switch off and shows the whole district.
- The district outline is a thin mid gray instead of near-black.

## Update, Dec 9 (night): an empty start

The tool opens with nothing chosen: a flat citywide map of the boroughs with the three pilot
districts to click, no switch on, no result layer, and no "Hold to see today". The results panel
says what to do (1. choose a district, 2. choose where to plant) and ticks each step; with a
district and no planting the map shows the district as it is and tree cover today. Clear choices
goes back to this start and is dimmed until something is chosen. Links that name a district still
open on it. `defaultStrategies` is now empty.

## Update, Dec 10: figures that agree with each other

A walkthrough of Bronx 2 with Street trees and Public land found the same measure shown with
different numbers, and a misleading owner headline. The owner approved these changes, all in the
app and `config/app.json`; no results were rebuilt.

| Found | Now |
|---|---|
| Who would plant led with "Schools and other public agencies: 64%", though 57 of about 2,400 trees are in schoolyards; NYC Parks was two rows (21% and 13%) | The group is "Other City and public agencies" (`whoGroups` → `schools_public`; land: City-owned sites, schools, state and federal sites). The bars have one row per planter, so NYC Parks reads 34% with "Streets and sidewalks 21%, parks 13%" under it. Still six groups; splitting schools out would need rebuilt results and was not done |
| The Shade topic gave the hour on the slider (36% → 39% at 4 PM), Detailed outcomes the afternoon (33% → 36%) | The Shade topic leads with the afternoon, 1 to 5 p.m., like Priority places and Heat. The hour's share sits beside the slider, under "The map shows 4:00 PM. Change the hour" |
| The Priority places figure (41% → 43%) was not in Detailed outcomes | A "Near any priority place" row, with a note that the three kinds overlap |
| "+7%" (a percent increase) beside tree cover in points (10% → 13%) | The two shares are the figure ("33% → 36%") and the change is in points ("3 points more than today"). This replaces the percent increase chosen on Dec 9 |
| Heat: "About 2 °F" in the topic and "−2.5 °F" in the table; "about the same" in the topic and "−0.9 °F" in the table | Whole °F everywhere, no decimals and no °C while the engine is a stand-in. A change under the cutoff reads "under 1 °F cooler" in both places |
| The heat legend ran to "11 °F cooler" beside averages of 1 to 2 °F | Labelled "(coolest spots)", with a line saying the scale is for single spots |
| Today's trees were green in Priority places and gray in the other topics | Gray in every topic once new trees are on the map; green while nothing is planted or today is held |
| A switch turned on before a district did nothing visible | Step 2 ticks and says what is chosen; the switches carry over to the district |
| Detailed outcomes said whether all four switches together reach the 30% goal | The sentence is removed until the owner confirms its wording. The table row and the yardstick still show the figure |
| "Generative Canopy" | "The Generative Canopy", as on the landing page (panel title and browser tab) |

Still open: whether the README's "The 30% finding" paragraph should be reworded. The landing page
legend still says "Schools and other public sites".

## Update, Dec 10 (later): the phone layout

On a phone the results sat below the map, the banner, "Hold to see today" and all the choices,
about 1,090 px down an 812 px screen, so the map and the results were never seen together; and the
data credit opened as a two-line box across the map. The owner approved this layout, for screens
up to 900 px wide (wider screens are unchanged):

- The map is pinned to the top 45% of the screen and does not scroll away.
- Under it a Choices | Results switch shows one panel at a time, which scrolls on its own. The
  Results tab carries the number of new trees ("Results 3,700 trees"), so a switch turned on in
  Choices is seen to have done something. The tool opens on Choices; a link to a planted district
  opens on Results; Clear choices goes back to Choices (`sheet` in the store, not in the URL).
- The banner sits along the top of the map and "Hold to see today" in its bottom right corner,
  as they float over the map on a wide screen.
- The data credit starts closed there; its "i" button opens it.
- The district and the citywide map are fitted clear of the banner and the zoom buttons.

The alternative, a full-screen map with a sheet dragged up from the bottom, was set aside: more
work, and dragging the sheet competes with panning the map.

