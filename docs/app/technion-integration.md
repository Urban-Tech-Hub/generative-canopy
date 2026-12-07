# Shade from Technion: proposed integration

**Draft 2 for discussion, Dec 7, 2026.** Draft 1 (Dec 5) was written before we had seen Technion's
[NYC Street Shade Planting Calculator](https://oraleks.github.io/nyc-tree-planting-calculator/). This
draft is built on what the calculator actually publishes (data build of Oct 31, 2026), read from its
public files on Dec 7.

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

## The shared unit: Technion's street segment

| | Count | Id |
|---|---|---|
| Street segments | 6,142 (Bronx CD 2: 760, Brooklyn CD 5: 4,039, Queens CD 4: 1,343) | `oid`, 1 to 6142 |
| Sidewalk pieces | 13,834, on side 1 or side 2 of a street (78 not linked to a street) | `swid` |
| Junctions | 1,262 | `jid` |
| Planting lines along curbs | 8,684 pieces, 645.5 km | by `swid` |
| Existing trees | 88,480, from the 2021 LiDAR crowns in our data package | none |

Everything is keyed by `oid`. If Technion keeps `oid` stable between builds, every table below joins
without geometry matching.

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

### T3. Shade curves: `curves.json`, one curve per sidewalk side

For each `oid` and side: 101 numbers giving SAI (× 1000) when the street's canopy cover is 0.00,
0.01, … 1.00. There are 8,894 curves, for the 5,375 streets with sidewalks. They are the output of
Technion's gradient-boosting model, already evaluated for every street.

Example, street 2, side 2: canopy 0.10 → SAI 0.21; 0.20 → 0.67; 0.30 → 0.76; 0.50 → 0.87.

### T4. Street shade law: two numbers in `meta.json`

Trees add `min(a × (1 − e^(−b × canopy)), 1) × (1 − SI_nt)` to a street's SI, with `a` = 1.484 and
`b` = 0.841. Shade grows with canopy, levels off, and scales by the sunlight buildings do not
already block.

### T5. Where street trees can go: `planting.json`

Lines along the curb edge of each sidewalk, set 1 m in from the curb, keyed by `swid`. The calculator
spaces trees along these lines, clear of corners and of existing trees, to check that a street's
trees fit. `trees.json` holds the existing trees (position and crown radius).

### T6. Their CSV export, one row per street

`segment_id, district, layer_fid, width_m, length_m, area_m2, status, TCCR_2021, TCCR_target,
TCCR_2036, trees_to_plant, SI_2021, SI_2036, side1_direction, SAI_side1_2021, SAI_side1_2036,
side2_direction, SAI_side2_2021, SAI_side2_2036, SAI_side1_weakest_2021, SAI_side1_weakest_2036,
SAI_side2_weakest_2021, SAI_side2_weakest_2036, planting_sites, trees_that_fit, trees_without_room,
lacks_room, target_SAI, target_SI, crown_diameter_m, max_TCCR, min_sidewalk_m, corner_clearance_m`

`status` is one of: meets the targets, planted to the targets, targets out of reach under the TCCR
cap, no mapped sidewalk. The calculator's defaults are target SAI 0.7, crown diameter 8 m, canopy
cap 0.8 and minimum sidewalk width 2.4 m.

## How our tool uses them: shade for any setting, with no call to Technion

For each of the 8,748 settings (2,916 per district):

1. The placement engine picks tree sites and sizes. Each new tree is assigned to the street `oid`
   whose polygon its crown covers.
2. Canopy after planting, per street: `TCC + (crown area of the new trees) / area_m2`. Crown area is
   π × (diameter / 2)², as in the calculator.
3. Sidewalk SAI after planting: read from the street's curve (T3) at the new canopy, anchored to
   today's measured SAI the way the calculator does it. Street SI after planting: the law (T4).
4. District results: area-weighted averages, and the share of sidewalks at or above the target.

It also works backwards, which is what the placement engine needs on streets: from a target SAI, the
curve gives the least canopy a street needs, and crown area turns that into a number of trees.

This is arithmetic on stored tables, so all 8,748 settings take minutes on our side.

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
4. **The time window.** SAI covers 8 AM to 5 PM daylight time. Our scaffold's sun slider runs 9 AM to
   7 PM. We will align to Technion's window for anything reported as SAI.
5. **Street capacity.** Parks' planting locations and Technion's planting lines are two views of
   where street trees fit. We need to agree which one caps a street.
6. **Rights.** The calculator is marked "© 2026 The developers and the Technion Research and
   Development Foundation Ltd. All rights reserved." We need written permission to use the tables in
   our pipeline and show results in a free public tool, with credit.

## Who does what

| | Technion | Urban Tech Hub (the tool) |
|---|---|---|
| Shade science | SOLWEIG simulations, the indices, the model behind the curves, their accuracy figures | Uses the tables as delivered; reports Technion's accuracy figures |
| Segments | Street and sidewalk geometry with stable ids | Uses them as the shared unit for priority places and placement |
| Where trees go | The canopy a street needs for a shade target | Candidate sites, strategies, priority settings, planting levels, the placement engine |
| After-planting shade | The curves and the law; full simulations of a few layouts as a check | Applies the curves to every setting; stores the results |
| Heat | (none) | Infrared.city UTCI on the same layouts |
| Public tool | Credited as the shade authority, with model build date | Pipeline, interface, hosting, release schedule |
| Planner tool | Their calculator, for planners and power users | Links to it from the methods page |

## How files move

- **Batch only.** Technion publishes or sends a data build; we pin it by build date and checksum,
  and rebuild our results when it changes. Nothing in the public tool waits on Technion.
- **Transport.** The simplest route is the one that exists: the calculator's data files. An upload to
  `s3://<data bucket>/inbox/technion/<build>/` or sent files work as well.
- **Versions.** The tool shows Technion's build date with every shade result and keeps old results
  under their old build.
- **Hourly rasters**, if Technion shares them, follow [shade-drop-contract.md](shade-drop-contract.md).

## Questions for Technion

1. **Use of the tables.** May the tool use the street, sidewalk and curve tables in its pipeline and
   show the results publicly, with credit to BDAR? What wording should the credit use?
2. **Stable ids.** Will `oid` and `swid` stay the same between data builds?
3. **The arithmetic.** Can you share the reference code for the "equivalent canopy" anchoring, so our
   pipeline gives exactly the calculator's numbers? We would test it against your CSV export.
4. **Off-street trees.** How should a tree in a park, campus or yard be credited: by crown overlap
   with the street polygon only, or is there a better rule? Do you have SI for open spaces?
5. **One-sided planting.** Does the model hold when only one sidewalk is planted? Would you run full
   simulations on a handful of our layouts (U2) to check?
6. **Hourly shade.** Can you share the SOLWEIG shade rasters for today's condition (by hour, or the
   daily total), for the map?
7. **Street capacity.** Should Parks' planting locations or your planting lines cap how many trees a
   street takes?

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
