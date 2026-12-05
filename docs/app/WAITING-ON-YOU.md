# Waiting on you

These are the tasks the cloud session could not do. Each one is here because the sites involved
are blocked from the session, because it needs your accounts, or because it needs a decision.
Each row has the step to run from your laptop.

The tool works without them. Until they are done, the affected pieces stay synthetic or
approximate (see [datasets.md](datasets.md)).

| # | Task | Why it was deferred | What to do |
|---|---|---|---|
| 1 | Give the session GitHub access to this repository | Pushing `claude/aws-stack-scaffolding-ebsvxh` was refused (403): the Claude GitHub App is not installed for Urban-Tech-Hub/generative-canopy | Connect GitHub at <https://claude.ai/connect-github>, and install the Claude GitHub App on the organization at <https://github.com/apps/claude/installations/select_target> (or ask an org owner to). Then ask the session to push again, or use the bundle it sent you: `git fetch generative-canopy-app.bundle claude/aws-stack-scaffolding-ebsvxh:claude/aws-stack-scaffolding-ebsvxh` |
| 2 | Share the planning docs from your Claude project | Not reachable from the cloud session | Paste them, link Claude Docs or Google Drive files, or commit them to `docs/planning/`. Then compare them against [datasets.md](datasets.md) (`Plan ref` column) and the open questions in [README.md](README.md#open-questions) |
| 3 | Check the Urban Forest Plan for district canopy targets | nyc.gov is blocked from the cloud session | Look in the [plan PDF](https://www.nyc.gov/assets/climate/downloads/pdfs/NYC-Urban-Forest-Plan-2026.pdf) for Bx2, Bk5 and Qn4. Put any district figure in `config/app.json` → `districts[].target` with `districtSpecific: true`, then bump `resultsVersion` |
| 4 | Fetch real priority places and planting spaces | NYC Open Data and data.ny.gov are blocked from the cloud session | Run `uv run python scripts/fetch_priority_places.py`. The dataset IDs came from data.gov catalog pages and have not been opened from here: check the columns and counts in `package/places/_report.json` (and fix any ID in `SOURCES`). Older adult centers may come with addresses only; the script says so and keeps the synthetic ones. Then run `scripts/deploy_app.sh build-data`, bump `resultsVersion`, and run `precompute`, `data` and `app`. Set `SOCRATA_APP_TOKEN` if you hit throttling |
| 5 | Infrared.city key and license terms | Standard UTCI and the Pro license are decided; the key and written terms are not in hand | Once licensed, store the key with `aws ssm put-parameter --name /generative-canopy/infrared/api-key --type SecureString --value …`. Get written confirmation on publishing UTCI maps, run caps and the start date. The request mapping can then be written against their [SDK docs](https://infrared.city/docs/sdk/) |
| 6 | Agree the shade file format with the Technion lab | Their deliverable is not decided yet | Run `uv run canopy technion-kit`, then send them `build/app-data/outbox/technion/` with [shade-drop-contract.md](shade-drop-contract.md) and its four questions |
| 7 | Deploy the AWS stack | Needs your AWS credentials and Docker. The Lambda base image registry (public.ecr.aws) is also blocked from the cloud session, so the image has never been built | Run `ALERT_EMAIL=… scripts/deploy_app.sh` (see [README.md](README.md#deploy-from-your-laptop)). The first run builds the arm64 image; if that step fails, send the session the `sam build` output |
| 8 | Look at the staging site and decide on review access | Needs the deploy | Share the `*.cloudfront.net` address with partners as-is, or move it under the landing page's domain with its password gate (open question 6) |
