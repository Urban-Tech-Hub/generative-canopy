# Shade from Technion: proposed integration

**Draft 2 for discussion, Dec 7, 2026.** Draft 1 (Dec 5) was written before we had seen Technion's
[NYC Street Shade Planting Calculator](https://oraleks.github.io/nyc-tree-planting-calculator/). This
draft is built on what the calculator actually publishes (data build of Oct 31, 2026), read from its
public files on Dec 7.

> **Superseded in part (note added Dec 8, 2026).** Late on Dec 7 the approach changed. Technion's
> prediction model supplies SI and SAI for **every planting plan** (29 per district, 87 in
> all, in the design locked on Dec 8; 15 per district with trees, 45 in all, since the rebuild
> around four switches later that day, see [ui-rescope.md](ui-rescope.md)), from the tree layouts UTH's placement engine produces; the engine is deterministic, so each
> setting has one fixed layout. **No full USAM runs are planned**, and the three-options framing is
> dropped. Still open, for the Dec 9 call: whether the lab runs the model on UTH's files or shares it
> for UTH to run. The Product Brief (Shade layer) is the current record. The sections below that
> describe three options, full runs on about 6 layouts per district, and the hourly-maps request
> (T7, not yet raised with the lab) have **not been revised yet**.

## In short

Technion's shade model works **per street**, not per tree. For each street it already publishes
today's shade and a lookup curve that says how sidewalk shade rises as the street's tree canopy rises.
So the exchange is small:

- **Technion gives us tables**: one row per street, one per sidewalk, and one curve per sidewalk.
- **Our tool places the trees**, adds up the new canopy on each street, and **reads the shade off
  Technion's curve**. Nothing is called live; nothing has to run on Technion's side for each setting.
- **We give Technion** the tree layouts and per-street results for the settings they want to check,
  in the same columns as their own CSV export, so they can compare and run full simulations on a few.

Technion keeps the shade science (simulations, indices, the model behind the curves). The Urban Tech
Hub keeps where trees go, the pipeline, heat, and the public interface.

## Where this fits: two shade layers, three options

Shade in the tool has two layers. **A shade engine built by UTH** (still to be added, see the
[app README](README.md)) projects shade in the tool's 3D model across each whole district, including
the places beyond streets and sidewalks: parks, yards, campuses, lots. On **streets and sidewalks**
Technion is the shade authority, and the measures of record are its Shade Index (SI) and Shade
Availability Index (SAI). Technion's indices connect to the tool as an engine, the same way
Infrared.city supplies heat, so the tool still shows shade for off-street planting whichever way the
indices are connected.

Three ways to connect them are under discussion with the BDAR lab (Dec 7, 2026):

| | A. Calculator as the public tool | B. Scenario runs | C. Shared tables |
|---|---|---|---|
| How it works | The public uses Technion's calculator; strategies are added as preset selections of streets | UTH sends one tree layout per scenario; Technion runs its full shade model on each, buildings unchanged | UTH's build applies the calculator's tables, curves and arithmetic to every setting |
| UTH sends | Strategy definitions, as lists of streets | Tree rows per scenario (file U2 below) | Nothing per setting; check files U1 and U2 for a few |
| Technion sends | The extended calculator | SI and SAI per street and sidewalk, per scenario | Tables T1 to T6 below, once per data build |
| Settings with SI and SAI | Any streets a user selects | The scenarios sent: a few, against 29 settings per district | All 29 per district |
| A new assumption (crown size) | On screen | A new run | In UTH's build |
| Trees off the street | Outside the street model | Counted | Outside the curves; UTH's shade engine only |
| To settle | Where heat, off-street planting and engagement findings appear | Number of scenarios, formats, dates | Technion's agreement to the use; checks against full runs |

**The rest of this document specifies option C**, with the check files that are also option B's
inputs. The same options are in the Product Brief (Shade layer) and on slide 5 of the pipeline deck.

## What UTH proposes (Dec 7, 2026)

For discussion with the BDAR lab; a call is proposed for Dec 9. Shade on streets follows the pattern
used for heat: a few full simulations, a prediction model for every other setting, everything stored
ahead and shown as a layer. Full runs on a few of our layouts (as in B) are the reference. Technion's
prediction tables, applied in our build (as in C), give SI and SAI for every other setting. The same
approach is in the Product Brief (Shade layer) and on slide 6 of the pipeline deck.

Four decisions on our side:

1. **The number shown on streets** is SI and SAI from Technion's prediction model, credited to the
   lab. Where a layout has a full run, the run's values are shown and marked Simulated; elsewhere
   Estimated. Figures from our own shade engine carry their own names (for
   example "share of sidewalk shaded at 4 PM") and are kept separate from SI and SAI.
2. **Today's shade comes from Technion's hourly maps** (T7 below), so the shadow picture and the
   indices agree on and off the street. Our own building shadows stand in until the maps arrive.
3. **The time slider runs 8 AM to 5 PM** daylight time, the ten hours SAI counts.
4. **Figures of record for every setting are built ahead and stored.** The browser draws the
   shadows of new crowns on today's hourly shade and totals a selection. No server or paid engine
   runs while people use the tool.

What this asks of Technion. None of it grows with the number of settings (87):

| What | How many | Status |
|---|---|---|
| Tables T1 to T6: streets, sidewalks, shade curves, planting lines, with stable ids | 3 sets, one per district, per data build | Exist today; use in our build to be agreed |
| T7: hourly maps of today's shade | 10 per district, 30 in all | New request; from the runs behind the indices, if the hourly output was kept |
| The run definition (part of T7) | Once | New request |
| Full shade runs on our layouts (U2) | About 6 per district, about 18 in all | Number to settle; method by Feb 26, 2027, runs by Mar 31, 2027 |
| Work per setting | None | |

Things that would change those counts: a second design day doubles the hourly maps; extending the
slider to 7 PM adds two modeled hours per district; a run without trees, for a buildings-or-canopy
legend, doubles the maps; curves that depend on tree size mean up to three curve sets per district
in place of one. Strategy and priority settings change only our layouts.

## The shared unit: Technion's street segment

| | Count | Id |
|---|---|---|
| Street segments | 6,142 (Bronx CD 2: 760, Brooklyn CD 5: 4,039, Queens CD 4: 1,343) | `oid`, 1 to 6142 |
| Sidewalk pieces | 13,834, on side 1 or side 2 of a street (78 not linked to a street) | `swid` |
| Junctions | 1,262 | `jid` |
| Planting lines along curbs | 8,684 pieces, 645.5 km | by `swid` |
| Existing trees | 88,480, from the 2021 LiDAR crowns in our data package | none |

Everything is keyed by `oid`, so every table below joins without geometry matching. But `oid` is a
plain running number, so it will probably change when Technion rebuilds the data, and `fid` (their
source layer id) is not unique: 4,325 values for 6,142 segments, because source features were split.
We need a key that stays the same between builds (question 2).

Of the 6,142 streets, 3,519 have sidewalks mapped on both sides, 1,856 on one side and 767 on
neither.

## What comes back from Technion

These are the calculator's own files; field names are theirs. Coordinates are longitude and latitude
(WGS84).

### T1. Streets: `streets.geojson`, one polygon per street segment

| Field | Meaning | Example |
|---|---|---|
| `oid` | Street id | 30 |
| `district` | 202, 305 or 404 | 202 |
| `width`, `length_m`, `area_m2` | Street size (the polygon is the whole right-of-way) | 30.0 m, 116.5 m, 3,396.6 m² |
| `TCC` | Tree canopy cover today: share of the street's area under tree crowns, 0 to 1 | 0.255 |
| `SI` | Street Shade Index today: share of the day's sunlight on the street that buildings and trees block | 0.296 |
| `SI_nt` | The same with no trees (buildings only) | 0.028 |
| `SVF_nt` | Sky view factor with no trees | 0.936 |
| `SAI_1`, `SAI_2` | Sidewalk Shade Availability Index today for each side: share of 10 daytime hours (8 AM to 5 PM daylight time) in which the sidewalk is at least half shaded. Empty where there is no mapped sidewalk | 0.9, 0.3 |
| `n_sides`, `side1_bearing` | How many sides have sidewalks; the compass bearing that names side 1 | 2, 78.3° |

### T2. Sidewalks: `sidewalks.geojson`, one polygon per sidewalk piece

`swid`, `oid` (its street), `side` (1 or 2), `SAI` today, `area_m2`.

SAI comes in steps of 0.1 (hours out of 10). A side can have several pieces. The calculator reports
a side's SAI as the area-weighted mean of its pieces, and tests a target on the weakest piece,
leaving out pieces smaller than 10% of the side's sidewalk area (corner slivers).

### T3. Shade curves: `curves.json`, one curve per sidewalk side

For each `oid` and side: 101 numbers giving SAI (× 1000) when the street's canopy cover is 0.00,
0.01, … 1.00. There are 8,894 curves, for the 5,375 streets with sidewalks. They are the output of
Technion's gradient-boosting model, already evaluated for every street.

Example, street 2, side 2: canopy 0.10 → SAI 0.21; 0.20 → 0.67; 0.30 → 0.76; 0.50 → 0.87.

A curve depends on the street's total canopy and nothing else. It is not read at the street's
canopy directly: it is anchored to each sidewalk piece's shade today (see the arithmetic below).
The model itself is not published, only these curves.

### T4. Street shade law: two numbers in `meta.json`

Trees add `min(a × (1 − e^(−b × canopy)), 1) × (1 − SI_nt)` to a street's SI, with `a` = 1.484 and
`b` = 0.841. Shade grows with canopy, levels off, and scales by the sunlight buildings do not
already block. It is anchored to today's SI in the same way as the curves.

### T5. Where street trees can go: `planting.json`

Lines along the curb edge of each sidewalk, set 1 m in from the curb, keyed by `swid`, with the
sidewalk's width and the distance from each line end to the nearest junction (8,684 pieces, 11,029
lines).

