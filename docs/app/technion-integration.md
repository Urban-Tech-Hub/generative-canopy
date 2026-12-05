# Shade from Technion: proposed integration

**Draft for discussion, Dec 5, 2026.** This proposes how Technion's shade work and the Generative
Canopy planning tool fit together. The principle: **Technion computes shade; the tool decides
where trees go and how results are shown.** The two sides exchange a small number of versioned
file deliveries. The public tool never calls Technion while someone is using it; every result is
computed ahead and stored, as the Product Brief requires.

The raster file formats are already specified in [shade-drop-contract.md](shade-drop-contract.md)
(`gc-shade-drop/0`). This proposal adds segments, indicators, full runs and the fast path. Once
agreed, both become one contract, `gc-technion/1`.

## Who does what

| | Technion | Urban Tech Hub (the tool) |
|---|---|---|
| Shade physics | USAM 2: SOLWEIG on the 3D scene of terrain, buildings and crowns, ~0.5 m, clear peak-summer day | Uses Technion's results as delivered; never changes them |
| Indicators | Defines and computes SAI (sidewalk segments), SI (street segments and open space), canopy cover ratio, and their classes | Shows them as defined, labeled as Technion advises |
| Segments | Sidewalk and street segment geometry with stable ids | Uses them as the shared unit for priority places and placement |
| Fast path | SI prediction model: owns it, versions it, decides how it runs | Sends the inputs it needs; stores the predictions |
| Where trees go | Supplies the sizing rule (SAI → SI → canopy → trees) | Candidate sites, strategies, priority settings, planting levels, the placement engine |
| Heat | (none) | Infrared.city UTCI, on the same tree layouts sent to Technion |
| The public tool | Credited as the shade authority, with model name and version | Data pipeline, interface, hosting, release schedule |
| Shared | Tree geometry and mature-size classes; design day; validation (Jan 29 test) | Same |

## What goes each way

Four exchanges. Each is a folder of files with a `manifest.json` that says what it answers.

### E1. Scene kit (UTH → Technion), once per district and data version

What the tool will place trees on, so both sides work on the same scene.

- District boundary plus 300 m buffer; the tool's grid and frame; design day, hours and sun
  positions (`grid.json`).
- Every candidate planting site, with a stable id, position and mature-size class
  (`candidates.csv`): 47,247 in Bronx CD 2, 114,531 in Brooklyn CD 5, 37,379 in Queens CD 4.
- The tree size classes (crown diameter and height for small, medium and large), to be agreed
  with Technion and Infrared.city before the Jan 29 test.

Already built: `uv run canopy technion-kit`.

### E2. Foundation (Technion → UTH), once per district

What the tool needs before it can place a single tree. The Brief puts priority places on
Technion's sidewalk segments from January, so this comes first.

- **Segments:** sidewalk and street segments with stable ids, as GeoPackage or GeoParquet in
  EPSG:2263.
- **Indicators today and treeless:** SAI and SI per segment, and canopy cover ratio.
- **Shade by hour today:** rasters as in the shade-drop contract's baseline (any CRS; EPSG:2263
  at 0.5 m expected).
- **Sizing rule:** for each segment, how much canopy it needs to reach an SI target. A table of
  segment id × SI target → canopy m² is enough; a documented function also works. The placement
  engine applies it.

### E3. Full runs (UTH → Technion → UTH), per configuration

The authoritative before-and-after shade for each configuration the tool simulates. The tool
chooses the layouts; Technion runs them.

- **UTH sends** one layout per configuration: the candidate ids planted and their size class,
  with a configuration id and a hash of the layout. The same layout file goes to Infrared.city, so
  shade and heat describe exactly the same trees.
- **Technion returns** SAI and SI per segment after planting, the Shade Profile, and shade
  rasters by hour (or at the hours Technion recommends).
