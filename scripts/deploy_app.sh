#!/usr/bin/env bash
# Deploy the planning tool (app/, infra/app/) to its own staging CloudFront distribution.
# Run from a laptop with the AWS CLI, Node 20+ and uv. Separate from the
# landing page (scripts/deploy_site.sh), which it never touches.
#
#   scripts/deploy_app.sh             everything below, in order
#   scripts/deploy_app.sh inputs      the 6 GeoPackages the build needs, from the v1.1 release
#   scripts/deploy_app.sh build-data  district files from package/ (scripts/build_app_data.py), then the
#                                     surrounding city from NYC Open Data (scripts/build_context.py)
#   scripts/deploy_app.sh results     all 16 settings per district (canopy precompute; prebuild fills gaps)
#   scripts/deploy_app.sh stack       create/update the stack (plain CloudFormation)
#   scripts/deploy_app.sh data        upload data/, pipeline-data/ and results/
#   scripts/deploy_app.sh app         build and upload the React app
#   scripts/deploy_app.sh url         print the staging address
#
# The stack serves stored files only: every setting must be built before `data` uploads it, and
# `data` refuses to upload if one is missing. The staging site is unlisted, noindex and
# behind the landing page's shared password. Its address is set with STAGING_DOMAIN (see stack), and
# is not written in this public repository.
set -euo pipefail
cd "$(dirname "$0")/.."

STACK=generative-canopy-app
REGION=us-east-1
STORE=build/app-data
DATA_VERSION=$(python3 -c 'import json; print(json.load(open("config/app.json"))["dataVersion"])')

out() {
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
    --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text
}

inputs() {
  # Only the vector and canopy GeoPackages (0.9 GB in all), not the 6.8 GB of rasters, checked
  # against docs/manifest.json. package/ is gitignored.
  local cd name url
  for cd in 202 305 404; do
    mkdir -p "package/$cd"
    for name in "vectors_$cd.gpkg" "tree_canopy_2021_$cd.gpkg"; do
      [[ -s "package/$cd/$name" ]] && continue
      url="https://github.com/Urban-Tech-Hub/generative-canopy/releases/download/v1.1/$name"
      curl -fL -C - --retry 5 --retry-all-errors -o "package/$cd/$name.part" "$url"
      mv "package/$cd/$name.part" "package/$cd/$name"
    done
  done
  python3 - <<'PY'
import hashlib, json, sys
bad = 0
for f in json.load(open("docs/manifest.json"))["files"]:
    if f["file"].endswith(".gpkg"):
        p = f"package/{f['district']}/{f['file']}"
        ok = hashlib.sha256(open(p, "rb").read()).hexdigest() == f["sha256"]
        bad += not ok
        print("ok  " if ok else "BAD ", p)
sys.exit(bad)
PY
}

build_data() {
  # needs package/<cd>/ (see inputs) and the geo tools in pyproject
  [[ -s package/404/tree_canopy_2021_404.gpkg ]] || inputs
  uv run python scripts/build_app_data.py
  # the light-gray city around each district; fetched once, then kept in package/context/
  uv run python scripts/build_context.py
}

results() {
  # Every setting a board can reach, 16 per district (48 in all), each fully simulated with the
  # precompute engines. Both commands skip settings already stored: prebuild only fills gaps left
  # by a failed or partial precompute. With the stand-in engines this is free; with Infrared.City,
  # precompute spends the monthly call budget.
  CANOPY_DATA_DIR="$STORE" uv run canopy precompute
  CANOPY_DATA_DIR="$STORE" uv run canopy prebuild
}

# The browser hashes each setting with resultsVersion from the served data/<v>/config.json, so
# that file must match config/app.json and every setting must be stored under it.
check_results() {
  CANOPY_DATA_DIR="$STORE" uv run python - "$STORE/data/$DATA_VERSION/config.json" <<'PY'
import json, sys
from canopy_pipeline.cli import all_settings
from canopy_pipeline.config import load_config
from canopy_pipeline.run import is_ready
from canopy_pipeline.scenario import normalize, scenario_hash
from canopy_pipeline.store import store_from_env

cfg, store = load_config(), store_from_env()
served = json.load(open(sys.argv[1]))["resultsVersion"]
if served != cfg["resultsVersion"]:
    sys.exit(f"{sys.argv[1]} has resultsVersion {served}, config/app.json has {cfg['resultsVersion']}: run build-data")
todo = all_settings(cfg)
# every combination of the switches, none included: 2^4 = 16 per district, 48 for three districts
expected = len(cfg["districts"]) * 2 ** len(cfg["strategies"])
if len(todo) != expected:
    sys.exit(f"the pipeline lists {len(todo)} settings, config/app.json implies {expected}")
missing = [sc for sc in todo if not is_ready(store, scenario_hash(normalize(sc, cfg)))]
if missing:
    sys.exit(f"{len(missing)} of {len(todo)} settings are not built for {cfg['resultsVersion']}: run results")
print(f"all {len(todo)} settings built for {cfg['resultsVersion']}")
PY
}

