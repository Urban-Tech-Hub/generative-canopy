# Generative Canopy planning tool

A map tool for comparing tree-planting strategies in Bronx CD 2, Brooklyn CD 5 and Queens CD 4 by
the shade and heat relief they would deliver. You pick a district, a canopy strategy, a planting
level (to the 30% citywide canopy goal, or every plantable site) and three priorities (Homes;
Schools and care; Bus stops and busy sidewalks), each Off, On or counted double. The tool shows
where trees would go under that setting, sidewalk shade hour by hour from 8 AM to 5 PM, where it
gets cooler, and who would have to plant. Every setting is built ahead and stored; nothing is
computed when a control moves. [ui-rescope.md](ui-rescope.md) records how the interface got this
simple.

**Status: scaffolding.** The geometry is real: buildings, sidewalks, roads, parks, lots and today's
canopy. The results are not. Priority places, candidate sites, shade and heat are synthetic or
approximate (see [datasets.md](datasets.md)), and the app always shows a banner saying so.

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
- [heat-model.md](heat-model.md): Infrared.city costs, the heat estimates for slider settings and their acceptance test.
- [known-issues.md](known-issues.md): the review of Dec 7, 2026, with what to fix before sharing the tool.
- [ui-rescope.md](ui-rescope.md): the interface re-scope of Dec 8, 2026: three sliders, two planting levels, one screen.

## How it works

```
                        https://<random>.cloudfront.net   (unlisted, noindex, no password)
                                        │
                      CloudFront (PriceClass_100, HTTP/2+3, security headers, CSP)
        ┌──────────────────────┬────────┴─────────────┬───────────────────────────┐
        │ /  /assets/*         │ /data/*  /results/*  │ /api/*                    │
        ▼                      ▼                      ▼                           │
   S3 app bucket          S3 data bucket          HTTP API ─► ApiFunction ────────┘
   (React build)          (district files,        (throttled)   │  checks x-gc-origin-verify
                           cached results)                      ▼
                                 ▲                   Step Functions: Select → Shade → Heat → Summarize
                                 └──── results/<hash>/ ────────┘      (any failure → MarkFailed)
                                                                      Heat may call Infrared.city
   inbox/technion/<drop>/manifest.json ─► EventBridge ─► TechnionIngest (re-baselines a district)
```

**A scenario is identified by its content.** A setting is a district, a strategy, a planting level
(`goal` or `full`) and the position of each of the three priority sliders (0, 1 or 2). Every input
is a discrete choice, so nothing is rounded: 4 strategies × 2 levels × 27 slider settings = 216 per
district, 648 in all. The browser checks the setting and hashes it together with `resultsVersion`
(SHA-256 of canonical JSON, first 16 hex characters). The pipeline computes the same hash in Python
(`scenario.py`). A shared test-vector file, `pipeline/tests/data/scenario_vectors.json`, keeps the
TypeScript and Python versions in step.

**Stored results only.** Every setting is built ahead by an operator (`canopy precompute` and
`canopy prebuild`). The browser asks for `results/<hash>/summary.json` and the files next to it,
which are static, immutable and cached at the edge. Nothing a visitor does starts a computation. If
a setting has not been built, the app says "This combination has not been built yet." For
development, `uv run canopy serve --on-demand` lets the local server build a missing setting when
the app asks for it (`config/app.json → delivery.onDemand`, which must stay false in any deployed
copy). The public stack in `infra/app` still contains the on-demand route (`/api/scenarios` and the
Step Functions run in the diagram above). The app no longer calls it and the API refuses it while
`delivery.onDemand` is false; whether to take it out of the stack is undecided ([known-issues.md](known-issues.md), issue 1).

**From strategy and priorities to planting locations** (`pipeline/src/canopy_pipeline/select.py`):

1. A strategy is an order of land (`strategies[].landOrder`): every site in its first group of
   land classes comes before any site in the next. Every strategy can plant every site, so all four
   reach nearly the same full build-out and differ in who has to plant on the way to the goal.
2. Inside a group, sites are ranked by a score with three parts, weighted by the strategy:
   - the new shade it would cast on sidewalks that are sunny today;
   - how close it is to the priorities switched on (a site counts for a slider by its closest
     member component; counted double weighs twice);
   - how hot its surroundings are today.
