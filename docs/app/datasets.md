# Dataset registry

Generated from `config/datasets.json` (as of 2026-12-05) by `scripts/render_datasets.py`;
edit the JSON, not this page. The same list appears in the app under *About the data*.
The `Plan ref` column is for matching each entry to the planning documents.

| Status | Meaning | Count |
|---|---|---|
| packaged | Real data in the v1.1 package, used as is | 10 |
| approximate | Stand-in built from real data until the proper source is fetched | 8 |
| synthetic | Made up so the tool runs end to end; replace before any real use | 5 |
| planned | Will be used; not wired in yet | 4 |
| candidate | Under discussion | 2 |

## Packaged

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Community district boundaries** `cd-boundaries` | NYC DCP, current | data/generative-canopy-community-districts.geojson (from DCP nycd) | district outline; canopy % denominator; 300 m buffer AOI | meta.json boundary | Land area taken as the boundary area; water inside the boundary is not subtracted. |  |
| **Building footprints with roof heights** `building-footprints` | NYC OTI, live, Oct 2026 | NYC Open Data 5zhs-2jue, vectors_<cd>.gpkg layer building_footprints | 3D buildings; building shadows (synthetic shade); ground mask; heat surface mix | buildings.json | height_roof is roof height above ground in feet; missing heights default to 8 m. Real shade should come from the 2021 DSM via the Technion model. |  |
| **Sidewalk polygons** `planimetric-sidewalk` | NYC OTI Planimetric Database, 2022 imagery, updated Apr 2024 | NYC Open Data 52n9-sdep, layer planimetric_sidewalk | sidewalk shade cells (2 m); street-tree candidate sites | ground.json; sidewalk.u32 | Block-level polygons; shade is reported per 2 m cell, not per segment. |  |
| **Roadbed polygons** `planimetric-roadbed` | NYC OTI Planimetric Database, 2022 imagery, updated Apr 2024 | NYC Open Data i36f-5ih7, layer planimetric_roadbed | map ground; heat surface mix (road share) | ground.json |  |  |
| **Public plazas** `planimetric-public-plazas` | NYC DCP planimetrics, Jun 2025 | DCP ArcGIS, layer planimetric_public_plazas | pedestrian ground counted with sidewalks | ground.json |  |  |
| **MapPLUTO tax lots** `mappluto` | NYC DCP, 2026 (26v2) | MapPLUTO 26v2, layer mappluto | land control (who plants); yard and lot candidate sites; schools, NYCHA, institutions, shopping streets (approximate) | lots.json | OwnerName is read only for public and institutional lots; private owner names never enter app data. |  |
| **LION street centerlines** `lion` | NYC DCP, current at fetch (Oct 2026) | DCP ArcGIS LION, layer lion_streets | street candidate sites (curb lines); synthetic bus stops and subway entrances; shopping streets |  | FeatureTyp 1 includes subway and rail lines; elevated and underground are not distinguished here. |  |
| **Parks properties** `parks-properties` | NYC Parks, live, Oct 2026 | NYC Open Data enfh-gkve, layer parks_properties | park land (streets and parks); playgrounds (approximate); heat surface mix (green share) | ground.json |  |  |
| **Street and park tree points** `forestry-tree-points` | NYC Parks Forestry (ForMS 2.0), snapshot Oct 2026 | NYC Open Data hn5i-inap, tpstructure = Full | keeps new street-tree sites away from existing trees |  |  |  |
| **Tree canopy, crowns and tree points 2021** `tnc-canopy-2021` | The Nature Conservancy / UVM Spatial Analysis Lab, lidar May 2021 | Zenodo 10.5281/zenodo.14053441, tree_canopy_2021_<cd>.gpkg | today's canopy % and canopy map; today's trees in 3D (height, radius); baseline tree shade | trees.json | Crowns under 8 ft are not mapped. Attribution and share-alike apply to anything derived; the app shows the credit. |  |

