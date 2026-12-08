# Generative Canopy planning tool

A map tool for comparing tree-planting strategies in Bronx CD 2, Brooklyn CD 5 and Queens CD 4 by
the shade and heat relief they would deliver. You pick a district, a strategy, how much each kind of
priority place matters and a canopy target. The tool places trees to illustrate that strategy, then
shows sidewalk shade hour by hour, felt heat, and who would have to plant.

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
                                                                      Heat may call Infrared.City
   inbox/technion/<drop>/manifest.json ─► EventBridge ─► TechnionIngest (re-baselines a district)
```

**A scenario is identified by its content.** The browser normalizes the inputs: district,
strategy, the seven priority weights (rounded to the slider step) and the canopy target (rounded to
0.5 %). It then hashes them together with `resultsVersion` (SHA-256, first 16 hex characters). The
pipeline computes the same hash in Python. A shared test-vector file,
`pipeline/tests/data/scenario_vectors.json`, keeps the TypeScript and Python versions in step, ties
included: both round half to even.

**Static first, compute on a miss.** The browser first asks for `results/<hash>/summary.json`, which
is static, immutable and cached at the edge. The preset strategies at default weights are
precomputed, so they never touch Lambda. On a miss, the browser POSTs to `/api/scenarios`, polls
`/api/scenarios/<hash>`, and then loads the files the pipeline wrote. A second visitor with the same
inputs gets the cached files. The miss shows as a 404 in the browser console; that is expected.

**From strategy and priorities to planting locations** (`pipeline/src/canopy_pipeline/select.py`):

1. Every candidate site gets a score with three parts, each weighted by the strategy and scaled by
   how eligible the site's land class is under that strategy:
   - the new shade it would cast on sidewalks that are sunny today;
   - how close it is to the priority places you weighted;
   - how hot its surroundings are today.
2. Sites are taken best first, with a minimum spacing and a cap per lot.
3. Each tree's mature crown is added to the canopy until the district reaches the target. If the
   strategy runs out of eligible sites first, the tool reports the shortfall.

This illustrates what a strategy implies. It does not choose planting sites.

**Shade and heat are plug-ins.** `config/app.json → engines` picks an engine for interactive runs
and another for precompute runs:

| Step | Engine | What it is | Where |
|---|---|---|---|
| shade | `geometric` | Stand-in: building and crown shadows cast from the sun position on the 2 m grid | `shade/geometry.py` |
| shade | `technion-drop` | Hourly shade rasters from the lab, if they share them. Built before we saw Technion's calculator; the main route is now their street tables ([technion-integration.md](technion-integration.md)), which still needs an engine | `shade/technion.py`, [contract](shade-drop-contract.md) |
| heat | `standin` | Stand-in for Infrared.City: surface mix and sun exposure on a 10 m grid | `heat/__init__.py` |
| heat | `surrogate` | Small ridge model trained on precomputed heat runs; used for interactive scenarios | `heat/surrogate.py` |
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

Decided Dec 7, 2026 ([technion-integration.md](technion-integration.md), "What UTH proposes"), not
yet in the code:

- **Start from today's hourly shade and add each new crown's shadow** (`after = 1 - (1 - today)(1 -
  new)`, which the stand-in already does). Today's shade comes from Technion's hourly maps once they
  arrive, through the baseline half of the `technion-drop` engine; our building shadows until then.
- **Hours are 8 AM to 5 PM**, the ten hours Technion's SAI counts. `config/app.json` still has 9 to
  19 and a 1 to 6 PM heat window, which would end at 5 PM.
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
painted into textures, so moving the hour scrubber needs no network. The views are:

- a 3D, Tree Folio style view and a flat plan view;
- the hour scrubber and a 1–6 PM average;
- four modes: Priorities, Shade, Heat and Who plants.

The URL hash carries the full state, so any view can be shared as a link.

## Decisions so far

| Decision | Choice | Why |
|---|---|---|
| Staging address | Own random `*.cloudfront.net` distribution in its own stack | Leaves the landing page and its stack alone |
| Access | Unlisted, no password; `noindex` header and meta tag | Easy to share with partners for review |
| Data | Real geometry, synthetic results, permanent banner | The UI and pipeline can be judged now; numbers can't |
| Infrastructure as code | AWS SAM (`infra/app/template.yaml`) | Lambda and Step Functions are first class; one template |
| Compute | Precompute presets; interactive runs use cheap engines; heat surrogate trained on precomputed runs | Keeps Infrared.City calls inside a budget you set |
| Technion shade | Proposed: the tool reads Technion's per-street tables and shade curves and applies them to each setting ([technion-integration.md](technion-integration.md)) | Their model stays theirs; nothing is called live |
| Frontend | React + TypeScript + Vite + MapLibre + deck.gl | 3D buildings and trees, binary layers, no tile server |
| Priorities | Users weight priority *types*, not individual points, with sliders of 3 positions | Keeps the question at the strategy level, and keeps every setting computable ahead of time |
| Target | Canopy % of district land; a district target from the Urban Forest Plan overrides the default | Default 30 % (the citywide goal) until a district figure is found |
| Time | Hourly scrubber (9 AM–7 PM, July 21) plus a 1–6 PM summary | Matches when sidewalks are hottest and busiest |
| Datasets | Registry in `config/datasets.json`, rendered to [datasets.md](datasets.md) and shown in the app | One list to compare against the plan |
| Heat engine | Infrared.city **standard UTCI**, one run per district for the 1–6 PM window; Pro license (30,000 tokens a month, carried over to the end of the paid year) | Decided in the Product Brief. Standard UTCI is 10 tokens per 512 m tile: about 360 tokens for Bronx 2, 740 for Brooklyn 5 and 380 for Queens 4, so about 100 three-district runs by the end of May |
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
config/app.json            districts, strategies, priority types, engines, versions, design day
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
uv run canopy precompute                      # presets + heat surrogate (seconds with stand-ins)
(cd app && npm ci && npm run build)
uv run canopy serve --app app/dist            # http://127.0.0.1:8787
```

