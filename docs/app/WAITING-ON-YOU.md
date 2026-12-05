# Waiting on you

Tasks the cloud session could not do: the sites are blocked from it, it needs your accounts, or
it needs a decision. Each has the step to run from your laptop. The tool works without them; the
affected pieces are synthetic or approximate until they are done (see [datasets.md](datasets.md)).

| # | Task | Why it was deferred | What to do |
|---|---|---|---|
| 1 | Share the planning docs from your Claude project | Not reachable from the cloud session | Paste them, link Claude Docs or Google Drive files, or commit them to `docs/planning/`; then compare against [datasets.md](datasets.md) (`planRef` column) |
| 2 | Check the Urban Forest Plan for district canopy targets | nyc.gov is blocked from the cloud session | Look in the [plan PDF](https://www.nyc.gov/assets/climate/downloads/pdfs/NYC-Urban-Forest-Plan-2026.pdf) for Bx2, Bk5, Qn4; put any district figure in `config/app.json` → `districts[].target` with `districtSpecific: true`, then bump `resultsVersion` |
| 3 | Fetch real priority places and planting spaces | NYC Open Data and MTA hosts are blocked from the cloud session | `uv run python scripts/fetch_priority_places.py` (bus stops, subway entrances, older adult centers, schools, NYCHA developments, Forestry Planting Spaces); rebuild with `scripts/deploy_app.sh data` |
| 4 | Infrared.City API access | Needs their API documentation and a key | Store the key with `aws ssm put-parameter --name /generative-canopy/infrared/api-key --type SecureString --value …`; send the API docs so `InfraredHeat` can be wired; set `infrared.monthlyCallBudget` |
| 5 | Agree the shade file format with the Technion lab | Their deliverable is TBD | Send them [shade-drop-contract.md](shade-drop-contract.md) and confirm or amend it |
| 6 | Deploy the AWS stack | Needs your AWS credentials and Docker | `scripts/deploy_app.sh` (see [README.md](README.md#deploy-from-your-laptop)) |