## Approximate

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **School locations** `schools` | NYC Public Schools (LCGMS) or DCP facilities database,  | MapPLUTO building class W* for now; candidate: School Point Locations, NYC Open Data jfju-ynrr (verify), via scripts/fetch_priority_places.py | priority component: sensitive uses (schools) | places.json | Building class W includes private and higher-ed buildings. |  |
| **Public housing developments** `nycha` | NYCHA,  | MapPLUTO lots owned by NYC Housing Authority for now; candidate: NYCHA Public Housing Developments, NYC Open Data phvi-damg (verify), via scripts/fetch_priority_places.py | priority component: public housing; land control: NYCHA campuses | places.json; lots.json | Misses NYCHA land held under other owner names (e.g. some PACT/RAD conversions). |  |
| **Clinics, hospitals and libraries** `health-libraries` | NYC DCP (MapPLUTO for now),  | MapPLUTO building classes I (hospitals and health), N (homes for the aged and others) and P8 (libraries); to be replaced by the DCP Facilities Database (child care, senior centers, nursing homes, hospitals, clinics, shelters, libraries) | priority component: sensitive uses | places.json | Lots, not entrances, and no capacities. The Brief counts entrances within 50 m from the Facilities Database. |  |
| **Residents at home** `residential-units` | derived from NYC DCP MapPLUTO,  | MapPLUTO UnitsRes: lots in each district's top quarter by residential units | priority component: residents at home | lots.json; sidewalk_near.u8 | The Brief's method is units summed over the lots fronting each sidewalk segment, times the district's average household size, as a percentile. This cut is a stand-in until Technion's sidewalk segments are in. |  |
| **Hard-to-cool housing** `hard-to-cool-housing` | derived from NYC DCP MapPLUTO,  | MapPLUTO building classes A, B and C (one- and two-family homes and walk-ups) built before 1970 | priority component: hard-to-cool housing | lots.json; sidewalk_near.u8 | A labeled proxy: the Housing and Vacancy Survey supports this only at sub-borough scale. |  |
| **Playgrounds** `playgrounds` | NYC Parks,  | parks_properties typecategory Playground / Jointly Operated Playground | overlay in the Priorities view (feeds no priority component) | places.json | Schoolyards to Playgrounds sites and NYCHA play areas are not included. |  |
| **Shopping streets** `shopping-streets` | derived,  | LION segments fronted by retail lots in MapPLUTO | overlay in the Priorities view (feeds no priority component) | places.json | Alternatives to discuss: DCP commercial overlays, SBS business improvement districts, storefront registry. |  |
| **Canopy targets** `canopy-targets` | NYC Urban Forest Plan (Apr 2026), 2026 | config/app.json districts[].target | default canopy target per district | config.json | Citywide 30% by 2040 used for every district; whether the plan sets district targets is unverified (nyc.gov blocked from the cloud session). |  |

## Synthetic

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Bus stops** `bus-stops` | MTA (GTFS or bus stop shapefile),  | candidate: MTA Bus Stops, data.ny.gov 2ucp-7wg5 (ID from the data.gov catalog; verify). Fetch with scripts/fetch_priority_places.py | priority component: time exposed (bus stops) | places.json | Placeholder points along wide streets every ~300 m. Needs the real stops: blocked from the cloud session. |  |
| **Subway entrances** `subway-entrances` | MTA / NYC Open Data,  | candidate: MTA Subway Entrances and Exits, data.ny.gov i9wp-a4ja (verify). Fetch with scripts/fetch_priority_places.py | priority component: time exposed (subway entrances) | places.json | Placeholder points along LION subway lines every ~800 m. |  |
| **Older adult centers** `older-adult-centers` | NYC Aging (DFTA) providers,  | candidate: NYC Aging contracted providers, NYC Open Data cqc8-am9x, older adult center rows (verify; may hold addresses only). Fetch with scripts/fetch_priority_places.py | priority component: sensitive uses (older adult centers) | places.json | Placeholder: a seeded random sample of institutional lots. |  |
| **Street tree planting spaces** `planting-spaces` | NYC Parks Forestry,  | candidate: Forestry Planting Spaces, NYC Open Data 82zj-84is (verify). Fetch with scripts/fetch_priority_places.py | street candidate sites ('Fill planned street tree sites') |  | Street sites are generated along curb lines for now. Needs the real planting spaces: blocked from the cloud session. |  |
| **Typical mature tree dimensions** `tree-sizes` | U.S. Forest Service (e.g. Urban Tree Database),  | config/app.json treeSizes | new tree crowns and shadows |  | Three placeholder size classes until the species and size list is chosen. |  |

## Planned

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **DSM and DTM 2021, 50 cm** `dsm-dtm-2021` | NYC OTI lidar via NYS ITS; gridded in this repo, May 2021 | dsm_2021_50cm_m_<cd>.tif, dtm_2021_50cm_m_<cd>.tif | input to the Technion shade model |  | Not used by the synthetic shade, which uses footprint heights instead. |  |
| **Land cover 2021, 6 inch** `landcover-2021` | TNC / UVM, 2021 | landcover_2021_6in_<cd>.tif | heat surface mix (should replace the polygon approximation) |  |  |  |
| **Shade model outputs** `technion-shade` | Technion BDAR lab,  | S3 inbox/technion/ drops (docs/app/shade-drop-contract.md) | baseline shade; per-site shade footprints | shade_base.u8 | Synthetic geometric shade stands in until the first drop. |  |
| **Felt heat simulations** `infrared-heat` | Infrared.City,  | Infrared.City API (precompute only, quota-guarded) | baseline and preset heat; training data for the heat surrogate | heat_base.u8 | A synthetic stand-in function produces heat until the API is wired. |  |

## Candidate

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Environmental Justice Areas** `ej-areas` | NYC Mayor's Office of Climate and Environmental Justice,  | to discuss | possible equity weighting or display |  | The landing page cites EJ-area canopy figures; not used by the tool yet. |  |
| **Heat Vulnerability Index** `heat-vulnerability` | NYC DOHMH,  | to discuss | possible priority weighting |  |  |  |