For frontend work, run `npm run dev` in `app/` next to `uv run canopy serve`. Vite proxies `/api`,
`/data` and `/results` to port 8787 (or to `CANOPY_DEV_API`). The dev server runs the same four
steps as Step Functions, in a background thread.

Tests:

```bash
uv run pytest -q pipeline                     # pipeline, handlers, Technion ingest
(cd app && npm test && npm run typecheck)     # hashing parity, sun, rasters, URL state
uv run ruff check pipeline scripts
uv run python scripts/render_datasets.py --check
```

Other commands:

```bash
uv run canopy run '{"district":"202","strategy":"people-wait","target":30}'   # one scenario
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
| District data (new places, a Technion drop, a new package) | `scripts/deploy_app.sh build-data`, bump `resultsVersion`, then `precompute`, `data`, `app` |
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
| Lambda + Step Functions | About $0.0003 per custom scenario (around 6 GB-seconds and 7 state transitions); presets cost nothing |
| DynamoDB, logs (30-day retention), HTTP API | Cents |

Expect well under $1 a month until real traffic or Infrared.City calls.

## Operating it

**Versions.** `dataVersion` (`v1`) names the folder of district files. `resultsVersion` (`r1`) is
part of every scenario hash. Bump `resultsVersion` whenever results would change for the same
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
4. Set `engines.shade` to `technion-drop`, bump `resultsVersion`, then run `precompute`, `data`
   and `app`.

If the lab uploads straight to `s3://<DataBucket>/inbox/technion/<drop-id>/` (manifest last), the
TechnionIngest function runs on arrival and writes its report there. Download that drop folder
and run step 2 locally as well, so the next `data` upload doesn't overwrite the cloud ingest with
the old baseline. The drop files are uploaded as-is, so `aws s3 cp --recursive` gives back exact
copies.

**Infrared.City.** Once the request mapping is written (it needs their API docs):

1. Store the key:
   `aws ssm put-parameter --name /generative-canopy/infrared/api-key --type SecureString --value …`
2. Set `infrared.monthlyCallBudget`.
3. Set `engines.heat.precompute` to `infrared`.
4. Run precompute from the laptop with
   `CANOPY_INFRARED_KEY_PARAM=/generative-canopy/infrared/api-key` and
   `CANOPY_LEDGER_TABLE=<LedgerTableName>`, so laptop and cloud share one call ledger.
5. The surrogate retrains on the new runs at the end of precompute. Keep `build/app-data` on the
   laptop: its `pipeline-data/work/` folder is the training set (S3 deletes its copy after 30
   days).

**Real priority places.** Run `uv run python scripts/fetch_priority_places.py`, check
`package/places/_report.json`, then do the "District data" row above. The app marks every
non-fetched place type with an asterisk.

**Logs and failures:**

- Every function logs to `/generative-canopy/generative-canopy-app` (30 days).
- A failed run sets `results/<hash>/status.json` to `failed`, with the error, and the app shows
  it. The Step Functions console has the execution history.
- The HTTP API is throttled to 10 requests a second (burst 20). Past that, API Gateway answers
  429 and the app says the planner is busy.

## What is synthetic

The full list is in [datasets.md](datasets.md); in short:

| Item | Today | Real source |
|---|---|---|
| Bus stops, subway entrances, older adult centers | Synthetic | `scripts/fetch_priority_places.py` |
| Schools, public housing, playgrounds, shopping streets | Approximate, from MapPLUTO and Parks | Same script (schools, NYCHA) |
| Candidate planting sites | Synthetic: spaced along curbs (LION, sidewalks) avoiding today's trees, and inside eligible lots (MapPLUTO) | Forestry Planting Spaces (the fetch script gets them; not yet wired in) and agreed lot rules |
| Shade | Geometric stand-in | Technion's street tables and shade curves; hourly rasters if shared |
| Heat | Stand-in plus surrogate | Infrared.City precompute plus surrogate |
| Canopy target | 30 % default | Urban Forest Plan district figure, if any |

## Open questions

1. **District canopy targets.** Does the Urban Forest Plan give one for Bx2, Bk5 or Qn4? (item 2
   in [WAITING-ON-YOU.md](WAITING-ON-YOU.md))
2. **Technion.** Proposed in [technion-integration.md](technion-integration.md): the tool reads the
   street tables and shade curves behind Technion's calculator and applies them to every setting.
   Its seven questions for the lab are open, starting with permission to use the tables. The
   pipeline has no engine for the street tables yet, and the scaffold's hours (9 AM to 7 PM) differ
   from Technion's SAI window (8 AM to 5 PM).
3. **Infrared.city.** Written confirmation on publishing UTCI maps publicly, run caps and the
   license start date (tokens arrive monthly, so the start date sets how many are usable by May).
   The budget guard in `heat/` still counts calls; it should count tokens (10 per tile for standard UTCI).
4. **Candidate sites.** Use Forestry Planting Spaces as the street candidates outright, or as a
   filter on the sidewalk grid? Which private lot types count for "Yards and institutions"?
5. **Who plants.** The landing page's legend has six owner groups. The tool adds three more:
   apartment buildings, other public land, and industrial and other. They are marked as
   placeholders in `config/app.json`. Are these nine the groups the plan uses?
6. **Staging after review.** Keep the random CloudFront address, or move it under the landing
   page's domain (for example `tool.generativecanopy.urbantech.info`) with the same password gate?