Planting sites are not stored and have no ids. The calculator works them out to check that a
street's trees fit: one crown diameter apart, on sidewalks at least 2.4 m wide, 3 m clear of corners,
and no closer than one crown diameter (centre to centre) to an existing tree or another new tree.

`trees.json` holds the existing trees (position and crown radius). It derives from the TNC / UVM
2021 crowns in our data package, which carry a non-commercial, share-alike license.

### T6. Their CSV export, one row per street

`segment_id, district, layer_fid, width_m, length_m, area_m2, status, TCCR_2021, TCCR_target,
TCCR_2036, trees_to_plant, SI_2021, SI_2036, side1_direction, SAI_side1_2021, SAI_side1_2036,
side2_direction, SAI_side2_2021, SAI_side2_2036, SAI_side1_weakest_2021, SAI_side1_weakest_2036,
SAI_side2_weakest_2021, SAI_side2_weakest_2036, planting_sites, trees_that_fit, trees_without_room,
lacks_room, target_SAI, target_SI, crown_diameter_m, max_TCCR, min_sidewalk_m, corner_clearance_m`

`status` is one of: meets the targets, planted to the targets, targets out of reach under the TCCR
cap, no mapped sidewalk. The calculator's defaults are target SAI 0.7, crown diameter 8 m, canopy
cap 0.8, minimum sidewalk width 2.4 m and corner clearance 3 m. A target SI of 0.3 is offered but
off by default.