- **How many:** the Brief has Technion run every strategy by Mar 31, 2027. At minimum that is
  each strategy at each planting level, 4 × 3 = 12 per district plus the baseline (39 runs). Ideally
  it covers every configuration simulated for heat (48 per district in the Brief's example, 147
  runs with baselines), so shade and heat are simulated for the same settings.

### E4. Fast path (UTH → Technion → UTH), batch

Shade for slider settings between the simulated configurations. With 3-position sliders there are
2,916 settings per district.

- **UTH sends** one table per district: setting id × segment id → canopy after planting and trees
  added by size class. Only segments whose canopy changes are listed.
- **Technion returns** predicted SI (and SAI, if the model gives it) for every row.
- **Or**, if Technion prefers, it licenses the SI prediction model to run inside the tool's
  precompute, for this tool only. Technion keeps the model, its versions and its calibration;
  results then come back in minutes instead of a delivery cycle.

The map's shade for these settings comes from the tool's geometric shadows, calibrated against E3.
Like heat, these settings are labeled "Estimated from simulated runs"; E3 settings are labeled
"Simulated".

## How files move

- **Batch only.** Exchanges happen on a schedule both sides agree, within the Brief's capped
  Technion access. Nothing in the public tool waits on Technion.
- **Transport:** Technion uploads to `s3://<data bucket>/inbox/technion/<delivery-id>/` with
  write-only credentials scoped to that folder, `manifest.json` last; the tool checks every
  delivery on arrival and writes a report next to it. Kits and layouts go the other way through
  `outbox/technion/`. Sending files any other way works too; we then upload them.
- **An API instead, if Technion prefers to run one:** the same exchanges as jobs. `POST /jobs`
  with the kind (`full-run` or `si-batch`) and a link to the input files; `GET /jobs/{id}` for
  status and links to the outputs. Same file formats, called only from the tool's batch pipeline.
- **Formats:** vectors as GeoPackage or GeoParquet (EPSG:2263); tables as CSV or Parquet keyed by
  ids; rasters as Cloud-Optimized GeoTIFF.
- **Manifest:** contract version, district, kit data version, layout hash (E3, E4), model name and
  version, run date, notes.
- **Versions:** a new Technion model version means a rebuild on our side. The tool shows the model
  name and version with every shade result, and keeps old results under their old version.

## What Technion gets

- Named as the shade authority on every shade layer and in the methods note, with model name and
  version shown in the tool.
- Its indicators shown as Technion defines them, not re-derived.
- Every district package, layout and scenario result, for its own research and publications;
  co-authorship of the shade section of the methods note.
- A small, fixed set of deliveries with dates, and no service it has to keep running.

## Questions for Technion

1. **Segments:** can the sidewalk and street segments for the three districts, with stable ids,
   come early in January?
2. **Full runs:** each strategy at each planting level (39 runs), or every simulated configuration
   (147)? Segment indicators only, or rasters too?
3. **Fast path:** run SI prediction on our batch tables, or license the model to run in our
   precompute? Turnaround for 2,916 settings per district?
4. **Sizing rule:** as a lookup table we apply, or a function?
5. **Scene:** which LiDAR and crown vintage? Can the tree size classes match those sent to
   Infrared.city?
6. **Transport:** upload to our S3 folder with scoped credentials, an API on your side, or files
   sent to us?

The Brief's open item on Technion shade inputs (SI scaling across districts, SAI class labels for
NYC, design day, aggregation to NTAs) still applies.

## Dates

| Date | What |
|---|---|
| Early January (proposed) | E1 kit sent; E2 segments needed for priority places (UTH with the RCs, January–February) |
| Jan 29, 2027 (Brief) | One district: SI prediction checked against full USAM runs; Tree Folio NYC calibrated against both; Infrared.city compared; same tree geometry and size classes confirmed |
| Feb 26, 2027 (Brief) | UTCI falls where SI rises, block by block; engine configuration settled |
| Mar 31, 2027 (Brief) | E3 full runs for every strategy |
