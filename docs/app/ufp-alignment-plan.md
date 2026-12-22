# Plan: bringing the tool in line with the Urban Forest Plan

As of Dec 10, 2026. Draft for the owner; nothing here is built or decided.

This plan follows two reviews of the prototype (results `r8`) against the NYC Urban Forest Plan
(April 2026): the first review of Dec 9 (a private report page, source in
`work/reports/ufp-alignment.html`), and a second, independent pass on Dec 10 that
re-checked the first against the code and data and commissioned research on tree growth and
survival. Plan page numbers are the plan's printed numbers.

- [What the second review changed](#what-the-second-review-changed)
- [All issues](#all-issues)
- [Growth, survival and existing canopy: the model](#growth-survival-and-existing-canopy-the-model)
- [Work plan](#work-plan)
- [Decisions for the owner](#decisions-for-the-owner)
- [Sources](#sources)

## What the second review changed

**Corrections to the first review**

| First review said | Second review found |
|---|---|
| Mature trees are shown "next to a 30% by 2040 mark" | The yardstick in the app reads "30% citywide goal". The date is in the Detailed outcomes panel (`DetailPanel.tsx:21`), the config label and the landing page. The mismatch is real but less prominent than stated |
| 8 actions "supported" | For 4.1, 6.1 and 6.2 the support is a tag in the who-would-plant table; nothing in the model serves them. Count them as "named", not "supported": 5 supported, 3 named |
| EJ and HVI gaps are "harmless inside three EJ districts" | Not checked. No EJ Area boundary is in the data (`ej-areas` is a candidate dataset). See issue 12 |
| The Bronx 2 lots are "the Hunts Point food markets" | Inferred from MapPLUTO owner (NYC Dept. of Small Business Services) and addresses (Halleck St., Food Center Dr.). Confirm before it goes in partner material |
| The plan's "90% of new canopy comes from existing trees" | The source (TNC, Growing Greener, 2026) says "as much as about 90%" of 2017–2021 gain was *adjacent to* existing canopy. It is an upper bound, not a measured growth share. The point stands; quote it as "most" |

**New findings**

1. **The street undercount is measurable, and large in Queens 4.** TNC's Practical Canopy 2026
   simulates new street trees where no tree space exists today: 175 in Bronx 2, 1,771 in Brooklyn 5,
   1,976 in Queens 4 (2.6, 25.3 and 29.4 acres of canopy). Only 1, 1 and 13 of them fall within
   15 ft of a Parks empty space, so they are almost all additional sites. The tool drops them. In
   Queens 4 they are about 1.9 points of canopy, more than the whole street switch today (+1.2).
2. **Depaving lands on play space.** Scenario B puts depaving sites on public schoolyards (415 in
   Bronx 2, 1,062 in Brooklyn 5, 468 in Queens 4) and on paved ground inside parks, probably courts
   and playgrounds (195, 845, 249). TNC and the plan leave ballfields out of plantable ground for the
   same reason (p. 43).
3. **Who would plant mislabels Bronx 2.** The City market lots fall in "Schools and other public
   sites", so 52% of Bronx 2's trees (8,950) are attributed to "schools and other public agencies".
4. **The 27 ft crown is not a mature size.** TNC took it as the average crown of today's street and
   park trees of all ages, and says its model "is not temporal". USDA's Queens growth curves reach
   27 ft at about 20 years for a typical large species and pass 40 ft by 40 years. So the tool
   overstates canopy in 2040 and understates it at maturity.
5. **The existing-canopy record needed for the preservation side already exists** by community
   district (TNC, Growing Greener supplements), and the 2017–2021 change rasters are in the package.
6. **The City's own heat model has the same gap.** OMB's climate budgeting model grows new street
   trees with no mortality (FY26 Technical Appendix B). A tool that models survival would be ahead
   of it, which is worth saying to MOCEJ.

## All issues

Severity: **A** could mislead a board; **B** understates or mislabels; **C** accuracy and polish.

| # | Issue | Sev. | Source | Fix (phase) |
|---|---|---|---|---|
| 1 | Only new planting is modelled; existing canopy neither grows nor is lost | A | Review 1 | Existing-canopy projection (4) and framing (5) |
| 2 | New trees drawn at a fixed 27 ft crown, all surviving, against a goal dated 2040 | A | Both | Growth and survival model (3), time horizons (5) |
| 3 | Street planting undercounted: no new tree beds, TNC's simulated street trees dropped | A | Both | Add new street space (2) |
| 4 | Bronx 2's result rests on depaving working market and industrial land | A | Review 1 | Split paved ground (2) |
| 5 | Depaving includes schoolyards and park courts and playgrounds | A | Review 2 | Split paved ground (2) |
| 6 | Every site of a kind is planted; private switch assumes every owner agrees | B | Review 1 | Wording (0); uptake range (5) |
| 7 | Who would plant: market lots labelled as schools and other public agencies | B | Review 2 | New land class (2) |
| 8 | Who would plant names no one for care after planting | B | Review 1 | Wording (0); survival by stewardship (3) |
| 9 | Plan-action tags: Parks tagged 2.1 (care); commercial "under zoning rules" (6.3 and 6.4 only examine them; industry is exempt) | C | Review 1 | Config text (0) |
| 10 | Landing page rewords action 9.2 | C | Review 1 | Site text (0) |
| 11 | "By 2040" beside mature-tree results in the detail panel, config and landing page | B | Both | Wording now (0); real 2040 figures (5) |
| 12 | Equity criteria: site score ignores EJ Areas and HVI; whether the districts are wholly EJ is unchecked | B | Both | Data check (1); lens (5) |
| 13 | One benefit (shade, heat), one tree size, no species | C | Review 1 | Size classes come with the growth model (3); stormwater and air stay out of scope, said so in About the data |
| 14 | 2021 canopy baseline is five years old; plantings since 2021 are invisible | C | Review 2 | Note now (0); rebuild when the next LiDAR canopy is published |
| 15 | Hunts Point lot identity and change-raster class codes are assumed | C | Review 2 | Data checks (1) |
| 16 | Outputs are not yet offered to the City work they match (8.3, 8.4, 9.3) | B | Review 1 | Owner outreach (6) |

Not issues: the 26 actions on governance, maintenance contracts, workforce and education are
outside what a planting simulation can model.

## Growth, survival and existing canopy: the model

*Update, Dec 21, 2026.* On Dec 15 the owner fixed the simulation at one year, 2040, with one heat
build; that replaces the two horizons below. A first model of sections 1 and 2 at that one year is
built, and on since results `r10`: [growth-model.md](growth-model.md). A first model of section 3 (today's trees)
was built on Dec 22, 2026 and is on since results `r14`, with shade and heat following through a simulated map of today's crowns: [todays-trees-model.md](todays-trees-model.md). It uses the
2017 to 2021 change measured from the data package, not TNC's published tables, and has no 2010 to 2017 alternative.
The owner settled decisions 1, 2 and 8 of this plan for that model on Dec 21, 2026: growth at the
observed 0.7 cm a year, planting spread over 2027 to 2034, and dead trees replaced the next year.

### What it must answer

For any combination of switches, three figures in place of today's one:

- canopy, shade and heat **in 2040**, the plan's date;
- the same **when the trees are grown** (40 years after planting);
- what happens to **today's trees** over the same period.

Each with a central value and a range, because the evidence supports a range and not a point.

### 1. Growth of a new tree

**Method.** USDA Forest Service Urban Tree Database equations for the Northeast region, whose
reference city is Queens (McPherson, van Doorn and Peper 2016). Chain three fitted equations per
species: years since planting → trunk diameter (DBH) → crown diameter and tree height. Age in
these equations is years after planting. NYC Parks plants at 2.5 to 3.5 inch caliper, larger than
the equations' year-0 tree, so start each curve where DBH is about 5 cm (an assumption; it adds 1 to
3 years).

**Size classes, not species.** The tool does not choose species. Use four classes built from the
Queens curves, following the method of the Million Trees LA projection (McPherson et al. 2011):

| Class | Built from | Crown at 10 / 14 / 20 / 40 years (ft, central) |
|---|---|---|
| Large, fast | Zelkova, pin oak | about 22 / 26 / 32 / 48 |
| Large, moderate | London plane, littleleaf linden | about 19 / 23 / 28 / 39 |
| Medium | Red maple, northern red oak | about 16 / 19 / 23 / 34 |
| Narrow or small | Ginkgo; cherry and crabapple to 25 years only | about 13 / 16 / 20 / 31 |

Figures are from the research agent's computation with the January 2020 coefficients; recompute
and store them in the pipeline. Honeylocust's early curve (27 ft in 8 years, from 24 trees) is
left out as implausible. Callery pear and Norway maple are left out because Parks no longer plants
them.

**Class mix by site.** Default: the mix of what Parks has planted recently in each district, read
from the packaged tree points (species and DBH). Yards and lots use the same mix until there is
better evidence. Overhead wires are not in the data; say so.

**Two growth cases.**

- *Central*: the Queens curves as fitted.
- *Slow*: DBH grows 0.7 cm a year, the mean observed across 126,362 NYC street trees between the
  2005 and 2015 censuses (Mailloux et al. 2024), fed through the same DBH → crown equations. The
  Queens curves imply 0.9 to 1.4 cm a year and are fitted to survivors, so they are likely
  optimistic for a tree planted today.

**Result for 2040.** A tree planted in 2026 to 2030 is 10 to 14 years old in 2040. Mean crown is
about 19.5 to 23 ft in the central case: 56 to 79% of the area the tool draws now. In the slow case
it is roughly 30 to 40% (a 14 to 17 ft crown).

**Site limits.** Small tree beds limit final size (Day and Amateis 2011: silver lindens in cutouts
under 5.3 m² stayed small; the NYC standard bed is 4.6 m²). No transferable multiplier exists, so do
not invent one: use the slow case as the central case for standard street beds and paved cutouts,
state it as an assumption, and keep the fitted curves for lawns, yards and continuous beds.

**Crown overlap.** Already handled: canopy is the union of crowns on the 2 m grid
(`select.canopy_added`), so crowns that grow into each other are not double counted.

### 2. Survival of a new tree

**Method.** Two-phase annual mortality, the form used by Hilbert et al. (2019) and Million Trees LA:

    S(t) = (1 − mₑ)^min(t,5) × (1 − mₚ)^max(t−5,0)

| Case | Years 1–5 (mₑ) | Year 6 on (mₚ) | Basis | Alive at 14 years |
|---|---|---|---|---|
| Low mortality | 3% | 1% | Toronto 2025, Roman et al. 2015 best cases, near Hilbert's lower quartile | about 78% |
| Central | 5% | 2% | Fits NYC's own record: 74% of street trees planted 1999–2003 alive after 8–9 years (Lu et al. 2010) | about 65% |
| High mortality | 9% | 4% | Hilbert's upper quartile | about 43% |

**By where the tree stands.** Multiply the mortality rate (not survival) by a factor derived from
Lu et al.'s NYC survival by land use:

| Site | Factor | Applies to |
|---|---|---|
| 1–2 family residential street | 0.64 | Street trees fronting houses |
| Multifamily | 1.09 | Street trees fronting apartment buildings |
| Industrial, utility, parking | 1.39 | Industrial streets; all paved-ground sites (a proxy: no study of depaved or parking-lot survival was found) |
| Commercial, institutional, mixed | 1.56 | Commercial streets and lots |
| Open space, vacant | 1.70 | Vacant public land |

Yard trees are a different process: in Sacramento 15% of giveaway trees were never planted and
6.6% a year died in the first five years (Roman et al. 2014). Use that for the private switch,
labelled as evidence from another city.

**Stewardship.** Lu et al. found 71% survival with no sign of care and 92% or more with one. It is
confounded, so cap the effect at halving mortality, and show it as a second figure ("with
neighbors caring for them"), which gives the plan's stewardship pathway (9.3) a number.

**Replacement.** Two readings, both shown in Detailed outcomes: dead trees are not replaced
(expected canopy = S(t) × crown area), or each is replaced the following year with a new young
tree (a renewal sum over planting years). Parks' contracts carry a one-year guarantee, so the truth
is between them.

**Illustration (not a result).** Central growth (56–79% of drawn area at 10–14 years) times central
survival (70–65%) is about 40–50% of the canopy the tool shows now for 2040, without replacement.
On that arithmetic Bronx 2's +14.5 points with all four switches would be nearer +6 to +7 by 2040,
if every tree were in the ground by 2030.

### 3. Today's trees

**Method.** Per property type p in each district, yearly:

    C_p(t+1) = C_p(t) × (1 − l_p) + G_p

with gross loss rate l_p and gross gain G_p taken from the 2017–2021 LiDAR comparison (central) and
2010–2017 (alternative), from TNC's Growing Greener tables by community district and by
jurisdiction and land use (Zenodo 20274414). Citywide for reference: parks lose about 1.2% of
canopy a year, the right of way 3.3%, 1–2 family lots 7.1%, and 1–2 family lots are the only type
with a net loss.

**What it shows.** A band on the yardstick: where today's canopy goes by 2040 if recent trends
hold, and if loss on private lots is halved. This is the preservation lever the plan puts first,
as figures only; it is not mapped.

**Cautions that go on screen or in About the data.**

- Gross gain and loss include LiDAR noise, crown edges and pruning. Net change is reliable; a 7%
  loss rate is not a tree-removal rate.
- Two intervals only, and Hurricane Sandy falls in the first.
- Double counting: 10 to 13% of past gain was new planting. Reduce baseline gain by that share, or
  present planting as "on top of recent planting rates".
- Constant rates leave out storms, pests and development.

### 4. How it fits the tool

- **Settings stay at 16 per district.** Horizon (2040, grown) and case (central, range) are stored
  results of each setting, not new settings. `summary.json` gains a small table per horizon and
  case; canopy is cheap to compute for all of them.
- **Per tree**, `sites.json` gains a size class and site factor; the pipeline computes crown
  diameter and height per horizon in a new module `growth.py`, with coefficients in
  `config/growth.json` and a test that reproduces the published curves.
- **Shade** uses the existing geometry with horizon crown sizes. Survival enters as an expected
  value: each crown's shade factor is multiplied by S(t). Maps draw every site at horizon size
  with one line saying how many would need replacing.
- **Heat** is the cost. One build is about 23,680 Infrared.city tokens; a second horizon doubles
  it. Proposed: simulate heat for 2040 (central case) and for grown trees, and drop today's
  27 ft run, so the count stays at two builds; or simulate grown trees only and say heat in 2040
  is not shown. See decisions.
- **Planting year** is one stated assumption (proposed: every tree in the ground by 2030), since
  the tool models no schedule.

### 5. Checks before any figure is shown

1. **Reproduce TNC's 27 ft**: apply the Queens equations to the DBH of today's street and park
   trees in the three districts; the mean crown should come out near 8.2 m.
2. **Test growth against measured crowns**: match Parks trees with known planting dates to the
   2021 LiDAR crown polygons already in the package (`tree_canopy_2021_<cd>.gpkg`) and compare
   crown diameter by age with the two growth cases. This is the strongest local check available
   and decides whether "central" or "slow" is the honest default.
3. **Backcast existing canopy**: run the today's-trees model from 2017 with 2010–2017 rates and
   compare with measured 2021 canopy by district.
4. **Unit tests**: curves stay inside each equation's valid range; survival cases reproduce Lu's
   74% at 8–9 years; renewal sum conserves tree count.

### 6. What it still will not do

No species choice, no soil or pruning model, no climate change, pests or storms, no planting
schedule or budget. Growth curves are fitted to surviving street trees in Queens measured in 2005,
with ages estimated from cores and records; yard, park and parking-lot growth is assumed from
them. All of this goes in About the data.

## Work plan

Each phase ends with `resultsVersion` bumped where results change, tests and ruff clean, and
`docs/app/README.md` updated.

**Phase 0. Wording (no new results).**
- `config/app.json`: fix action tags (issue 9); add a care line to each who-plants group (8);
  private switch blurb says it assumes every owner plants (6); assumption text says the 2021
  baseline (14).
- `DetailPanel.tsx`, landing page: take "by 2040" off mature-tree results until Phase 5 (11);
  quote action 9.2 as written (10); "most new canopy comes from trees already standing" line under
  the yardstick (1).
- Done when: staging and the landing page carry the new text.

**Phase 1. Data checks.**
- Fetch NYS Disadvantaged Communities tracts; report the EJ share of each district and add the
  layer to `datasets.json` (12).
- Confirm change-raster class codes against the Zenodo 14053441 metadata; download Growing Greener
  district tables (15, 1).
- Confirm the Hunts Point lots' operators (EDC, market cooperatives) from public records (15).
- Done when: a short note in `docs/app/` records each answer.

**Phase 2. Siting.** `scripts/planting_land.py`, `config/app.json` (land classes, tiers), results `r9`.
- **New street space** (3): add TNC's simulated street trees as "new tree beds", a sub-count of
  the street switch (or a fifth switch, see decisions), deduplicated against Parks spaces at 15 ft.
- **Split paved ground** (4, 5): parking lots and paved yards stay; working industrial and market
  land becomes its own group, off by default and labelled; schoolyards and paved park ground are
  removed from depaving, or kept as a separately labelled "schoolyards and playgrounds" count.
- **Who would plant** (7): a land class for City-owned market and industrial property, named for
  the holding agency.
- Done when: the README's district table is rebuilt and the 30% finding restated with new
  street space in and play space out.

**Phase 3. Growth and survival.** New `pipeline/.../growth.py`, `config/growth.json`, tests; `r10`.
- Coefficients from RDS-2016-0005 (cite; free to use); size classes; planting offset.
- Checks 1 and 2 above, written up before the default case is chosen.
- Survival cases and site factors; expected-value shade.
- Done when: `summary.json` carries canopy and shade for 2040 and grown trees, central and range,
  and the checks are in `docs/app/growth-model.md`.

**Phase 4. Today's trees.** New `pipeline/.../baseline.py`; `r10`.
- Rates by property type per district; projection to 2040; check 3.
- Done when: the yardstick data includes the band.

**Phase 5. Interface.** `Results.tsx`, `DetailPanel.tsx`, `headlines.ts`, landing page.
- A two-way switch on results: "In 2040" and "When grown". Opens on 2040.
- Yardstick: today's trees band, new trees on top, range as a whisker, 30% mark with its date.
- Private switch shown as a ceiling with an uptake range; "with neighbors caring for them" figure.
- EJ Area and HVI in Jump to and in the priority lens (12).
- Done when: a board member can answer "what do we get by 2040, and what if we look after them?"
  from the first screen.

**Phase 6. Offer it.** Owner, with NY4P.
- One page for MOCEJ (8.3 planting reports, 8.4 public sites, and the survival gap in OMB's heat
  model), NYC Parks (9.3 sequencing) and, in Queens 4, the Tree Time and Trees New York project in
  Corona and Elmhurst (plan p. 70).

Order: 0 and 1 first and independent of each other. 2 before 3 (site factors need the new land
classes). 4 is independent of 2 and 3. 5 needs 3 and 4.

## Decisions for the owner

1. **Default growth case**: fitted Queens curves, or observed NYC growth (slower)? Proposed:
   decide after check 2 compares both with measured 2021 crowns.
2. **Planting year**: all trees by 2030 (proposed), or a spread to 2034, the end of Parks'
   nine-year program?
3. **"When grown"**: 40 years after planting (proposed) or another age?
4. **New street space**: inside the street switch (proposed) or a fifth switch (32 settings per
   district)?
5. **Schoolyards and park courts**: remove from depaving (proposed) or show as their own count?
6. **Market and industrial land in Bronx 2**: off by default with a label (proposed), or left in?
7. **Heat budget**: two heat builds (2040 and grown), or grown only?
8. **Replacement**: lead with "not replaced" (conservative, proposed) or "replaced"?

## Sources

Verified by opening the primary source unless marked.

- McPherson, van Doorn, Peper (2016). *Urban Tree Database and Allometric Equations*. USDA Forest
  Service PSW-GTR-253. Data: doi:10.2737/RDS-2016-0005 (January 2020 errata applied).
- Mailloux et al. (2024). Large-scale determinants of street tree growth rates across an urban
  environment. *PLoS ONE* 19(7): e0304447.
- Lu, Svendsen, Campbell et al. (2010). Biological, social, and urban design factors affecting
  young street tree mortality in New York City. *Cities and the Environment* 3(1): 5.
- Hilbert, Roman, Koeser, Vogt, van Doorn (2019). Urban tree mortality: a literature review.
  *Arboriculture & Urban Forestry* 45(5): 167–200.
- McPherson, Simpson, Xiao, Wu (2011). Million trees Los Angeles canopy cover and benefit
  assessment. *Landscape and Urban Planning* 99: 40–50.
- Morani, Nowak, Hirabayashi, Calfapietra (2011). MillionTreesNYC planting locations.
  *Environmental Pollution* 159: 1040–1047.
- Roman, Battles, McBride (2014). Sacramento yard tree survival. *Landscape and Urban Planning*
  129: 22–31. Roman et al. (2015). Stewardship matters. *Urban Forestry & Urban Greening* 14(4).
- City of Toronto (2026). 2025 Tree Planting Survival Study.
- Treglia et al. (2022). Practical canopy method and the 27 ft crown. *Frontiers in Sustainable
  Cities* 4: 944823. Treglia and Leu (2026), Practical Canopy 2026 release, Zenodo 22117856.
- Treglia, Kreinheder, Lin-Moges (2026). *Growing Greener: The State of Tree Canopy in New York
  City, 2017–2021*. TNC. doi:10.5281/zenodo.19656917; tables at Zenodo 20274414.
- NYC OMB (2025). Climate Budgeting FY26, Technical Appendix B.
- NYC Parks (2026). Street Tree Planting Standards for New York City.
- Abstract only, not read in full: Day and Amateis (2011) on cutout size; Grabosky and Gilman
  (2004) on parking lots; Sanders, Grabosky, Cowie (2013) on planting space and tree size.