### T7. Hourly maps of today's shade (new request)

One raster per district per hour, for the ten hours SAI counts (07:00 to 16:00 standard time, shown
in the tool as 8 AM to 5 PM daylight time): 30 files. They come from the SOLWEIG runs behind SI and
SAI, with today's buildings and trees.

- **Format:** cloud-optimised GeoTIFF on the grid of the runs (`dsm_2021_50cm`, 0.5 m, EPSG:2263),
  one byte per cell: percent shaded 0 to 100, 255 for no data. Named by district and hour, for
  example `shade_305_h08.tif`.
- **Run definition**, once, in the manifest: design day, the hour convention (instants or hour
  averages), sun positions, the radiation weights behind SI, crown transmissivity, the trunk-zone
  height, and the tree size and shape used when the prediction model was trained.
- **On our side:** the build reduces each map to the 2 m grid as a share shaded per cell (Brooklyn
  CD 5 is about 126 million cells an hour at 0.5 m, too large for a browser). Shade after planting is
  shade today or the shadow of a new crown, `after = 1 - (1 - today)(1 - new)`, so buildings never
  need casting again.

## How our tool uses them: shade for any setting, with no call to Technion

For each of the 87 settings (29 per district):

1. The placement engine picks tree sites and sizes. Each new tree is assigned to the street `oid`
   whose polygon its crown covers.
2. Canopy after planting, per street: `TCC + (crown area of the new trees) / area_m2`. Crown area is
   π × (diameter / 2)², as in the calculator.
3. Sidewalk SAI after planting, for each sidewalk piece: from the street's curve (T3), anchored to
   the piece's shade today. Street SI after planting: from the law (T4), anchored to today's SI.
