# Known issues: review of Dec 7, 2026

> **Update, Dec 8, 2026.** The design locked that day ([ui-rescope.md](ui-rescope.md)) changed several
> items below. The review is kept as written; this note says what holds now.
>
> - **Issue 3 is fixed.** Below 900 px the map fits the district with a small padding (24 px), so
>   the district is framed on phones (`app/src/map/MapView.tsx:108-109`).
> - **Issue 4 is fixed.** Results are shown only for the setting they belong to
>   (`app/src/state/store.ts`). While the next setting loads, the title and headline say
>   "Loading…" and the map keeps the previous trees; after a failed read the old trees and numbers
>   are gone and one message says why.
> - **Issue 5 has changed.** The app no longer polls a run, so one failed status check can no
>   longer stop it. There is still no retry button: after a failed read, moving any control (or
>   moving it back) or reloading the page tries again.
> - **Issue 6 is fixed.** Only sites inside the district line are eligible, so no tree is placed or
>   counted in the 300 m buffer, and shade and heat summaries cover the district only
>   (`pipeline/src/canopy_pipeline/select.py`, `run.py`; results `r5`). In the placeholder data this
>   cut tree counts by 24% in Bronx 2 and Brooklyn 5 and 36% in Queens 4; canopy barely moved.
> - **Issues 1 and 16 are resolved by removal.** The public stack (`infra/app/template.yaml`) no
>   longer has an API: the `/api/*` route, its Lambda, the Step Functions pipeline and its
>   functions are gone. The stack serves stored files only, so no request can start a run. This
>   also removes issue 14 (no origin secret is left). On-demand building remains for local
>   development only (`uv run canopy serve --on-demand`).
> - **Issue 7 is narrower.** No deployed server hashes settings any more. `deploy_app.sh data` now
>   stops if the served `data/<v>/config.json` has a different `resultsVersion` from
>   `config/app.json`, or if any setting is not built under it.
> - **"Behind the decisions"** below is rewritten to what is still behind.

A read-through of the scaffold on this branch: the pipeline and AWS stack, and the web app. Tests
pass (`pytest` 41, `vitest` 30) and the linters are clean; the issues below are in what the tests do
not cover. "Run" means the reviewer reproduced it; "read" means it was confirmed in the code only.

## Fix or decide before anyone outside the team gets the address

