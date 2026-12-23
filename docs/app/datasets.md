# Dataset registry

Generated from `config/datasets.json` (as of 2026-12-21) by `scripts/render_datasets.py`;
edit the JSON, not this page. The same list appears in the app under *About the data*.
The `Plan ref` column is for matching each entry to the planning documents.

| Status | Meaning | Count |
|---|---|---|
| packaged | Real data in the v1.1 package, used as is | 12 |
| fetched | Real data read from its source when the tool's data is built; not in the package | 9 |
| derived | Computed here from packaged data | 1 |
| approximate | Stand-in built from real data until the proper source is fetched | 9 |
| synthetic | Made up so the tool runs end to end; replace before any real use | 3 |
| planned | Will be used; not wired in yet | 3 |
| candidate | Under discussion | 1 |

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
| **Parks properties** `parks-properties` | NYC Parks, live, Oct 2026 | NYC Open Data enfh-gkve, layer parks_properties | park land (streets and parks); playgrounds (approximate); heat surface mix (green share); surrounding city (parks outside the district) | ground.json; context.json | Parks outside the district and its 300 m buffer are read from the live dataset when the tool's data is built, not from the package. |  |
| **Street and park tree points** `forestry-tree-points` | NYC Parks Forestry (ForMS 2.0), snapshot Oct 2026 | NYC Open Data hn5i-inap, tpstructure = Full | keeps new street-tree sites away from existing trees; which sizes of tree new planting is taken to be: the mix NYC Parks planted in each district since 2016 |  | The same mix is used for yards, lots and paved ground, for want of better evidence. |  |
| **Tree canopy, crowns and tree points 2021** `tnc-canopy-2021` | The Nature Conservancy / UVM Spatial Analysis Lab, lidar May 2021 | Zenodo 10.5281/zenodo.14053441, tree_canopy_2021_<cd>.gpkg | today's canopy % and canopy map; today's trees in 3D (height, radius); baseline tree shade | trees.json | Crowns under 8 ft are not mapped. Attribution and share-alike apply to anything derived; the app shows the credit. |  |
| **Tree canopy change 2017 to 2021, 6 inch** `tnc-canopy-change` | The Nature Conservancy / UVM Spatial Analysis Lab, lidar May 2017 and May 2021 | Zenodo 10.5281/zenodo.14053441, canopy_change_2017_2021_6in_<cd>.tif | today's trees in 2040: canopy gained and lost on each kind of land (config/baseline.json); the simulated 2040 size of today's crowns, which shade and heat are computed from | trees_then.json; shade_then.u8 | Gain and loss include lidar noise, crown edges that moved and pruning, so net change is reliable and a loss rate is not a tree-removal rate. One four-year interval sets the rates. |  |
| **Land cover 2021, 6 inch** `landcover-2021` | TNC / UVM, 2021 | landcover_2021_6in_<cd>.tif | which lot sites stand on paved ground (the Paved ground switch); heat surface mix (planned: should replace the polygon approximation) |  | Read at 4 ft from the raster's overviews. Class 7, other impervious, counts as paved: parking lots, paved yards and driveways, not roads or buildings. |  |

