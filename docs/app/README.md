# Generative Canopy planning tool

A map tool for comparing tree-planting strategies in Bronx CD 2, Brooklyn CD 5 and Queens CD 4 by
the shade and heat relief they would deliver. You pick a district and switch on any combination of
four kinds of land: street trees; public land; backyards and businesses; paved ground. Each switch
plants every plantable site of its kind. The citywide 30% canopy goal is a yardstick the tool measures each
combination against, not a stopping point. Three priorities (Homes; Schools and care; Bus stops
and busy sidewalks) are the same for everyone: they set which sidewalks the Priorities step reports
on and count a little toward the order it suggests starting in. The tool shows where trees would
go, sidewalk shade hour by hour from 8 AM to 5 PM, where it gets cooler, and who would have to
plant. Every setting is built ahead and stored; nothing is computed when a control moves.
[ui-rescope.md](ui-rescope.md) records the design locked on Dec 8, 2026, and the change to switches
made later that day.

**Status: scaffolding.** The geometry is real: buildings, sidewalks, roads, parks, lots and today's
canopy. Since Dec 9 so are the tree sites: NYC Parks' empty street-tree spaces and sites placed on
The Nature Conservancy's plantable ground and on wide paved ground ([Planting sites](#planting-sites)).
The results are not. Priority places, shade and heat are synthetic or approximate (see
[datasets.md](datasets.md)), and the app always shows a banner saying so.