| # | Issue | Where | Checked |
|---|---|---|---|
| 1 | **Anyone can start runs without limit.** `POST /api/scenarios` has one shared limit of 10 requests a second and nothing per visitor. Each new setting starts a run and stores about 2 MB for good. A script could start hundreds of thousands of runs a day (the reviewer's estimate: about $300 and 1.5 TB a day) and lock real visitors out. No request can reach Infrared.city, so this is AWS cost only. **Recommended:** now that every setting is prebuilt, take the route and the on-demand pipeline out of the public stack (item 9 in [WAITING-ON-YOU.md](WAITING-ON-YOU.md)). That also removes issues 4, 5, 14 and 16. | `infra/app/template.yaml:127-135`, `pipeline/src/canopy_pipeline/api.py:37-56` | read |
| 2 | **Fixed Dec 7.** The full deploy stopped after the data upload, before the app upload (`gz: unbound variable`). | `scripts/deploy_app.sh:92` | run |
| 3 | **On phones the map does not frame the district.** The fit assumes 620 px of side panels, so on a 390 px screen it is skipped: Bronx 2 sits in a corner and Brooklyn 5 shows an empty map. | `app/src/map/MapView.tsx:110-111` | run |
| 4 | **Old numbers under a new title.** While a run is queued, or after it fails, the results panel and map keep the previous setting's trees and numbers with no "working" mark. | `app/src/panels/ResultsPanel.tsx:39`, `app/src/state/store.ts:86,98` | run |
| 5 | **A failed request cannot be retried** without reloading the page; one failed status check is enough. | `app/src/App.tsx:31-51`, `app/src/lib/api.ts:54-68` | run |

## Results that are wrong or can go stale

| # | Issue | Where | Checked |
|---|---|---|---|
| 6 | **A quarter to a third of new trees are placed outside the district**, in the 300 m buffer (Queens 4: 37%, Brooklyn 5: 26%, Bronx 2: 23% at a 30% target). They count in the tree total and in "who plants"; shade and heat summaries also cover the buffer. Only canopy inside the district counts toward the target. | `pipeline/src/canopy_pipeline/select.py:63,115`, `scripts/build_app_data.py:329,398` | run |
| 7 | **The results version lives in three places** that a deploy does not keep in step. After a bump, the browser can keep loading old results while the server hashes with the new version; the app only logs a warning. | `scripts/deploy_app.sh:145-146`, `pipeline/Dockerfile:18`, `app/src/lib/api.ts:56-57` | run |
| 8 | **"Immutable" results can be replaced** by a later upload under the same name, and browsers keep the old copy for up to a year. | `scripts/deploy_app.sh:108,115` | read |
| 9 | **A missing shade share shows as "0%"** (for example public housing in Queens 4, which has no such places in the data). | `app/src/panels/ResultsPanel.tsx:158` | run |
| 10 | **Results can be labelled `technion-drop` when the stand-in shade answered.** | `pipeline/src/canopy_pipeline/shade/__init__.py:102-128` | run |

## Technion raster drop (the optional route)

| # | Issue | Where | Checked |
|---|---|---|---|
| 11 | **An ingest rewrites live district files in place**, under the current results version, while running functions still hold the old ones; a second ingest overwrites the only backup. | `pipeline/src/canopy_pipeline/prep.py:113-146`, `aws/handlers.py:121-129` | read |
| 12 | **A drop with a missing or unreadable file fails without a report**, which a partly uploaded folder will trigger. The function also asks for 6 GB of memory, more than some new AWS accounts allow. | `pipeline/src/canopy_pipeline/shade/technion.py:119-140`, `infra/app/template.yaml:327-351` | run |

## Cost guard and secrets

| # | Issue | Where | Checked |
|---|---|---|---|
| 13 | **The Infrared.city spend count falls back to a local file** when the table name is not set, with no warning. A second laptop or a fresh checkout then starts from zero. | `pipeline/src/canopy_pipeline/heat/ledger.py:44-52,87-89`, `scripts/deploy_app.sh:64` | read |
| 14 | **The origin secret is held in a Lambda environment variable**, readable by anyone who can view the function's settings, and the check is skipped if the variable is empty. | `infra/app/template.yaml:149`, `aws/handlers.py:61-63` | read |

## Smaller items

| # | Issue | Where |
|---|---|---|
| 15 | On phones the map and its controls cannot be seen together; sliders and buttons are small for touch. | `app/src/styles.css:121-233` |
| 16 | Each click on a strategy or district starts a run that cannot be cancelled; several people opening one new link each start one. | `app/src/state/store.ts:82-87`, `pipeline/src/canopy_pipeline/api.py:45-52` |
| 17 | Every priority-slider step rebuilds the full map texture (about 32 MB for Brooklyn 5) although nothing visible changes. | `app/src/map/MapView.tsx:133-150`, `app/src/map/layers.ts:334-358` |
| 18 | Server error text reaches users word for word. | `app/src/lib/api.ts:55,63` |
| 19 | A bad camera value in the link blanks the page; empty values in the link become zeros, not defaults. | `app/src/state/url.ts:22,48-69` |
| 20 | The local dev server serves files outside its folders (local use only). | `pipeline/src/canopy_pipeline/devserver.py:79,83` |
| 21 | A very large number in a request body raises an error the API does not catch. | `pipeline/src/canopy_pipeline/api.py:37-41` |
| 22 | No tests for the request and polling code, the store, the DynamoDB ledger, the S3 store or the state machine; `sun.test.ts` tests code the app does not call. | `app/src/lib`, `pipeline/tests` |

## Behind the decisions

Rewritten Dec 8. The three strategies, the sliders, the hours and building every setting ahead,
fully simulated, are now in the pipeline ([ui-rescope.md](ui-rescope.md)). Still behind (the
code checklist is in [heat-model.md](heat-model.md)):

- **No engine reads Technion's Shade Index (SI) and Shade Availability Index (SAI).** These are the
  BDAR lab at the Technion's measures of shade on streets and sidewalks. The shade headline is the
  tool's own figure, the share of sidewalk in shade, from the geometric stand-in
  ([technion-integration.md](technion-integration.md)).
- **The browser does not draw new-crown shadows.** Hourly shade is still built in the pipeline and
  stored per setting.
- **Shade is drawn on sidewalks only**, not over the whole 3D scene.

## What held up

- No request from the web can reach Infrared.city: the public route always uses the free engines,
  and the spend counter in DynamoDB is atomic.
- The browser and the server compute the same setting id: 45 named cases and 12,000 random ones,
  no differences.
- Storage is private behind CloudFront, which can read only the served folders; request fields
  never reach a storage path.
- Tree placement kept every spacing and per-lot rule on the real district data (13,793 trees, no
  violations).
- Raster orientation and the Technion file conversions came out right.
- The "synthetic" labels show at every screen size.