4. District results: area-weighted averages, and the share of sidewalks at or above the target.

It also works backwards, which is what the placement engine needs on streets: from a target SAI, the
curve gives the least canopy a street needs, and crown area turns that into a number of trees.

This is arithmetic on stored tables, so all 87 settings take minutes on our side.

### The arithmetic, as the calculator does it

Read from the calculator's public code on Dec 7 (question 3 asks Technion to confirm it). Let `d` be
the canopy added to a street: `max(0, canopy after − canopy today)`. A curve is read by straight-line
interpolation between its 101 values. Results are kept between 0 and 1.

**Sidewalk shade (SAI)**, for a sidewalk piece with shade today `s`, where `s0` is the curve's value
at zero canopy:

- If `s` is below `s0`: after = `s + curve(d) − s0`.
- Otherwise find the "equivalent canopy" `c_eq`, the smallest canopy at which the curve reaches `s`.
  After = the larger of `s` and `curve(c_eq + d)`. If the curve never reaches `s`, shade stays `s`.

**Street shade (SI)**, with `law(c) = min(a × (1 − e^(−b × c)), 1) × (1 − SI_nt)` and
`t = (SI − SI_nt) / (1 − SI_nt)`, the share of open sunlight that trees block today:

- If `t` is 0 or less: after = `SI + law(d)`.
- If `t` is at or above `min(a, 1)`: SI stays as it is.
- Otherwise `c_eq = −ln(1 − t / a) / b`, and after = the larger of `SI` and `SI_nt + law(c_eq + d)`.

**From a target to trees.** The calculator raises a street's canopy in steps of 0.01 up to the cap
and stops at the first step that meets the ticked targets; if none does, it takes the step that comes
closest. Trees = `ceil((canopy target − canopy today) × area_m2 / crown area)`. Crowns are counted
whole, without overlap, and wholly inside the street polygon.

A port of this can be checked against their CSV export row by row.

## What goes to Technion

### U1. Per-street results for a setting: CSV in the calculator's export columns (T6)

One row per street, with the same column names, plus `setting_id`. Technion can then compare any of
our settings with what their calculator gives for the same canopy, line by line.

### U2. Tree layouts for full simulations: one row per new tree

| Column | Meaning | Example |
|---|---|---|
| `setting_id` | Which setting the layout belongs to | bx2-streets-first-ambitious-221 |
| `tree_id` | Our candidate site id | 18204 |
| `lon`, `lat` | Position (WGS84; EPSG:2263 on request) | −73.8923, 40.8167 |
| `crown_diameter_m`, `height_m` | Mature size | 11, 14 |
| `oid`, `side` | Technion's street and sidewalk side; empty for trees off the street | 30, 2 |
| `land` | Street, park, public housing, school, yard and so on | street |

The same file goes to Infrared.city, so shade and heat describe exactly the same trees.

## What the calculator does not cover yet

These are the real open points; each becomes a question below.

1. **Trees off the street.** The indices are for streets and sidewalks. Our strategies also plant in
   parks, on public housing campuses, in schoolyards and in yards. Those trees do not raise a street's
   canopy unless their crowns reach over it.
2. **Shade by hour on the map.** The calculator gives daily indices per street. Our tool also shows a
   shade map by hour. Technion's simulations of today's shade (0.5 m) would be the right base; the
   map of new trees' shadows can then come from our own geometry, with Technion's indices as the
   numbers of record.
3. **Accuracy for our kind of layout.** Technion reports the SAI model's error per sidewalk as 0.08
   on held-out simulated streets and 0.19 against the real maps (correlation 0.73), and says per-street
   results are screening estimates. It was trained on layouts that plant both sidewalks or none; our
   strategies will often plant one side. A few full simulations of our layouts (U2) would test this.
4. **Where on a street the trees go.** A curve sees only a street's total canopy. Two layouts that
   add the same canopy to a street get the same shade, whichever side or stretch the trees are on
   and whatever their size. Our priority settings change where trees go; the curves register that
   between streets, not within one. Shade "near a bus stop" at finer than street scale would have to
   come from full simulations or from our own geometry.
5. **The time window.** SAI covers 8 AM to 5 PM daylight time. Our scaffold's sun slider runs 9 AM to
   7 PM. We will align to Technion's window for anything reported as SAI.
6. **Street capacity.** Parks' planting locations and Technion's planting lines are two views of
   where street trees fit. We need to agree which one caps a street.