3. Sites are taken in that order, with a minimum spacing and a cap per lot. The list taken to its
   end is the full build-out.
4. The planting level decides where to stop. `goal` stops at the first tree that brings district
   canopy to `districts[].canopyGoal` (30%, the citywide goal); `full` plants every site. If full
   build-out falls short of the goal, the goal level plants every site and the tool says it falls
   short.

This illustrates what a strategy implies. It does not choose planting sites.

**Shade and heat are separate engines.** `config/app.json → engines` picks an engine for the
settings built by `canopy prebuild` (`interactive`) and another for the named configurations built
by `canopy precompute` (`precompute`):

| Step | Engine | What it is | Where |
|---|---|---|---|
| shade | `geometric` | Stand-in: building and crown shadows cast from the sun position on the 2 m grid | `shade/geometry.py` |
| shade | `technion-drop` | Hourly shade rasters from the lab, if they share them. Built before we saw Technion's calculator; the main route is now their street tables ([technion-integration.md](technion-integration.md)), which still needs an engine | `shade/technion.py`, [contract](shade-drop-contract.md) |
| heat | `standin` | Stand-in for Infrared.city: surface mix and sun exposure on a 10 m grid | `heat/__init__.py` |
| heat | `surrogate` | Small ridge model trained on precomputed heat runs; used for every setting outside the named configurations | `heat/surrogate.py` |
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

**Paid calls are fenced.** Only operator-started precompute runs set `allowPaid`, and public POSTs
never do. Each Infrared call first takes one unit from a monthly ledger (DynamoDB in AWS, a local
file otherwise). `infrared.monthlyCallBudget` is 0 by default, which blocks every call. The key is
read at call time from SSM Parameter Store (`/generative-canopy/infrared/api-key`) and is never
kept in code, config or results.

**The browser does the rendering.** It uses MapLibre with no tile host, plus deck.gl layers drawn
in a local meter frame around each district. The district files store coordinates as integer
decimeters in that frame. Sidewalk shade (2 m) and heat (10 m) arrive as byte arrays and are
painted into textures, so moving the hour scrubber needs no network. The screen has:

- one 3D, Tree Folio style view (there is no plan view);
- three views of the map: Today, Planted and Change, opening on Planted;
- four modes: Priorities, Shade, Heat and Who would plant;
- an hour scrubber from 8 AM to 5 PM, shown with the Shade mode (there is no afternoon average);
- one headline for the mode on screen, with the assumptions line under it. Everything else (shade
  near each priority, heat-stress bands, Simulated or Estimated, the ten land types) is in the
  About the data dialog;
- six who-would-plant groups on the map (`whoGroups`); the ten land types (`whoPlants`) are in
  About the data.

The URL hash carries the full state, so any view can be shared as a link.

## Decisions so far

| Decision | Choice | Why |
|---|---|---|
| Staging address | Own random `*.cloudfront.net` distribution in its own stack | Leaves the landing page and its stack alone |
| Access | Unlisted, no password; `noindex` header and meta tag | Easy to share with partners for review |
| Data | Real geometry, synthetic results, permanent banner | The UI and pipeline can be judged now; numbers can't |
| Infrastructure as code | AWS SAM (`infra/app/template.yaml`) | Lambda and Step Functions are first class; one template |
| Compute | Every setting built ahead and stored (216 per district). The 32 named configurations per district use the precompute engines; the rest use cheap engines and a heat estimate trained on the named ones. The public tool only reads stored files | Keeps Infrared.city calls inside a budget you set, and no visitor can start a run |
| Technion shade | Proposed: the tool reads Technion's per-street tables and shade curves and applies them to each setting ([technion-integration.md](technion-integration.md)) | Their model stays theirs; nothing is called live |
| Frontend | React + TypeScript + Vite + MapLibre + deck.gl | 3D buildings and trees, binary layers, no tile server |
| Priorities | Three sliders (Homes; Schools and care; Bus stops and busy sidewalks), each Off, On or ×2. They gather the Brief's five priority components (`priorityComponents`) | Keeps the question at the strategy level, and keeps every setting computable ahead of time (Dec 8, [ui-rescope.md](ui-rescope.md)) |
| Planting level | Two rules: plant down the ranked list until district canopy reaches the goal, or full build-out (every plantable site). The goal is `districts[].canopyGoal`, 30 % (the citywide goal) until a district figure is found | No share or tree count is invented (Dec 8) |
| Time | Hourly scrubber, 8 AM to 5 PM on July 21; heat over 1 to 5 p.m. (placeholder) | The ten hours Technion's SAI counts (Dec 7) |
| Datasets | Registry in `config/datasets.json`, rendered to [datasets.md](datasets.md) and shown in the app | One list to compare against the plan |
| Heat engine | Infrared.city **standard UTCI**, one run per district for the afternoon heat window (1 to 5 p.m., a placeholder); Pro license (30,000 tokens a month, carried over to the end of the paid year) | Decided in the Product Brief. Standard UTCI is 10 tokens per 512 m tile: about 360 tokens for Bronx 2, 740 for Brooklyn 5 and 380 for Queens 4, so about 100 three-district runs by the end of May |
| Heat for slider settings | Small model trained on our stored Infrared.city results, for this tool only; must pass a held-out test before it goes public | Infrared.city agreed (Dec 4). Users never trigger an Infrared.city run. See [heat-model.md](heat-model.md) |