# The id of the public hosted zone holding a domain: the closest parent that has one.
zone_for() {
  local name=$1 id
  while [[ "$name" == *.* ]]; do
    id=$(aws route53 list-hosted-zones-by-name --dns-name "$name" \
      --query "HostedZones[?Name=='$name.' && !(Config.PrivateZone)].Id" --output text)
    [[ -n "$id" ]] && { echo "${id#/hostedzone/}"; return; }
    name=${name#*.}
  done
}

stack() {
  # Plain CloudFormation: buckets, the ledger table, CloudFront and the optional budget. No IAM
  # resources, so no capabilities are needed. Optional, and kept by the stack once set:
  #   ALERT_EMAIL      where the monthly cost alert goes
  #   STAGING_DOMAIN   custom domain for the tool, in a Route 53 zone of this account
  # Password gate: the landing page's .site-auth (gitignored, one line "user:password"). "off" in
  # it removes the gate. With no file, the stack keeps what it has.
  local params=() zone auth
  [[ -n "${ALERT_EMAIL:-}" ]] && params+=(AlertEmail="$ALERT_EMAIL")
  if [[ -n "${STAGING_DOMAIN:-}" ]]; then
    zone=$(zone_for "$STAGING_DOMAIN")
    [[ -n "$zone" ]] || { echo "No Route 53 zone in this account holds $STAGING_DOMAIN"; exit 1; }
    params+=(DomainName="$STAGING_DOMAIN" HostedZoneId="$zone")
  fi
  if [[ -f .site-auth ]]; then
    auth=$(head -n 1 .site-auth)
    if [[ "$auth" == "off" ]]; then
      params+=(BasicAuthUser= BasicAuthPassword=)
    else
      params+=(BasicAuthUser="${auth%%:*}" BasicAuthPassword="${auth#*:}")
    fi
  fi
  # empty-safe on macOS bash 3.2
  [[ ${#params[@]} -gt 0 ]] && params=(--parameter-overrides "${params[@]}")
  aws cloudformation deploy --region "$REGION" --stack-name "$STACK" \
    --template-file infra/app/template.yaml --no-fail-on-empty-changeset \
    --tags project=generative-canopy component=app \
    ${params[@]+"${params[@]}"}
  echo "Stack ready: $(out Url)"
}

# Upload one folder of the store with the right headers. Binary arrays are gzipped here
# (CloudFront compresses JSON itself but not application/octet-stream).
sync_tree() {
  local src=$1 dest=$2 cache=$3
  [[ -d "$src" ]] || { echo "skip $src (missing)"; return; }
  local gz
  gz=$(mktemp -d)
  # clear the trap as it fires: a RETURN trap outlives its function and would fire again in the
  # caller, where gz is not set (set -u then stops the deploy before the app upload)
  trap 'rm -rf "$gz"; trap - RETURN' RETURN
  (cd "$src" && find . -type f \( -name '*.u8' -o -name '*.u32' -o -name '*.f32' \) ! -name '*.prev.*' -print0 |
    while IFS= read -r -d '' f; do mkdir -p "$gz/$(dirname "$f")"; gzip -9 -n -c "$f" > "$gz/$f"; done)
  aws s3 sync "$src" "$dest" --exclude '*.u8' --exclude '*.u32' --exclude '*.f32' \
    --exclude '*status.json' --exclude '*.prev.*' --cache-control "$cache" --no-progress --only-show-errors
  aws s3 sync "$gz" "$dest" --content-encoding gzip --content-type application/octet-stream \
    --cache-control "$cache" --no-progress --only-show-errors
}

data() {
  local bucket dist
  bucket=$(out DataBucketName)
  dist=$(out DistributionId)
  [[ -f "$STORE/data/$DATA_VERSION/config.json" ]] || { echo "No $STORE/data/$DATA_VERSION: run build-data first"; exit 1; }
  check_results
  # served: district files (5 minutes; they change on re-ingest) and results (immutable)
  sync_tree "$STORE/data" "s3://$bucket/data" "public, max-age=300"
  sync_tree "$STORE/results" "s3://$bucket/results" "public, max-age=31536000, immutable"
  aws s3 sync "$STORE/results" "s3://$bucket/results" --exclude '*' --include '*/status.json' \
    --cache-control no-store --no-progress --only-show-errors
  # not served: pipeline inputs (never the local work/ files or ledger)
  aws s3 sync "$STORE/pipeline-data/$DATA_VERSION" "s3://$bucket/pipeline-data/$DATA_VERSION" \
    --no-progress --only-show-errors
  aws cloudfront create-invalidation --distribution-id "$dist" --paths "/data/*" \
    --query 'Invalidation.Id' --output text
}

app() {
  local bucket dist
  bucket=$(out AppBucketName)
  dist=$(out DistributionId)
  (cd app && npm ci && npm test && npm run build)
  # hashed assets never change; index.html is checked on every load
  aws s3 sync app/dist/assets "s3://$bucket/assets" --cache-control "public, max-age=31536000, immutable" \
    --no-progress --only-show-errors
  aws s3 cp app/dist/index.html "s3://$bucket/index.html" --cache-control "no-cache" \
    --content-type "text/html; charset=utf-8" --only-show-errors
  aws s3 sync app/dist "s3://$bucket" --delete --exclude "assets/*" --exclude index.html \
    --cache-control "public, max-age=300" --no-progress --only-show-errors
  aws cloudfront create-invalidation --distribution-id "$dist" --paths "/" "/index.html" \
    --query 'Invalidation.Id' --output text
  echo "Deployed: $(out Url)"
}

case "${1:-all}" in
  inputs) inputs ;;
  build-data) build_data ;;
  results) results ;;
  stack) stack ;;
  data) data ;;
  app) app ;;
  url) out Url ;;
  all)
    [[ -f "$STORE/data/$DATA_VERSION/config.json" ]] || build_data
    results
    stack
    data
    app
    ;;
  *) sed -n '2,17p' "$0"; exit 2 ;;
esac