7. **Rights.** The calculator is marked "© 2026 The developers and the Technion Research and
   Development Foundation Ltd. All rights reserved." We need written permission to use the tables
   and the arithmetic in our pipeline and show results in a free public tool, with credit.

## Who does what

| | Technion | Urban Tech Hub (the tool) |
|---|---|---|
| Shade science | SOLWEIG simulations, the indices, the model behind the curves, their accuracy figures | Uses the tables as delivered; reports Technion's accuracy figures |
| Segments | Street and sidewalk geometry with stable ids | Uses them as the shared unit for priority places and placement |
| Where trees go | The canopy a street needs for a shade target | Candidate sites, strategies, priority settings, the placement engine |
| After-planting shade | The curves and the law; full simulations of a few layouts as a check | Applies the curves to every setting; stores the results |
| Heat | (none) | Infrared.city UTCI on the same layouts |
| Public tool | Credited as the shade authority, with model build date | Pipeline, interface, hosting, release schedule |
| Planner tool | Their calculator, for planners and power users | Links to it from the methods page; does not embed it |

## How files move

- **Batch only.** Technion publishes or sends a data build; we pin it by build date and checksum,
  and rebuild our results when it changes. Nothing in the public tool waits on Technion.
- **Transport.** The simplest route is the one that exists: the calculator's data files. An upload to
  `s3://<data bucket>/inbox/technion/<build>/` or sent files work as well.
- **Versions.** The tool shows Technion's build date with every shade result and keeps old results
  under their old build.
- **One folder per data build**, versioned: a `manifest.json` (build date, checksums, design day,
  hours and time convention, coordinate system, grid, units, model version, validation figures), the
  tables in the form the calculator already exports, and the hourly maps (T7).
- **Hourly maps** follow the baseline part of [shade-drop-contract.md](shade-drop-contract.md). The
  per-tree stamps in that contract are no longer asked for: new-crown shadows are our geometry.

## Questions for Technion

1. **Use of the tables.** May the tool use the street, sidewalk and curve tables, and the
   calculator's arithmetic, in its pipeline and show the results publicly, with credit to BDAR? What
   wording should the credit use?
2. **Stable ids.** `oid` is a running number and `fid` is not unique. Can each segment and sidewalk
   piece carry a key that stays the same between data builds (for example the LION segment id, or
   your source id plus a part number)?
3. **The arithmetic.** We read the "equivalent canopy" anchoring from the calculator's public code
   and wrote it out above. Is that the right reading? We would test our port against your CSV
   export.
4. **Off-street trees.** How should a tree in a park, campus or yard be credited: by crown overlap
   with the street polygon only, or is there a better rule? Do you have SI for open spaces?
5. **One-sided and grouped planting.** The curves depend on a street's total canopy only. Do they
   hold when only one sidewalk is planted, or when trees are grouped near a bus stop or a school?
   Would you run full simulations on a handful of our layouts (U2) to check?
6. **Hourly shade.** Was the hourly shade output of the existing SOLWEIG runs kept, and can you
   share it for today's condition (T7)? Is a cell recorded as shaded or not, or as a share (crown
   transmissivity)? Are the ten hours instants or hour averages? Flat ground or terrain?
7. **Street capacity.** Should Parks' planting locations or your planting lines cap how many trees a
   street takes?
8. **Tree size.** Do the curves depend on tree size (one set per district, or one per size class)?
9. **Range of the prediction model.** Where does it apply and where does it not, for example how
   far beyond today's canopy, or for very narrow streets?
10. **Number of full runs.** About 6 layouts per district would let us check the prediction across
    strategies and priority settings. What number is practical?

The Brief's open item on Technion shade inputs (SI scaling across districts, SAI class labels for
NYC, design day, aggregation to NTAs) still applies.

## Dates

| Date | What |
|---|---|
| December (proposed) | Send this proposal; agree use of the tables and stable ids |
| January (proposed) | Tool reads Technion's tables in place of its synthetic shade; priority places built on Technion's segments (UTH with the RCs, January–February) |
| Jan 29, 2027 (Brief) | One district: the curve-based results checked against full simulations; Infrared.city compared; same tree geometry and size classes confirmed |
| Feb 26, 2027 (Brief) | UTCI falls where SI rises, block by block; engine configuration settled |
| Mar 31, 2027 (Brief) | Shade precomputed for every strategy |