## Repository layout

```
app/                       React app (Vite). src/lib: hashing, sun, data loading, rasters;
                           src/state: store and URL; src/map: deck.gl layers; src/panels: UI
pipeline/                  Python package canopy_pipeline (numpy only at runtime)
  src/canopy_pipeline/     scenario, select, shade/, heat/, run (the 4 steps), api, devserver,
                           aws/handlers (Lambda entry points), store (local folder or S3), cli
  tests/                   pytest; tests/data holds the hash test vectors shared with the app
  Dockerfile               one arm64 Lambda image for every function
config/app.json            districts, strategies, levels, priorities, engines, versions, design day
config/datasets.json       dataset registry
infra/app/                 SAM template and samconfig for the tool's stack
scripts/build_app_data.py  v1.1 package → district files (build/app-data/)
scripts/fetch_priority_places.py   real priority places from NYC Open Data / data.ny.gov
scripts/render_datasets.py config/datasets.json → docs/app/datasets.md
scripts/deploy_app.sh      laptop deploy: inputs, build-data, precompute, stack, data, app
build/app-data/            local store, same layout as the S3 data bucket (gitignored)
```

## Run it locally

Requirements: [uv](https://docs.astral.sh/uv/) and Node 20 or newer.

```bash
uv sync
scripts/deploy_app.sh inputs                  # 6 GeoPackages from the v1.1 release (0.9 GB)
uv run python scripts/build_app_data.py       # → build/app-data (about 2 minutes)
uv run canopy precompute                      # 32 named configurations per district + heat estimate
uv run canopy prebuild                        # every other setting (216 per district in all)
(cd app && npm ci && npm run build)
uv run canopy serve --app app/dist            # http://127.0.0.1:8787
```

With the stand-in engines, `precompute` takes a few minutes. The full `prebuild` for all three
districts takes roughly half an hour; `--district 305` or `--limit N` builds part of it. Each setting
stores about 1.5 to 5 MB uncompressed (Brooklyn 5 is the largest), about 2 GB for all 648.

For frontend work, run `npm run dev` in `app/` next to `uv run canopy serve`. Vite proxies `/api`,
`/data` and `/results` to port 8787 (or to `CANOPY_DEV_API`). The server only serves stored files.
Start it with `--on-demand` to have it build a setting that is not stored yet, running the same four
steps as Step Functions in a background thread (development only).

Tests:

```bash
uv run pytest -q pipeline                     # pipeline, handlers, Technion ingest
(cd app && npm test && npm run typecheck)     # hashing parity, sun, rasters, URL state
uv run ruff check pipeline scripts
uv run python scripts/render_datasets.py --check
```

Other commands:

```bash
uv run canopy run '{"district":"202","strategy":"people-wait","level":"goal"}' # one setting
uv run canopy train --district 305                                            # retrain the surrogate
uv run canopy ingest inbox/technion/<drop-id>/                                # a Technion drop
uv run canopy technion-kit                                                    # files for the lab
```

The store is chosen by environment: `CANOPY_BUCKET` (S3) or `CANOPY_DATA_DIR` (a folder, by
default `build/app-data`).

## Deploy from your laptop

Nothing in this branch has been deployed. The cloud session could not reach Docker's base image
registry or your AWS account, so these steps were written and checked here but not run.

**You need:**

- AWS CLI v2, signed in to the account that hosts the landing page (or another), with rights to
  create CloudFormation, IAM roles, Lambda, ECR, S3, CloudFront, Step Functions, DynamoDB,
  EventBridge and Budgets resources.
- SAM CLI.
- Docker, running. The image is arm64: native on Apple Silicon; on Intel it needs Docker's
  QEMU emulation, which is slower but works.
- Node 20 or newer, and uv.

**First deploy** (about 15 minutes; most of it is CloudFront):

```bash
git checkout claude/aws-stack-scaffolding-ebsvxh
uv sync
ALERT_EMAIL=you@example.org scripts/deploy_app.sh    # inputs → build-data → precompute → stack → data → app
scripts/deploy_app.sh url                            # the staging address
```

`ALERT_EMAIL` is optional. With it, the stack adds a monthly AWS Budget, `MonthlyBudgetUsd`
(default $25), that emails at 80 % of actual spend and at 100 % of forecast spend.

The `stack` step does the following:

1. Creates `.app-origin-secret` (gitignored) on the first run. CloudFront sends this secret to the
   API as a header, so the API answers only through CloudFront. Keep the file: losing it means a
   new secret and a CloudFront update.
2. Runs `sam validate --lint`, `sam build` (Docker builds `pipeline/Dockerfile`) and `sam deploy`.
3. SAM creates the ECR repositories it needs and pushes the image.

**Later deploys.** Each step can run on its own:

| Changed | Run |
|---|---|
| Frontend code | `scripts/deploy_app.sh app` |
| Pipeline code, template | `scripts/deploy_app.sh stack` |
| District data (new places, a Technion drop, a new package) | `scripts/deploy_app.sh build-data`, bump `resultsVersion`, then `precompute`, `uv run canopy prebuild`, `data`, `app` |
| Only `config/app.json` text (labels, descriptions) | `build-data`, then `data` (the config is served from `data/<v>/config.json`) |

`deploy_app.sh` does not run `prebuild` yet. Run `uv run canopy prebuild` after `precompute` and
before `data`, or the deployed copy will hold only the named configurations.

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

**Tear down.** Run `sam delete --stack-name generative-canopy-app --region us-east-1`. The data
bucket is retained on purpose (it holds results and drops), so empty and delete it by hand if you
mean to. The app bucket must be empty before the stack can delete it:
`aws s3 rm s3://<AppBucketName> --recursive`.

**Cost.** These are estimates at staging traffic; the budget alert is the real check.

| Item | Cost |
|---|---|
| CloudFront | Within the always-free tier (1 TB and 10 M requests a month) |
| S3 | About 110 MB to start: cents |
| ECR | SAM keeps one repository per function (7), each with the ~0.4 GB image: about $0.30 a month |
| Lambda + Step Functions | Nothing while the app reads stored files. The on-demand route still in the stack would cost about $0.0003 per setting it builds (around 6 GB-seconds and 7 state transitions) |
| DynamoDB, logs (30-day retention), HTTP API | Cents |

Expect well under $1 a month until real traffic or Infrared.city calls.

## Operating it

**Versions.** `dataVersion` (`v1`) names the folder of district files. `resultsVersion` (`r3`) is
part of every scenario hash; `schemaVersion` (3) is the shape of `config/app.json`. Bump `resultsVersion` whenever results would change for the same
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
4. Set `engines.shade` to `technion-drop`, bump `resultsVersion`, then run `precompute`,
   `uv run canopy prebuild`, `data` and `app`.

If the lab uploads straight to `s3://<DataBucket>/inbox/technion/<drop-id>/` (manifest last), the
TechnionIngest function runs on arrival and writes its report there. Download that drop folder
and run step 2 locally as well, so the next `data` upload doesn't overwrite the cloud ingest with
the old baseline. The drop files are uploaded as-is, so `aws s3 cp --recursive` gives back exact
copies.

**Infrared.city.** Once the request mapping is written (it needs their API docs):

1. Store the key:
   `aws ssm put-parameter --name /generative-canopy/infrared/api-key --type SecureString --value …`
2. Set `infrared.monthlyCallBudget`.
3. Set `engines.heat.precompute` to `infrared`.
4. Run precompute from the laptop with
   `CANOPY_INFRARED_KEY_PARAM=/generative-canopy/infrared/api-key` and
   `CANOPY_LEDGER_TABLE=<LedgerTableName>`, so laptop and cloud share one call ledger.
5. The surrogate retrains on the new runs at the end of precompute; run `uv run canopy prebuild`
   after it, so the other settings get heat estimated from the new runs. Keep `build/app-data` on the
   laptop: its `pipeline-data/work/` folder is the training set (S3 deletes its copy after 30
   days).

**Real priority places.** Run `uv run python scripts/fetch_priority_places.py`, check
`package/places/_report.json`, then do the "District data" row above. The app does not yet mark which
place types are placeholders; `_report.json` lists them.

**Logs and failures:**

- Every function logs to `/generative-canopy/generative-canopy-app` (30 days).
- A failed run sets `results/<hash>/status.json` to `failed`, with the error. The Step Functions
  console has the execution history. The deployed app does not poll for status; it only reads
  stored results.
- The HTTP API (the on-demand route still in the stack) is throttled to 10 requests a second
  (burst 20). Past that, API Gateway answers 429.

## What is synthetic

The full list is in [datasets.md](datasets.md); in short:

| Item | Today | Real source |
|---|---|---|
| Priority components | Approximate or synthetic. Bus stops, subway entrances and older adult centers are synthetic; schools, clinics, libraries, public housing, playgrounds and shopping streets are approximate, from MapPLUTO and Parks (`placeLayers`). Residents at home and hard-to-cool housing are read from tax lots (`lotComponents`; hard-to-cool is a labeled proxy) | `scripts/fetch_priority_places.py` for the place layers |
| Candidate planting sites | Synthetic: spaced along curbs (LION, sidewalks) avoiding today's trees, and inside eligible lots (MapPLUTO) | Forestry Planting Spaces (the fetch script gets them; not yet wired in) and agreed lot rules |
| Shade | Geometric stand-in | Technion's street tables and shade curves; hourly rasters if shared |
| Heat | Stand-in plus surrogate | Infrared.city precompute plus surrogate |
| Canopy goal | 30 %, the citywide goal (`districts[].canopyGoal`) | Urban Forest Plan district figure, if any |

## Open questions

1. **District canopy goals.** Does the Urban Forest Plan give one for Bx2, Bk5 or Qn4? It would
   set where the goal planting level stops (item 3 in [WAITING-ON-YOU.md](WAITING-ON-YOU.md)).
2. **Technion.** Proposed in [technion-integration.md](technion-integration.md): the tool reads the
   street tables and shade curves behind Technion's calculator and applies them to every setting.
   Its seven questions for the lab are open, starting with permission to use the tables. The
   pipeline has no engine for the street tables yet. The tool's hours now match Technion's SAI
   window (8 AM to 5 PM).
3. **Infrared.city.** Written confirmation on publishing UTCI maps publicly, run caps and the
   license start date (tokens arrive monthly, so the start date sets how many are usable by May).
   The budget guard in `heat/` still counts calls; it should count tokens (10 per tile for standard UTCI).
4. **Candidate sites.** Use Forestry Planting Spaces as the street candidates outright, or as a
   filter on the sidewalk grid? Which private lot types count for "Yards and institutions"?
5. **Who plants.** The map shows six groups (`whoGroups`), matching the landing page's legend.
   They gather the Brief's ten land types (`whoPlants`), which About the data lists with who
   controls the land, who would plant and the Urban Forest Plan actions. The roster is a draft until
   NY4P reviews it. Are these the groups and land types the plan uses?
6. **Staging after review.** Keep the random CloudFront address, or move it under the landing
   page's domain (for example `tool.generativecanopy.urbantech.info`) with the same password gate?