## Fetched

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Borough boundaries (water areas excluded)** `borough-boundaries` | NYC DCP, live at build (Dec 2026) | NYC Open Data gthc-hcne | surrounding city (land outside the district) | context.json | Shown as flat light-gray context only, simplified to about 10 m. Land outside the five boroughs is not shown. |  |
| **Street centerlines (CSCL)** `street-centerline` | NYC OTI, live at build (Dec 2026) | NYC Open Data inkn-q76z, rw_type 1, 2, 3 and 9 (streets, highways, bridges, ramps) | surrounding city (streets within 3.5 km of the district) | context.json | Shown as thin gray lines that fade with distance. Not used for any figure; the district's own streets come from LION and the roadbed polygons. |  |
| **Street tree planting spaces** `planting-spaces` | NYC Parks Forestry, updated through Jul 2026 (fetched Dec 8, 2026) | Forestry Planting Spaces, NYC Open Data 82zj-84is, rows tagged to each district's community board. Fetch with scripts/planting_land.py --fetch | street-tree sites: every street space Parks records as Empty (the Street trees switch) |  | Only spaces Parks already records. New tree pits cut into sidewalks that have none are not counted. Status Empty - DNP (do not plant) is left out. |  |
| **Tree growth equations (Urban Tree Database)** `urban-tree-database` | USDA Forest Service, street trees measured in Queens in 2005; January 2020 release | McPherson, van Doorn and Peper (2016), PSW-GTR-253; data doi:10.2737/RDS-2016-0005, table TS6, Northeast region. Copied into config/growth.json by scripts/growth_inputs.py | crown width and height of each new tree in 2040, from its trunk diameter |  | Four size classes, each the average of two or three species. Street trees in Queens stand in for every kind of site. Trunks are taken to gain 0.7 cm a year, the mean measured on NYC street trees (Mailloux et al. 2024), chosen as the cautious rate: trees NYC Parks planted in the three districts measured 1.0 cm a year. |  |
| **Heat Vulnerability Index** `heat-vulnerability` | NYC DOHMH, fetched Dec 9, 2026 | Heat Vulnerability Index Rankings by ZIP code area (ZCTA 2020), NYC Open Data 4mhf-duep; ZIP code areas from Modified ZCTA boundaries, pri4-ifjk. Fetch with scripts/build_jump_to.py --fetch | the Jump to list: each neighborhood's index, 1 to 5, carried from ZIP code areas by area | config.json (jumpTo) | Ranked by ZIP code area, not neighborhood: a neighborhood's value is the area-weighted average, rounded. Not used as a priority weight. |  |
| **Neighborhood Tabulation Areas 2020** `nta-2020` | NYC DCP, 2020 boundaries (fetched Dec 9, 2026) | NYC Open Data 9nt8-h7nd; tree cover per NTA from TNC Practical Canopy 2026 summary tables. Fetch with scripts/build_jump_to.py --fetch | the Jump to list: residential neighborhoods at least 30% inside the district, least tree cover first | config.json (jumpTo) | Tree cover is TNC's 2021 figure for the whole neighborhood, which may reach past the district. |  |
| **Subway stations** `subway-stations` | MTA, fetched Dec 9, 2026 | MTA Subway Stations, data.ny.gov 39hk-dx4f. Fetch with scripts/build_jump_to.py --fetch | the Jump to list: stations inside the district, most lines first, a station complex once | config.json (jumpTo) | Daytime routes only. |  |
| **Subway lines** `subway-lines` | MTA, updated Dec 2025 (fetched Dec 10, 2026) | MTA Subway Service Lines, data.ny.gov s692-irgq. Fetched by scripts/build_context.py | faint subway lines behind the opening map and the district maps | subway.json; context.json | Scenery for finding your way. Not used for any figure. Includes the Staten Island Railway. |  |
| **Pedestrian plazas** `dot-pedestrian-plazas` | NYC DOT, as packaged | DOT Pedestrian Plazas, layer dot_pedestrian_plazas in each district package | the Jump to list: plazas inside the district (with the district's largest parks, from Parks properties) | config.json (jumpTo) |  |  |

## Derived

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Practical Canopy for New York City, 2026 release** `tnc-practical-canopy-2026` | The Nature Conservancy (Treglia and Leu), 2026 (canopy and land cover 2021) | Zenodo record 22117856: spatial layer (GeoPackage) and summary tables. Clipped and turned into tree sites by scripts/planting_land.py | lot, park and median tree sites: TNC's plantable ground, every spot a tree could stand, spaced by the placement engine (Public land, Backyards and businesses switches); paved-ground sites: paved ground on lots at least 14 ft wide that TNC puts no canopy over (the Paved ground switch) |  | TNC maps area of potential canopy, not tree sites; the sites are placed here at a fixed spacing with a 27 ft crown. TNC counts nothing that needs depaving: the paved-ground sites are ours. Non-commercial license. |  |

## Approximate

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **School locations** `schools` | NYC Public Schools (LCGMS) or DCP facilities database,  | MapPLUTO building class W* for now; candidate: School Point Locations, NYC Open Data jfju-ynrr (verify), via scripts/fetch_priority_places.py | priority component: sensitive uses (schools) | places.json | Building class W includes private and higher-ed buildings. |  |
| **Public housing developments** `nycha` | NYCHA,  | MapPLUTO lots owned by NYC Housing Authority for now; candidate: NYCHA Public Housing Developments, NYC Open Data phvi-damg (verify), via scripts/fetch_priority_places.py | priority component: public housing; land control: NYCHA campuses | places.json; lots.json | Misses NYCHA land held under other owner names (e.g. some PACT/RAD conversions). |  |
| **Clinics, hospitals and libraries** `health-libraries` | NYC DCP (MapPLUTO for now),  | MapPLUTO building classes I (hospitals and health), N (homes for the aged and others) and P8 (libraries); to be replaced by the DCP Facilities Database (child care, senior centers, nursing homes, hospitals, clinics, shelters, libraries) | priority component: sensitive uses | places.json | Lots, not entrances, and no capacities. The Brief counts entrances within 50 m from the Facilities Database. |  |
| **Residents at home** `residential-units` | derived from NYC DCP MapPLUTO,  | MapPLUTO UnitsRes: lots in each district's top quarter by residential units | priority component: residents at home | lots.json; sidewalk_near.u8 | The Brief's method is units summed over the lots fronting each sidewalk segment, times the district's average household size, as a percentile. This cut is a stand-in until Technion's sidewalk segments are in. |  |
| **Playgrounds** `playgrounds` | NYC Parks,  | parks_properties typecategory Playground / Jointly Operated Playground | overlay in the Priorities view (feeds no priority component) | places.json | Schoolyards to Playgrounds sites and NYCHA play areas are not included. |  |
| **Shopping streets** `shopping-streets` | derived,  | LION segments fronted by retail lots in MapPLUTO | overlay in the Priorities view (feeds no priority component) | places.json | Alternatives to discuss: DCP commercial overlays, SBS business improvement districts, storefront registry. |  |
| **Crown used to space new trees (27 ft)** `tree-sizes` | The Nature Conservancy, Practical Canopy,  | config/app.json treeSizes | how far apart new trees stand |  | Used for spacing only. The crown that is drawn and counted is each tree's size in 2040, from the growth equations below. |  |
| **Survival of planted city trees** `tree-survival-studies` | Published studies,  | Lu et al. (2010), NYC street trees; Hilbert et al. (2019); Roman, Battles and McBride (2014), yard trees in Sacramento. Rates in config/growth.json | the chance a new tree is alive in 2040, by the kind of site |  | 5% of trees die each year for five years, then 2%, adjusted by the kind of site. The rates are as quoted in the project's alignment plan; the papers were not re-read. Yard rates come from another city. A tree that dies is taken to be replaced the next year on every kind of site, which is generous for private land. |  |
| **Canopy targets** `canopy-targets` | NYC Urban Forest Plan (Apr 2026), 2026 | config/app.json districts[].target | default canopy target per district | config.json | Citywide 30% by 2040 (plan p. 15) used for every district. The plan sets no target for a community district, a neighborhood or a borough (checked Dec 8, 2026). |  |

## Synthetic

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Bus stops** `bus-stops` | MTA (GTFS or bus stop shapefile),  | candidate: MTA Bus Stops, data.ny.gov 2ucp-7wg5 (ID from the data.gov catalog; verify). Fetch with scripts/fetch_priority_places.py | priority component: time exposed (bus stops) | places.json | Placeholder points along wide streets every ~300 m. Needs the real stops: blocked from the cloud session. |  |
| **Subway entrances** `subway-entrances` | MTA / NYC Open Data,  | candidate: MTA Subway Entrances and Exits, data.ny.gov i9wp-a4ja (verify). Fetch with scripts/fetch_priority_places.py | priority component: time exposed (subway entrances) | places.json | Placeholder points along LION subway lines every ~800 m. |  |
| **Older adult centers** `older-adult-centers` | NYC Aging (DFTA) providers,  | candidate: NYC Aging contracted providers, NYC Open Data cqc8-am9x, older adult center rows (verify; may hold addresses only). Fetch with scripts/fetch_priority_places.py | priority component: sensitive uses (older adult centers) | places.json | Placeholder: a seeded random sample of institutional lots. |  |

## Planned

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **DSM and DTM 2021, 50 cm** `dsm-dtm-2021` | NYC OTI lidar via NYS ITS; gridded in this repo, May 2021 | dsm_2021_50cm_m_<cd>.tif, dtm_2021_50cm_m_<cd>.tif | input to the Technion shade model |  | Not used by the synthetic shade, which uses footprint heights instead. |  |
| **Shade model outputs** `technion-shade` | Technion BDAR lab,  | S3 inbox/technion/ drops (docs/app/shade-drop-contract.md) | baseline shade; per-site shade footprints | shade_base.u8 | Synthetic geometric shade stands in until the first drop. |  |
| **Felt heat simulations** `infrared-heat` | Infrared.City,  | Infrared.City API (precompute only, quota-guarded) | baseline heat; heat for every stored setting (16 per district) | heat_base.u8 | A synthetic stand-in function produces heat until the API is wired. |  |

## Candidate

| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |
|---|---|---|---|---|---|---|
| **Environmental Justice Areas** `ej-areas` | NYC Mayor's Office of Climate and Environmental Justice,  | to discuss | possible equity weighting or display |  | The landing page cites EJ-area canopy figures; not used by the tool yet. |  |
