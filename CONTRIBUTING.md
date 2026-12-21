# Contributing: quickstart

For people joining the Generative Canopy planning tool. It takes you from nothing to a running
copy and a first pull request. Allow about 30 minutes.

This repository is **public**. Read [House rules](#house-rules) before your first push.

- [1. Tools](#1-tools)
- [2. Fork and clone](#2-fork-and-clone)
- [3. Environment](#3-environment)
- [4. Data](#4-data)
- [5. Run it](#5-run-it)
- [6. Find your way around](#6-find-your-way-around)
- [7. Make a change](#7-make-a-change)
- [8. Open a pull request](#8-open-a-pull-request)
- [House rules](#house-rules)
- [When something fails](#when-something-fails)

## 1. Tools

| Tool | Version | Install (macOS) | For |
|---|---|---|---|
| git, and a GitHub account | any | `xcode-select --install` | everything |
| [uv](https://docs.astral.sh/uv/) | current | `curl -LsSf https://astral.sh/uv/install.sh \| sh` | Python and its packages. It installs Python 3.12 itself |
| Node | 20 or newer | `brew install node` | the web app |
| [GitHub CLI](https://cli.github.com/) (optional) | any | `brew install gh` | forking and pull requests from the terminal |
| [QGIS](https://qgis.org/) (optional) | any | download | looking at GeoPackages and GeoJSON |

Use uv for all Python work here: `uv sync`, `uv add`, `uv run`. Do not use pip, conda or poetry;
the lockfile (`uv.lock`) is what keeps everyone on the same versions. On Windows, work in WSL.

## 2. Fork and clone

You work in your own fork and send pull requests to `Urban-Tech-Hub/generative-canopy`.

```bash
gh repo fork Urban-Tech-Hub/generative-canopy --clone
cd generative-canopy
git remote -v          # origin = your fork, upstream = Urban-Tech-Hub
```

Without the GitHub CLI: press Fork on the repository's GitHub page, then

```bash
git clone git@github.com:<your-username>/generative-canopy.git
cd generative-canopy
git remote add upstream https://github.com/Urban-Tech-Hub/generative-canopy.git
```

## 3. Environment

```bash
uv sync                          # creates .venv and installs everything, pipeline included
(cd app && npm ci)               # the web app's packages
```

Check it, with no data at all:

```bash
uv run pytest -q pipeline        # about 70 tests on a tiny made-up district
uv run ruff check pipeline scripts
(cd app && npm test && npm run typecheck)
```

All three should pass on a fresh clone. If they do not, stop and ask.

## 4. Data

The data is too large for git. `package/`, `work/` and `build/` hold it locally and are ignored.
Pick one of two ways in.

**A. Starter kit (an 82 MB file, about 390 MB unpacked, two minutes).** Enough to run the pipeline, the placement engines
and the app on the three real districts. Ask the project lead for `canopy-dev-kit-r13.tar.gz`, then:

```bash
scripts/dev_setup.sh kit ~/Downloads/canopy-dev-kit-r13.tar.gz
```

It unpacks the district files (`build/app-data/`) and the planting sites
(`work/planting_land/out/`).

**B. Full rebuild from sources (about 2.9 GB to download, 9 GB on disk).** The download time depends on your connection; the build takes about five minutes. You
need this if you change the planting land layer or anything else upstream of the district files.

```bash
scripts/dev_setup.sh sources     # v1.1 package files, TNC Practical Canopy 2026, Parks' planting spaces
scripts/dev_setup.sh build       # planting sites, the check, district files, the surrounding city
```

`build` reads the network once, for the surrounding city (NYC Open Data). You can start with A and
do B later; B overwrites what A unpacked.

## 5. Run it

```bash
uv run canopy place --district 202       # placement engines compared on Bronx 2; stores nothing
uv run canopy precompute                 # every setting, 16 per district (a minute or two)
(cd app && npm run build)
uv run canopy serve --app app/dist       # http://127.0.0.1:8787
```

Open the address, pick a district and switch on a kind of land. The banner says the results are
synthetic; that is correct ([docs/app/README.md](docs/app/README.md), "What is synthetic").

For work on the web app itself, run `npm run dev` in `app/` beside `uv run canopy serve`.

## 6. Find your way around

Read these in order; the first is the long one.

1. [docs/app/README.md](docs/app/README.md): what the tool does, how it is built, what is real.
2. [docs/app/integration.md](docs/app/integration.md): the places your work plugs in.
3. The page for your point: [planting-sites-contract.md](docs/app/planting-sites-contract.md) or
   [placement-api.md](docs/app/placement-api.md).
4. Your brief, which the project lead sends you. Briefs name people and dates, so they are not in
   this repository.

```
app/                        the web app (React, deck.gl)
pipeline/src/canopy_pipeline/
  placement/                placement engines and their rules           <- integration point 3
  sites.py, landclass.py    the planting sites format, the owner split  <- integration point 2
  select.py, run.py         switches -> trees; the four steps per setting
  shade/, heat/             shade and heat engines
pipeline/tests/             pytest, on a made-up district
scripts/planting_land.py    TNC + Parks + MapPLUTO -> planting sites file
scripts/check_planting_sites.py   checks that file
scripts/build_app_data.py   package + planting sites -> district files
scripts/dev_setup.sh        data for a working copy (step 4)
config/app.json             land classes, tiers, sizes, switches, engines, versions
config/datasets.json        the dataset registry                        <- integration point 1
docs/app/                   how it works; the specifications
```

## 7. Make a change

Start every piece of work from an up-to-date `main`, on its own branch:

```bash
git checkout main
git pull upstream main
git checkout -b placement/pack-in-rows     # area/short-description
```

**Work in small pull requests, about one for each day you work.** Push what you have at the end
of the day, even when it is not finished, and start the next day from a fresh `main`. A small
pull request is one the project lead can read in ten minutes: one idea, a test, and the evidence
below. They are reviewed and merged as they come, so the prototype on `main` grows with your work
and nobody has a large merge to untangle at the end of the month.

- Split a large task into steps that each leave `main` working: a function and its test first,
  then the code that calls it.
- Work that is not ready to be used goes in switched off (not registered, or behind a config
  value that stays at its old setting), not held back on your branch.
- A branch that lives longer than two or three days is a sign the step is too big. Say so and
  ask how to split it.
- Exploratory work is welcome as a pull request marked Draft, or as a notebook or note under
  `work/` that you describe in an issue. It does not need to be finished to be shared.

Before every commit:

```bash
uv run ruff check pipeline scripts --fix
uv run pytest -q pipeline
uv run python scripts/render_datasets.py --check     # only if you touched config/datasets.json
(cd app && npm test && npm run typecheck)            # only if you touched app/ or config/app.json
```

The code is linted, not auto-formatted. Do not run `ruff format` over existing files: it rewrites
most of them and buries your change. New code needs a test. New Python packages go in with `uv add <package>`
(`uv add --dev` for tools), and `pyproject.toml` and `uv.lock` are committed together.

Commit messages: one line in the imperative saying what changes ("Add a size column to the
planting sites file"), then a blank line and the why, if it is not obvious.

## 8. Open a pull request

```bash
git push -u origin placement/pack-in-rows
gh pr create --repo Urban-Tech-Hub/generative-canopy --base main --draft
```

In the description:

- **What and why**, in two or three sentences.
- **Evidence.** For placement: the `uv run canopy place` table, before and after. For the planting
  land layer: the output of `scripts/check_planting_sites.py`, and what moved in `summary.json`.
- **Do results change?** Say yes or no. If yes, the project lead bumps `resultsVersion` and
  rebuilds; do not bump it yourself.
- **Open questions** you want answered in review.

Mark it Ready for review when the checks pass. The project lead reviews and merges. If a review
is blocking you, say so at the team meeting. Keep your fork current with `git pull upstream main`
on `main`, then `git rebase main` on your branch.

Questions that are not about a specific change go in a GitHub issue, so the answer is kept.

## House rules

- **The repository is public.** Commit no emails, phone numbers, correspondence, budgets or
  meeting notes. Internal planning documents stay in the project Drive.
- **No private owner names**, in code, data, logs or pull requests. Land class and BBL are enough.
- **No secrets.** No API keys, passwords or `.env` files. The Infrared.city key lives in AWS and
  never in the repository.
- **No data in git.** Nothing from `package/`, `work/` or `build/`. Describe how to rebuild it
  instead.
- **No paid calls and no deploys.** Contributors do not run `scripts/deploy_app.sh` (other than
  `inputs`), `scripts/deploy_site.sh`, or the Infrared.city engine. The stand-in engines are free.
- **Credit sources.** A new dataset gets an entry in `config/datasets.json` with its license
  before any code reads it. TNC's layers are non-commercial and share-alike.
- **Say what is synthetic.** If you add a placeholder, mark it as one in the registry or config.

## When something fails

| Symptom | Cause and fix |
|---|---|
| `missing .../202_tree_sites.gpkg` | No planting sites: step 4, A or B |
| `... is not a valid planting sites file: missing column(s) ground` | Sites written before Dec 10, 2026: unpack a current kit, or run `scripts/dev_setup.sh build` |
| `FileNotFoundError: ... pipeline-data/v1/202/grid.npz` | No district files: step 4 |
| The app says "This combination has not been built yet" | Run `uv run canopy precompute` |
| The app says the stored data is from another version | `git pull upstream main`, rebuild the app, and get a current kit |
| `PlacementError: ... pairs of sites stand too close` | Your engine broke a hard rule; [placement-api.md](docs/app/placement-api.md), "Hard rules" |
| Zenodo download crawls | Expected on one connection; `dev_setup.sh sources` already uses `scripts/pdl.py` |
| `gdal` or `pdal` errors | Only the raster scripts of the data package need them; none of the above does |
