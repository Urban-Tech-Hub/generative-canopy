#!/usr/bin/env bash
# Get a working copy of the planning tool's data. See CONTRIBUTING.md.
#
#   scripts/dev_setup.sh kit FILE [DEST]  unpack a starter kit: the three districts' files and the
#                                          planting sites, enough for `canopy place`, `canopy
#                                          precompute` and the app (about 390 MB unpacked; no downloads)
#   scripts/dev_setup.sh sources          download what a full rebuild reads (about 2.9 GB, 9 GB on
#                                          disk): package GeoPackages and land cover from the v1.1
#                                          release, TNC's Practical Canopy 2026 from Zenodo, NYC
#                                          Parks' planting spaces from NYC Open Data
#   scripts/dev_setup.sh build            rebuild from those sources: planting sites, the check,
#                                          district files, the surrounding city (about 5 minutes)
#   scripts/dev_setup.sh pack             maintainers: write a starter kit from the local builds
#
# Everything lands in package/, work/ and build/, which git ignores.
set -euo pipefail
cd "$(dirname "$0")/.."

STORE=build/app-data
SITES=work/planting_land/out
TNC=work/tnc_practical_canopy_2026
ZENODO=https://zenodo.org/api/records/22117856/files
RELEASE=https://github.com/Urban-Tech-Hub/generative-canopy/releases/download/v1.1
V=$(python3 -c 'import json; print(json.load(open("config/app.json"))["dataVersion"])')
R=$(python3 -c 'import json; print(json.load(open("config/app.json"))["resultsVersion"])')

kit() {
  local file=${1:?usage: scripts/dev_setup.sh kit FILE [DEST]} dest=${2:-.}
  mkdir -p "$dest"
  tar -xzf "$file" -C "$dest"
  echo "unpacked into $dest: $STORE/{data,pipeline-data}/$V and $SITES"
  echo "next: uv run canopy place --district 202"
}

pack() {
  local out=work/dev-kit/canopy-dev-kit-$R.tar.gz cd files=()
  for cd in 202 305 404; do
    for f in grid.npz heat.npz candidates.npz meta.json owners.json; do
      files+=("$STORE/pipeline-data/$V/$cd/$f")
    done
    files+=("$SITES/${cd}_tree_sites.gpkg" "$SITES/${cd}_lots.csv")
  done
  mkdir -p work/dev-kit
  # the browser's files, the pipeline's inputs and the planting sites; no results, no rasters
  tar -czf "$out" --exclude='*.prev.*' "$STORE/data/$V" "${files[@]}" "$SITES/summary.json"
  echo "wrote $out ($(du -h "$out" | cut -f1)): share it with contributors, who run scripts/dev_setup.sh kit FILE"
}

sources() {
  scripts/deploy_app.sh inputs # vectors and canopy GeoPackages, checked against docs/manifest.json
  local cd name
  for cd in 202 305 404; do
    name=landcover_2021_6in_$cd.tif
    [[ -s package/$cd/$name ]] && continue
    curl -fL -C - --retry 5 --retry-all-errors -o "package/$cd/$name.part" "$RELEASE/$name"
    mv "package/$cd/$name.part" "package/$cd/$name"
  done
  mkdir -p "$TNC/datalayer"
  if [[ ! -s $TNC/nyc_practicalcanopy_2026rel_communitydist.csv ]]; then
    curl -fL --retry 5 -o "$TNC/summary_results_csv.zip" "$ZENODO/nyc_practicalcanopy_2026release_summary_results_csv.zip/content"
    unzip -o -j "$TNC/summary_results_csv.zip" -d "$TNC"
  fi
  if [[ ! -s $TNC/datalayer/nyc_practicalcanopy_datalayer_2026release.gpkg ]]; then
    # 1.8 GB; Zenodo throttles single connections, so fetch it in parallel ranges
    uv run python scripts/pdl.py "$ZENODO/nyc_practicalcanopy_datalayer_2026release_gpkg.zip/content" "$TNC/datalayer.zip"
    unzip -o -j "$TNC/datalayer.zip" -d "$TNC/datalayer"
    rm "$TNC/datalayer.zip"
  fi
  [[ -s work/planting_land/parks/forestry_planting_spaces_404.json ]] || uv run python -I scripts/planting_land.py --fetch
  echo "sources are in place: run scripts/dev_setup.sh build"
}

build() {
  uv run python -I scripts/planting_land.py        # the planting sites files
  uv run python -I scripts/check_planting_sites.py # refuse a file the tool could not ingest
  uv run python scripts/build_app_data.py          # district files for the pipeline and the browser
  uv run python scripts/build_context.py           # the surrounding city (needs the network once)
  echo "built $STORE: run uv run canopy precompute, then uv run canopy serve --app app/dist"
}

case "${1:-}" in
  kit) kit "${@:2}" ;;
  sources) sources ;;
  build) build ;;
  pack) pack ;;
  *) sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'; exit 1 ;;
esac
