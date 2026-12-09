"""Render the dataset registry (config/datasets.json) as docs/app/datasets.md.

    uv run python scripts/render_datasets.py          # write the page
    uv run python scripts/render_datasets.py --check  # fail if the page is out of date

The registry is the single list of every dataset the tool uses or plans to use, with its status
(packaged, fetched, derived, approximate, synthetic, planned, candidate). The app shows it under
"About the data". planRef is left blank for comparison with the planning documents.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "config" / "datasets.json"
OUT = ROOT / "docs" / "app" / "datasets.md"

ORDER = ["packaged", "fetched", "derived", "approximate", "synthetic", "planned", "candidate"]
MEANING = {
    "packaged": "Real data in the v1.1 package, used as is",
    "fetched": "Real data read from its source when the tool's data is built; not in the package",
    "derived": "Computed here from packaged data",
    "approximate": "Stand-in built from real data until the proper source is fetched",
    "synthetic": "Made up so the tool runs end to end; replace before any real use",
    "planned": "Will be used; not wired in yet",
    "candidate": "Under discussion",
}


def cell(s: object) -> str:
    if isinstance(s, list):
        s = "; ".join(str(x) for x in s)
    return str(s or "").replace("|", "\\|").replace("\n", " ")


def render() -> str:
    reg = json.loads(SRC.read_text())
    ds = reg["datasets"]
    lines = [
        "# Dataset registry",
        "",
        f"Generated from `config/datasets.json` (as of {reg.get('asOf', 'n/a')}) by `scripts/render_datasets.py`;",
        "edit the JSON, not this page. The same list appears in the app under *About the data*.",
        "The `Plan ref` column is for matching each entry to the planning documents.",
        "",
        "| Status | Meaning | Count |",
        "|---|---|---|",
    ]
    for st in ORDER:
        n = sum(1 for d in ds if d["status"] == st)
        if n:
            lines.append(f"| {st} | {MEANING[st]} | {n} |")
    for st in ORDER:
        group = [d for d in ds if d["status"] == st]
        if not group:
            continue
        lines += ["", f"## {st.capitalize()}", "", "| Dataset | Provider, vintage | Source | Used for | App files | Caveats | Plan ref |", "|---|---|---|---|---|---|---|"]
        for d in group:
            lines.append(
                f"| **{cell(d['name'])}** `{d['id']}` | {cell(d['provider'])}, {cell(d['vintage'])} | {cell(d['source'])} "
                f"| {cell(d['usedFor'])} | {cell(d['appFiles'])} | {cell(d['caveats'])} | {cell(d.get('planRef'))} |"
            )
    unknown = sorted({d["status"] for d in ds} - set(ORDER))
    if unknown:
        raise SystemExit(f"unknown status values in the registry: {unknown}")
    return "\n".join(lines) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    text = render()
    if a.check:
        if not OUT.exists() or OUT.read_text() != text:
            sys.exit(f"{OUT.relative_to(ROOT)} is out of date: run scripts/render_datasets.py")
        return
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