- [How it works](#how-it-works)
- [Decisions so far](#decisions-so-far)
- [Repository layout](#repository-layout)
- [Run it locally](#run-it-locally)
- [Deploy from your laptop](#deploy-from-your-laptop)
- [Operating it](#operating-it)
- [What is synthetic](#what-is-synthetic)
- [Open questions](#open-questions)

Related pages:

- [WAITING-ON-YOU.md](WAITING-ON-YOU.md): the steps that need you.
- [datasets.md](datasets.md): the dataset registry.
- [technion-integration.md](technion-integration.md): proposed split of work and exchanges with Technion (draft).
- [shade-drop-contract.md](shade-drop-contract.md): the file format for the Technion lab.
- [HANDOFF.md](HANDOFF.md): state of the repo session on Dec 8, 2026, for the session that keeps the Brief and deck.
- [heat-model.md](heat-model.md): Infrared.city costs, and the heat runs for every setting.
- [known-issues.md](known-issues.md): the review of Dec 7, 2026, with what to fix before sharing the tool.
- [ui-rescope.md](ui-rescope.md): the design locked on Dec 8, 2026, and the change to switches made later that day.
- [growth-model.md](growth-model.md): growth and survival of new trees at 2040. On since results `r10` (Dec 21, 2026); with the owner's three decisions and a comparison with the fixed rule it replaced.
- [`app/public/methodology.html`](../../app/public/methodology.html): the methodology page, served with the tool at `/methodology.html` and linked from About the data. Every method, assumption and source in plain words, for readers outside the team. Started Dec 22, 2026. **Change it in the same commit as any change to a method, a setting in `config/` that moves results, or a source.** Plain HTML, no script (the site's content rules allow none inline).
- [cost-model.md](cost-model.md): what the new trees would cost to plant, replace and care for through 2040, and who would pay. On since results `r16` (Dec 22, 2026); shown as a low-to-high range, with the price of opening paved ground a marked stand-in.
- [todays-trees-model.md](todays-trees-model.md): what happens to today's trees by 2040, from the canopy change measured 2017 to 2021, and the simulated map of their crowns that shade and heat use. On since results `r14` (Dec 22, 2026); since `r15` trees new between the surveys are left out as measured, the map is drawn tree by tree along the published growth curves, and a comparison with published rates is stored and shown.

## How it works

```
                        https://<staging domain>   (unlisted, noindex, shared password)
                                        │
                      CloudFront (PriceClass_100, HTTP/2+3, password check, security headers, CSP)
        ┌──────────────────────┬────────┴─────────────┐
        │ /  /assets/*         │ /data/*  /results/*  │
        ▼                      ▼                      │
   S3 app bucket          S3 data bucket ◄────────────┘
   (React build)          (district files, prebuilt results)
                                 ▲
                                 └── scripts/deploy_app.sh uploads build/app-data from a laptop,
                                     after canopy precompute builds every setting
```

The stack has no API, runs no code but the password check, and computes nothing for visitors. The function that
ingested a Technion raster drop on upload was taken out on Dec 8, 2026, because nothing used it; a
drop is ingested on a laptop instead ([Operating it](#operating-it)).

**A scenario is identified by its content.** A setting is a district and four switches (`street`,
`public`, `private`, `paved`), each 0 or 1. Every input is a discrete choice, so nothing is rounded: 2⁴ = 16
settings per district, 48 in all. One of them, nothing switched on, is the district today. The
priorities are not part of a setting. The browser checks the setting and hashes it together with `resultsVersion`
(SHA-256 of canonical JSON, first 16 hex characters). The pipeline computes the same hash in Python
(`scenario.py`). A shared test-vector file, `pipeline/tests/data/scenario_vectors.json`, keeps the
TypeScript and Python versions in step.

**Stored results only.** Every setting is built ahead by an operator (`canopy precompute`;
`canopy prebuild` only fills gaps). The browser asks for `results/<hash>/summary.json` and the
files next to it, which are static, immutable and cached at the edge. Nothing a visitor does starts a computation. If
a setting has not been built, the app says "This combination has not been built yet." For
development, `uv run canopy serve --on-demand` lets the local server build a missing setting when
the app asks for it (`config/app.json → delivery.onDemand`, which must stay false in any deployed
copy). The public stack in `infra/app` has no on-demand route: it was removed on Dec 8, 2026
([known-issues.md](known-issues.md), issue 1).

**From switches to planting locations** (`pipeline/src/canopy_pipeline/select.py`):

1. Each switch plants one kind of land (`strategies[].tier`, one of `landTiers`): street sites,
   public land, private land, or paved ground. The first three are by who controls the land and
   plant open ground only. A lot site that stands on pavement belongs to paved ground whatever
   its owner: land cover 2021, class 7 (other impervious: parking lots, paved yards), where the
   pavement is at least `siting.pavedMinWidthM` wide. Who would plant still follows the owner.
2. Only sites inside the district line are eligible; no tree is placed or counted in the 300 m
   buffer around it. The buffer is there because its buildings and trees shade sidewalks inside;
   the app draws it pale and the district line bold.
3. One pass per district decides where every tree would stand, over all four kinds of land in the
   fixed order street, public, private, paved. Sites are taken best score first, with a minimum spacing
   and a cap per lot, and a site is skipped if less than a quarter of its crown would be new
   canopy. The score is the same for every kind of land and for everyone:
   - the new shade it would cast on sidewalks that are sunny today;
   - how hot its surroundings are today;
   - how close it is to the three priorities, counted equally.
4. A switch then takes every tree of its kind from that pass. A tree stands in the same place
   whichever other switches are on, so a combination is exactly its switches added together.
   Nothing stops at the 30% goal; `summary.json` reports how far the combination gets
   (`goal`), what each switch adds on its own and what all four reach (`parts`).
5. Where to start: a setting's trees are ranked by the same score and cut into four equal bands
   (`startOrder.bands`; `sites.json` → `start`, 0 = first). The Priorities step colors the new
   trees by band. The tool models no budget limit and no planting schedule, so this is an order, not a schedule.

This illustrates what a strategy implies. It does not choose planting sites.

**Placement, shade and heat are separate engines.** `config/app.json → engines` picks the engine that builds
every stored setting (`precompute`) and another used only by the dev server's `--on-demand` mode
(`interactive`). Every stored setting is a full run; there is no estimated heat:

| Step | Engine | What it is | Where |
|---|---|---|---|
| select | `switches-v1` | The tool's placement engine: land tiers in order, best site score first, under the siting rules. `unranked-v0` is the same pass with no score, a floor to compare against | `placement/engines.py`, [API](placement-api.md) |
| shade | `geometric` | Stand-in: building and crown shadows cast from the sun position on the 2 m grid | `shade/geometry.py` |
| shade | `technion-drop` | Hourly shade rasters from the lab, if they share them. Built before we saw Technion's calculator; the main route is now their street tables ([technion-integration.md](technion-integration.md)), which still needs an engine | `shade/technion.py`, [contract](shade-drop-contract.md) |
| heat | `standin` | Stand-in for Infrared.city: surface mix and sun exposure on a 10 m grid | `heat/__init__.py` |
| heat | `infrared` | Infrared.city standard UTCI (`thermal-comfort-index`) through their Python SDK, precompute only. Wired for quota and key handling; the request mapping is still to write ([SDK docs](https://infrared.city/docs/sdk/)) | `heat/__init__.py` |

**A shade engine is ours to add.** Technion's indices (SI and SAI) cover streets and sidewalks
only, so the tool needs its own engine to project shade in the 3D model across each whole district,
including parks, yards, campuses and lots. The `geometric` stand-in is the starting point: it already
casts building and crown shadows over the whole 2 m grid for each hour. What it lacks:

- It keeps hourly shade for sidewalk cells only (`ShadeResult.sw_after`). Elsewhere it keeps just the
  mean change over the heat window. The engine has to store hourly shade for all ground.
- The app draws shade on sidewalks only. It needs a shade layer over the whole 3D scene.
- Its crown model is two fixed numbers (`crownShadeFactor`, `crownBaseFraction`), not yet checked
  against Technion's SI and SAI on streets.

Decided Dec 7, 2026 ([technion-integration.md](technion-integration.md), "What UTH proposes"). Only
the hours are in the code so far:

- **Start from today's hourly shade and add each new crown's shadow** (`after = 1 - (1 - today)(1 -
  new)`, which the stand-in already does). Today's shade comes from Technion's hourly maps once they
  arrive, through the baseline half of the `technion-drop` engine; our building shadows until then.
- **Hours are 8 AM to 5 PM**, the ten hours Technion's SAI counts. Done: `config/app.json` has 8 to
  17, and the heat window is 1 to 5 p.m., a placeholder until the Infrared.city time period is set.
- **Figures of record are built in the pipeline and stored; the browser draws the shadows** and
  totals a selection. The app has the sun position (`app/src/lib/sun.ts`) but no shadow stamping yet.
  Hourly shade then stops being stored per setting: about 0.3 MB a setting in place of about 5 MB
  (one Brooklyn CD 5 setting, synthetic data).
- **On streets the tool shows Technion's SI and SAI**, not a figure from this engine. The engine's
  own figures carry their own names.

Still open: resolution in the browser (2 m proposed), the size and shape of new crowns, flat ground
or terrain.

**Paid calls are fenced.** Only operator-started precompute runs set `allowPaid`; the dev server's
on-demand builds never do. Each Infrared call first takes one unit from a monthly ledger (DynamoDB in AWS, a local
file otherwise). `infrared.monthlyCallBudget` is 0 by default, which blocks every call. The key is
read at call time from SSM Parameter Store (`/generative-canopy/infrared/api-key`) and is never
kept in code, config or results.

**The browser does the rendering.** It uses MapLibre with no tile host, plus deck.gl layers drawn
in a local meter frame around each district. The district files store coordinates as integer
decimeters in that frame. Sidewalk shade (2 m) and heat (10 m) arrive as byte arrays and are
painted into textures, so moving the hour scrubber needs no network. The sidewalk polygons are
drawn with the shade texture as their color, so shade follows the true sidewalk outlines at any
zoom; heat is still drawn as 10 m cells. Around each district the surrounding city (land, parks
and street centerlines from NYC Open Data, `context.json`) is drawn flat in light gray, with the
subway lines (MTA) faint over it and through the district, under the results; it carries no figures.
The screen has:

- an empty start: the tool opens on a flat citywide map of the five boroughs with the three pilot
  districts to click (`data/v1/overview.json`, written by `build_app_data.py`) over faint subway lines
  (`data/v1/subway.json`, written by `build_context.py`), no district chosen
  and no switch on. The results panel lists the two steps (choose a district, choose where to
  plant) and ticks each once it is done, in either order: a switch turned on first is kept for the
  district chosen next. No result layer and no "Hold to see today" until both are done. A link
  with a district in it opens on that district;
- one 3D, Tree Folio style view of a chosen district (there is no plan view);
- the choices on the left: district, a Jump to list (about a dozen places per district, from
  `config/jump_to.json`, built by `scripts/build_jump_to.py`), the four switches, and "Clear choices
  and start a new scenario" (back to the empty start; dimmed until something is chosen);
- the results on the right, for the whole district or the part in view (a switch at the top;
  In view needs the map zoomed in): one sentence on how many trees, then five topics that are also
  the map views (Tree cover, Shade, Priority places, Heat, Who would plant). Tree cover is open
  first; one topic is open at a time, with only its own figure, legend and controls, and a
  "Detailed outcomes" link that opens that panel at the topic's own part. Each topic has its own
  color (heading, rule and tint), and a closed topic's heading shows its finding ("10% → 12%",
  "2 °F cooler", "43% Institutions and business owners"). Tree cover holds the yardstick (today,
  this setting, and the citywide goal; never what other switches would add) with a key under it;
  pointing at a part of the bar or a row of the key picks out the two. Its map view is the trees
  alone, today's in gray and the new ones in green. A share is given the way tree
  cover is: the two shares as the figure ("33% → 36%") and the change in points under it
  ("3 points more than today"), never as a percent increase. Shade, priority places and heat all
  use the afternoon window (1 to 5 p.m.), the same figures as Detailed outcomes. Heat is in whole
  °F, with the same words in the topic and the tables; a change under `heatDisplay.aboutTheSameC`
  reads "under 1 °F cooler";
- today's trees are gray in every topic once new trees are on the map (always in Who would
  plant), and green while nothing is planted or today is held;
- Shade: sidewalk in sun and shade with the new trees, the newly shaded sidewalk in its own color,
  today's trees gray and the new ones green, see-through. The map shows one hour; the hour slider
  (8 AM to 5 PM) is under a closed "The map shows 4:00 PM. Change the hour" in the topic, with
  that hour's share beside it;
- Heat: blue where the street feels cooler with the new trees, deeper blue the cooler (changes under
  `heatDisplay.aboutTheSameC` left out; full blue at `changeScaleC`, labelled as the coolest
  spots because the scale is for single cells and runs well past the averages), today's trees gray
  and the new ones green, see-through. While today is held (or with nothing switched on) it shows
  today's felt-heat surface instead, cool blue to hot red, with its own legend;
- Who would plant: the new trees colored by the kind of land (the land itself is not tinted),
  led by who would plant the most. The bars have one row per planter (`whoGroups[].who`): groups
  that share a planter are added together, so NYC Parks is one row with its streets and parks
  split under it. Group names and colors are read from the config, not from stored results;
- on a phone (up to 900 px wide): the map pinned to the top 45% of the screen, and under it a
  Choices | Results switch that shows one panel at a time, so the map and the results are seen
  together. The banner and "Hold to see today" sit on the map; the data credit starts closed
  behind its "i" button;
- one "Hold to see today" control for comparing with the district as it is (hold it, or tap once
  to keep today on until the next tap; space bar on a keyboard);
- a Detailed outcomes panel with the exact figures; About the data holds the assumptions and
  sources;
- six who-would-plant groups on the map (`whoGroups`); the ten land types (`whoPlants`) are in
  About the data.

The URL hash carries the full state, so any view can be shared as a link.

## Decisions so far

| Decision | Choice | Why |
|---|---|---|
| Staging address | Its own CloudFront distribution and stack, on a custom domain since Dec 10, 2026 (`STAGING_DOMAIN`) | Leaves the landing page and its stack alone |
| Access | The landing page's shared password (since Dec 10, 2026), `noindex` header and meta tag | One login for partners to review both |
| Data | Real geometry and tree sites, synthetic shade, heat and priority places, permanent banner | The UI and pipeline can be judged now; shade and heat numbers can't |
| Infrastructure as code | CloudFormation (`infra/app/template.yaml`) | One template with no Lambda functions, deployed with `aws cloudformation deploy`; no SAM or Docker |
| Compute | Every setting built ahead, fully simulated and stored (16 per district, 48 in all). The public tool only reads stored files; the stack has no compute route | Keeps Infrared.city calls inside a budget you set, and no visitor can start a run |
| Technion shade | Proposed: the tool reads Technion's per-street tables and shade curves and applies them to each setting ([technion-integration.md](technion-integration.md)) | Their model stays theirs; nothing is called live |
| Frontend | React + TypeScript + Vite + MapLibre + deck.gl | 3D buildings and trees, binary layers, no tile server |
| Priorities | Three (Homes; Schools and care; Bus stops and busy sidewalks), the same for everyone, with no control. They gather four priority components (`priorityComponents`); the Brief's fifth, hard-to-cool housing, was dropped because no authority defines it. They set the sidewalks the Priorities step reports on ("sidewalk in shade near priority places") and a small part of the where-to-start order | A board's own weighting changed too little to justify 27 settings; one fixed reading keeps the headline comparable between districts (Dec 8, [ui-rescope.md](ui-rescope.md)) |
| Canopy strategies | Four switches, any combination: street trees; public land; backyards and businesses; paved ground (parking lots and paved yards on any lot, opened up and planted). Each plants every site of its kind. The citywide 30% goal (`districts[].canopyGoal`) is a yardstick shown on every setting, not a stopping point | Follows who would have to act, lets a board see what private land adds on its own, and does not pretend every district can reach 30% (Dec 8, [ui-rescope.md](ui-rescope.md)) |
| Time | Hourly scrubber, 8 AM to 5 PM on July 21; heat over 1 to 5 p.m. (placeholder) | The ten hours Technion's SAI counts (Dec 7) |
| Datasets | Registry in `config/datasets.json`, rendered to [datasets.md](datasets.md) and shown in the app | One list to compare against the plan |
| Heat engine | Infrared.city **standard UTCI**, one run per district for the afternoon heat window (1 to 5 p.m., a placeholder); Pro license (30,000 tokens a month, carried over to the end of the paid year) | Decided in the Product Brief. Standard UTCI is 10 tokens per 512 m tile: about 360 tokens for Bronx 2, 740 for Brooklyn 5 and 380 for Queens 4, so about 100 three-district runs by the end of May |
| Heat for every setting | All 15 settings with trees per district plus a baseline are fully simulated (proposed, to settle with the heat budget). The heat estimate trained on simulated runs is gone | 16 runs per district are few enough to simulate. Users never trigger an Infrared.city run. See [heat-model.md](heat-model.md) |

## Repository layout

```
app/                       React app (Vite). src/lib: hashing, sun, data loading, rasters;
                           src/state: store and URL; src/map: deck.gl layers; src/panels: UI
pipeline/                  Python package canopy_pipeline (numpy only at runtime)
  src/canopy_pipeline/     scenario, select, placement/ (placement engines and their rules), shade/,
                           heat/, run (the 4 steps), growth (new trees at 2040), baseline and baseline_map (today's trees at 2040: their canopy, and their crowns on the map), sites and landclass (the planting sites format
                           and the owner split), api, devserver, aws/handlers (Technion ingest
                           handler, not deployed), store (local folder or S3), cli
  tests/                   pytest; tests/data holds the hash test vectors shared with the app
  Dockerfile               arm64 Lambda image for the Technion ingest function (not deployed)
config/app.json            districts, switches, land tiers, priorities, engines, versions, design day
config/datasets.json       dataset registry
config/growth.json         the growth and survival model's settings and sources (growth-model.md)
config/costs.json          the cost model's prices and sources (cost-model.md)
infra/app/                 CloudFormation template for the tool's stack
scripts/planting_land.py   TNC Practical Canopy + Parks planting spaces → planting sites files (work/planting_land/out/)
scripts/check_planting_sites.py   checks a planting sites file against its format
scripts/build_app_data.py  v1.1 package + planting sites → district files (build/app-data/)
scripts/fetch_priority_places.py   real priority places from NYC Open Data / data.ny.gov
scripts/render_datasets.py config/datasets.json → docs/app/datasets.md
scripts/growth_inputs.py   USDA growth equations and the district class mix → config/growth.json
scripts/growth_check.py    the two growth curves against trees NYC Parks planted (writes nothing)
scripts/baseline_inputs.py canopy gained and lost 2017 to 2021 by kind of land → config/baseline.json
scripts/dev_setup.sh       data for a contributor's working copy: starter kit, or sources and a rebuild
scripts/deploy_app.sh      laptop deploy: inputs, build-data, results, stack, data, app
build/app-data/            local store, same layout as the S3 data bucket (gitignored)
```

Where outside work plugs in (data sources, the planting sites file, the placement engine) is in
[integration.md](integration.md). New contributors start at
[CONTRIBUTING.md](../../CONTRIBUTING.md).

## Run it locally

Requirements: [uv](https://docs.astral.sh/uv/) and Node 20 or newer.

```bash
uv sync
scripts/deploy_app.sh inputs                  # 6 GeoPackages from the v1.1 release (0.9 GB)
uv run python -I scripts/planting_land.py --fetch   # Parks' planting spaces (NYC Open Data), once
uv run python -I scripts/planting_land.py     # tree sites; needs TNC's release in work/tnc_practical_canopy_2026/
uv run python -I scripts/check_planting_sites.py   # the sites files against their format
uv run python scripts/build_app_data.py       # → build/app-data (about 2 minutes)
uv run python scripts/build_context.py        # the surrounding city and subway lines, from open data (needs the network once)
uv run canopy precompute                      # all 16 settings per district, 48 in all
uv run canopy prebuild                        # only fills gaps (missing or failed settings)
(cd app && npm ci && npm run build)
uv run canopy serve --app app/dist            # http://127.0.0.1:8787
```

With the stand-in engines, `precompute` for all three districts takes a few minutes;
`--district 305` builds one. Each setting stores about 1.5 to 5 MB uncompressed (Brooklyn 5 is the
largest), about 36 MB for all 24.

For frontend work, run `npm run dev` in `app/` next to `uv run canopy serve`. Vite proxies `/api`,
`/data` and `/results` to port 8787 (or to `CANOPY_DEV_API`). The server only serves stored files.
Start it with `--on-demand` to have it build a setting that is not stored yet, running the four
pipeline steps in a background thread (development only).

Tests:

```bash
uv run pytest -q pipeline                     # pipeline, placement and sites contracts, dev-server API, Technion ingest
(cd app && npm test && npm run typecheck)     # hashing parity, sun, rasters, URL state
uv run ruff check pipeline scripts
uv run python scripts/render_datasets.py --check
```

Other commands:

```bash
uv run canopy run '{"district":"202","strategies":{"street":1,"public":1}}'    # one setting
uv run canopy place --district 202                                            # placement engines side by side; stores nothing
uv run canopy growth --district 202                                           # the 2040 growth model beside the fixed rule; stores nothing
uv run canopy baseline --district 202                                         # today's trees in 2040 beside today's canopy held; stores nothing
uv run canopy ingest inbox/technion/<drop-id>/                                # a Technion drop
uv run canopy technion-kit                                                    # files for the lab
```

The store is chosen by environment: `CANOPY_BUCKET` (S3) or `CANOPY_DATA_DIR` (a folder, by
default `build/app-data`).

## Deploy from your laptop

First deployed on Dec 8, 2026, from a laptop. The staging address is not written in this
repository, which is public: `scripts/deploy_app.sh url` prints it.

**You need:**

- AWS CLI v2, signed in to the account that hosts the landing page (or another), with rights to
  create CloudFormation, S3, CloudFront, DynamoDB and Budgets resources.
- Node 20 or newer, and uv.

**First deploy** (about 15 minutes; most of it is CloudFront):

```bash
git checkout main
uv sync
ALERT_EMAIL=you@example.org scripts/deploy_app.sh    # inputs → build-data → results → stack → data → app
scripts/deploy_app.sh url                            # the staging address
```

`STAGING_DOMAIN=tool.example.org` is optional too. With it, the stack serves the tool at that domain,
with its own certificate and DNS records; the domain must be in a Route 53 zone of the same account.
The `*.cloudfront.net` address keeps working, behind the same password.

The password is the landing page's: the `stack` step reads `.site-auth` (gitignored, one line,
`user:password`; `off` removes the gate), and a CloudFront Function checks it on every request. If you
change the file, run both `scripts/deploy_site.sh` and `scripts/deploy_app.sh stack`. The stack keeps
the email, domain and password it has when a later run leaves them out.

`ALERT_EMAIL` is optional. With it, the stack adds a monthly AWS Budget, `MonthlyBudgetUsd`
(default $25), that emails at 80 % of actual spend and at 100 % of forecast spend.

The `results` step runs `canopy precompute`, which builds all 16 settings per district, fully
simulated, and then `canopy prebuild`, which only fills gaps. Both skip settings already stored, so
a second run is quick.

The `stack` step runs `aws cloudformation deploy` on `infra/app/template.yaml`. The template has
no Lambda functions and no IAM resources, so it needs no SAM, no Docker and no capabilities.

The `data` step stops before uploading if `build/app-data/data/<v>/config.json` has a different
`resultsVersion` from `config/app.json` (run `build-data`), or if any of the 48 settings is not
built (run `results`).

**Later deploys.** Each step can run on its own:

| Changed | Run |
|---|---|
| Frontend code | `scripts/deploy_app.sh app` |
| Template | `scripts/deploy_app.sh stack` |
| District data (new places, a Technion drop, a new package) | Bump `resultsVersion`, then `scripts/deploy_app.sh build-data`, `results`, `data`, `app` |
| `config/baseline.json` (today's trees in 2040) | Bump `resultsVersion`, then `uv run python scripts/build_app_data.py --todays-trees`, `results`, `data`, `app` |
| `config/costs.json` (a price, the yearly rise, what is counted) | Bump `resultsVersion`, then `uv run python scripts/build_app_data.py --stats-only`, `results`, `data`, `app`; update the figures in `cost-model.md` and on the methodology page |
| Only `config/app.json` text (labels, descriptions) | `build-data`, then `data` (the config is served from `data/<v>/config.json`) |

**Caching rules** (set by `deploy_app.sh`):

| Files | Cache |
|---|---|
| `assets/*` | Hashed; cached for a year |
| `index.html` | `no-cache` |
| `data/*` | 5 minutes, and invalidated on each upload |
| `results/<hash>/*` | Immutable |
| `status.json` | `no-store` |

Binary arrays are uploaded gzip-compressed with `Content-Encoding: gzip`, because CloudFront does
not compress `application/octet-stream`. CloudFront compresses JSON itself.

**Tear down.** Run `aws cloudformation delete-stack --stack-name generative-canopy-app --region us-east-1`. The data
bucket is retained on purpose (it holds results and drops), so empty and delete it by hand if you
mean to. The app bucket must be empty before the stack can delete it:
`aws s3 rm s3://<AppBucketName> --recursive`.

**Cost.** These are estimates at staging traffic; the budget alert is the real check.

| Item | Cost |
|---|---|
| CloudFront | Within the always-free tier (1 TB and 10 M requests a month) |
| S3 | About 110 MB to start: cents |
| DynamoDB | Cents |

Expect well under $1 a month until real traffic or Infrared.city calls.

## Operating it

**Versions.** `dataVersion` (`v1`) names the folder of district files. `resultsVersion` (`r16`) is
part of every scenario hash; `schemaVersion` (5) is the shape of `config/app.json`. Bump `resultsVersion` whenever results would change for the same
inputs: new places, a Technion drop, a new engine, a selection change. Old results then simply
stop being asked for, because they are immutable and never overwritten. Bump `dataVersion` only
when the file layout changes.

**A Technion raster drop** (optional route; see [technion-integration.md](technion-integration.md) for the main one):

1. Run `uv run canopy technion-kit` and send the lab `build/app-data/outbox/technion/<cd>/`
   (`grid.json` and `candidates.csv`) with [shade-drop-contract.md](shade-drop-contract.md).
2. Run the ingest on the laptop. The local store is the source of truth that `deploy_app.sh data`
   uploads, so put the drop under `build/app-data/inbox/technion/<drop-id>/` and run
   `uv run canopy ingest inbox/technion/<drop-id>/`.
3. Read `_ingest_report.json` in the drop folder.
4. Set `engines.shade` to `technion-drop`, bump `resultsVersion`, then run `deploy_app.sh`
   `build-data`, `results`, `data` and `app`.

If the lab uploads straight to `s3://<DataBucket>/inbox/technion/<drop-id>/`, nothing runs on
arrival: the stack has no ingest function since Dec 8, 2026. Download the drop folder
(`aws s3 cp --recursive` gives back exact copies) and run step 2 locally.

**Infrared.city.** Once the request mapping is written (it needs their API docs):

1. Store the key:
   `aws ssm put-parameter --name /generative-canopy/infrared/api-key --type SecureString --value …`
2. Set `infrared.monthlyCallBudget`.
3. Set `engines.heat.precompute` to `infrared` and bump `resultsVersion`, so every setting is
   simulated again.
4. Run precompute from the laptop with
   `CANOPY_INFRARED_KEY_PARAM=/generative-canopy/infrared/api-key` and
   `CANOPY_LEDGER_TABLE=<LedgerTableName>`, so every laptop shares one call ledger. It simulates
   the 15 settings with trees per district plus the baseline, about 23,680 tokens for the three
   districts.
   Then run `uv run canopy prebuild` to fill any setting that failed.

**Real priority places.** Run `uv run python scripts/fetch_priority_places.py`, check
`package/places/_report.json`, then do the "District data" row above. The app does not yet mark which
place types are placeholders; `_report.json` lists them.

**Logs and failures:**

- A failed build sets `results/<hash>/status.json` to `failed`, with the error, in the local store.
  `canopy prebuild` lists failed settings and exits non-zero. The deployed app does not poll for
  status; it only reads stored results.

## Planting sites

Every new tree stands on a site from `scripts/planting_land.py` (config `siting.sites`):

- **Street trees:** every street space NYC Parks records as Empty (Forestry Planting Spaces, NYC
  Open Data 82zj-84is), plus TNC plantable ground in medians and other rights of way. New pits cut
  into sidewalks that have none are not counted.
- **Public land, backyards and businesses:** TNC's plantable ground (Practical Canopy for New
  York City, 2026 release, Zenodo 22117856), split by who controls the lot (MapPLUTO).
- **Paved ground:** paved ground on lots, at least 14 ft wide, that TNC puts no canopy over.
- **Every spot, not a layout:** the sites file lists every spot a tree could stand on that
  ground, one every 4 ft and none within 10 ft of a building. It applies no spacing.
- **Spacing (the proposed rule) is the placement engine's:** 30 ft on public land and in yards,
  35 ft on other lots and paved ground (config `siting.spacingM`). That spacing is for a 27 ft
  crown, TNC's figure for the average NYC tree. Since results `r10` each tree is drawn and counted
  at its 2040 size instead (10 to 18 ft, [growth-model.md](growth-model.md)).
  `planting_land.py` also estimates trees at 27 ft apart (crowns touch) and at 40 to 45 ft, in
  `work/planting_land/out/summary.json`.

With all four switches on, the tool gives Bronx 2 12.7%, Brooklyn 5 20.8% and Queens 4 17.0% at
2040 (results `r13`, Dec 21, 2026). With every tree at a 27 ft crown and alive, the same trees
give 23.0%, 29.3% and 23.6%. That is 0.6 to 1.7 points under the land analysis's own estimate at
the same spacing (24.7%, 30.3% and 24.2%): the estimate takes spots row by row; the placement
engine takes the best-scoring spots first, which leaves gaps too small for another tree
([placement-api.md](placement-api.md), "Comparing engines").

**The 30% finding.** No district reaches 30% on open ground alone. Planting every open site, with
crowns touching (scenario A, the densest), gives 15.2% in Bronx 2, 27.6% in Brooklyn 5 and 22.4% in
Queens 4. A sensitivity run on Dec 9 drew 40 ft crowns instead: Bronx 2 and Queens 4 still stay
below 30% (at most 18.7% and 27.6%), and Brooklyn 5 passes only then (30.2% with 40 ft spacing,
33.3% with crowns overlapping at 27 ft). TNC's own ceiling is higher (19.5%, 36.4% and 31.8%),
because it counts every square foot of plantable ground as canopy, with 13.5 ft of overhang, not
spaced trees. A 27 ft crown is the average of today's trees of every age; trees planted now will be
smaller by 2035.

## What is synthetic

The full list is in [datasets.md](datasets.md); in short:

| Item | Today | Real source |
|---|---|---|
| Priority components | Approximate or synthetic. Bus stops, subway entrances and older adult centers are synthetic; schools, clinics, libraries, public housing, playgrounds and shopping streets are approximate, from MapPLUTO and Parks (`placeLayers`). Residents at home is read from tax lots (`lotComponents`) | `scripts/fetch_priority_places.py` for the place layers |
| Planting sites | Real ground (Dec 9): Parks' empty street spaces; every spot on TNC's plantable ground and on wide paved ground, spaced by the placement engine | The spacing rule is a proposal until agreed; species and crown sizes are not chosen |
| Shade | Geometric stand-in | Technion's street tables and shade curves; hourly rasters if shared |
| Heat | Stand-in, every setting simulated | Infrared.city, every setting simulated |
| Canopy goal | 30 %, the citywide goal (`districts[].canopyGoal`) | Nothing: the Urban Forest Plan sets no district figure |

## Open questions

1. **District canopy goals.** Answered Dec 8, 2026: the Urban Forest Plan gives none for Bx2, Bk5 or
   Qn4, or for any district, neighborhood or borough. The tool therefore uses the citywide 30% as
   a yardstick on every setting (item 3 in [WAITING-ON-YOU.md](WAITING-ON-YOU.md)).
2. **Technion.** Proposed in [technion-integration.md](technion-integration.md): the tool reads the
   street tables and shade curves behind Technion's calculator and applies them to every setting.
   Its seven questions for the lab are open, starting with permission to use the tables. The
   pipeline has no engine for the street tables yet. The tool's hours now match Technion's SAI
   window (8 AM to 5 PM).
3. **Infrared.city.** Written confirmation on publishing UTCI maps publicly, run caps and the
   license start date (tokens arrive monthly, so the start date sets how many are usable by May).
   The budget guard in `heat/` still counts calls; it should count tokens (10 per tile for standard UTCI).
4. **Candidate sites.** Use Forestry Planting Spaces as the street candidates outright, or as a
   filter on the sidewalk grid? Which private lot types can the third strategy plant?
5. **Who plants.** The map shows six groups (`whoGroups`), matching the landing page's legend.
   They gather the Brief's ten land types (`whoPlants`), which About the data lists with who
   controls the land, who would plant and the Urban Forest Plan actions. The roster is a draft until
   NY4P reviews it. Are these the groups and land types the plan uses?
