"""Write the two data blocks of config/growth.json from their sources.

    uv run python scripts/growth_inputs.py equations --ts6 PATH/TS6_Growth_coefficients.csv
    uv run python scripts/growth_inputs.py mix [--package package] [--since 2016]

equations   copies the growth equations of the Northeast region (reference city: Queens) from
            the USDA Forest Service Urban Tree Database, table TS6 of the data archive
            doi:10.2737/RDS-2016-0005 (the January 2020 release, errata applied). Download the
            archive from https://www.fs.usda.gov/rds/archive/catalog/RDS-2016-0005 and point
            --ts6 at Data/TS6_Growth_coefficients.csv. Nothing is fitted or rounded here.
mix         counts what NYC Parks planted in each district since a year, from the packaged
            tree points (vectors_<cd>.gpkg, layer forestry_tree_points: genusspecies and
            planteddate), and turns the counts into a share per size class with the species
            table in config/growth.json (speciesClass).

Everything else in config/growth.json is edited by hand and is kept as it is.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROWTH = ROOT / "config" / "growth.json"
REGION = "NoEast"
ARCHIVE = "USDA Forest Service Urban Tree Database, doi:10.2737/RDS-2016-0005, Data/TS6_Growth_coefficients.csv"
# (independent variable, predicted component) in TS6 -> the name used in config/growth.json
PARTS = {
    ("age", "dbh"): "dbhFromAge",
    ("dbh", "crown dia"): "crownFromDbh",
    ("dbh", "tree ht"): "heightFromDbh",
    ("dbh", "age"): "ageFromDbh",
}


def dump(obj, indent: int = 0) -> str:
    """JSON with two-space indents, except that a list of plain values stays on one line, and
    so does a short object that holds no other object (one equation)."""
    pad = "  " * indent
    if isinstance(obj, dict):
        flat = json.dumps(obj, ensure_ascii=False)
        if not any(isinstance(v, dict) for v in obj.values()) and len(flat) <= 150:
            return flat
        rows = [f'{pad}  {json.dumps(k)}: {dump(v, indent + 1)}' for k, v in obj.items()]
        return "{\n" + ",\n".join(rows) + f"\n{pad}}}"
    if isinstance(obj, list):
        if all(not isinstance(v, (dict, list)) for v in obj):
            return json.dumps(obj, ensure_ascii=False)
        rows = [f"{pad}  {dump(v, indent + 1)}" for v in obj]
        return "[\n" + ",\n".join(rows) + f"\n{pad}]"
    return json.dumps(obj, ensure_ascii=False)


def read_growth() -> dict:
    return json.loads(GROWTH.read_text())


def write_growth(g: dict) -> None:
    GROWTH.write_text(dump(g) + "\n")


def num(text: str) -> float | None:
    text = text.strip()
    return float(text) if text else None


def equations(ts6: Path) -> dict:
    with ts6.open(encoding="latin-1", newline="") as f:
        rows = [r for r in csv.reader(f) if r and r[0] == REGION]
    species: dict[str, dict] = {}
    for r in rows:
        part = PARTS.get((r[3].strip(), r[4].strip()))
        if part is None:
            continue
        sp = species.setdefault(r[2].strip(), {"name": r[1].strip()})
        # a..e as published; for the log forms (loglogw*, expow*) the column c holds the mean
        # squared error the form adds back (mse)
        coef = [v for v in (num(x) for x in r[8:13]) if v is not None]
        sp[part] = {"form": r[7].strip(), "coef": coef, "apps": [num(r[13]), num(r[14])],
                    "n": int(r[16]), "adjR2": num(r[17])}
    full = {k: v for k, v in sorted(species.items()) if all(p in v for p in PARTS.values())}
    return {
        "_about": "Growth equations of the Northeast region (reference city Queens, trees measured in 2005), copied "
                  "by scripts/growth_inputs.py from " + ARCHIVE + " (January 2020 release, errata applied). Per "
                  "species: dbhFromAge gives trunk diameter at breast height in cm from years after planting; "
                  "crownFromDbh and heightFromDbh give crown diameter and tree height in m from that diameter; "
                  "ageFromDbh is the inverse of the first. form is the archive's EqName (table TS4) and coef its "
                  "a, b, c, d, e in order; for loglogw* and expow* forms the third value is the mean squared error "
                  "the form adds back. apps is the archive's Apps min and Apps max, the predicted value at the two "
                  "ends of the range the equation may be used on: so ageFromDbh.apps is the range of ages, and "
                  "dbhFromAge.apps the range of diameters. n and adjR2 are the fit's sample and adjusted R squared. "
                  "Credit: McPherson, van Doorn and Peper (2016), Urban Tree Database and Allometric Equations, "
                  "USDA Forest Service PSW-GTR-253.",
        "region": REGION,
        "species": full,
    }


def class_of(name: str, rules: list[dict]) -> str | None:
    """The size class of a tree-point species name: the longest rule prefix it starts with."""
    low = name.lower()
    best = None
    for r in rules:
        if low.startswith(r["match"].lower()) and (best is None or len(r["match"]) > len(best["match"])):
            best = r
    return best["class"] if best else None


def mix(package: Path, since: int, g: dict) -> dict:
    import pandas as pd
    import pyogrio

    app = json.loads((ROOT / "config" / "app.json").read_text())
    classes = [c["id"] for c in g["sizeClasses"]]
    rules = g["speciesClass"]["rules"]
    by_district, pooled, unmatched = {}, Counter(), Counter()
    for d in app["districts"]:
        cd = d["id"]
        df = pyogrio.read_dataframe(package / cd / f"vectors_{cd}.gpkg", layer="forestry_tree_points",
                                    read_geometry=False, columns=["genusspecies", "planteddate", "tpstructure"])
        year = pd.to_datetime(df["planteddate"], errors="coerce").dt.year
        recent = df[(year >= since) & df["genusspecies"].notna()]
        counts = Counter()
        for name, n in recent["genusspecies"].value_counts().items():
            k = class_of(name, rules)
            if k is None:
                unmatched[name.split(" - ")[0]] += int(n)
            else:
                counts[k] += int(n)
        total = sum(counts.values())
        by_district[cd] = {
            "shares": [round(counts[k] / total, 3) for k in classes],
            "trees": [counts[k] for k in classes],
            "notClassed": int(len(recent) - total),
        }
        pooled.update(counts)
        print(f"{cd}: {len(recent):,} trees planted since {since}, {total:,} classed: "
              + ", ".join(f"{k} {counts[k] / total:.0%}" for k in classes))
    total = sum(pooled.values())
    if unmatched:
        print("not classed: " + ", ".join(f"{k} ({n})" for k, n in unmatched.most_common(12)))
    return {
        "_about": "A STAND-IN until the planting sites file carries a size class per site. The share of new trees "
                  "in each size class (sizeClasses order), by district: what NYC Parks planted there since the year "
                  "in since, counted by scripts/growth_inputs.py from the packaged tree points (NYC Parks Forestry, "
                  "NYC Open Data hn5i-inap, layer forestry_tree_points) with the species table in speciesClass. "
                  "Every site, on any kind of land, draws its class from its district's shares; which site gets "
                  "which class is fixed by the site's position. default is the three districts together and is "
                  "used for a district with no entry. Yards and lots use the street-tree mix for want of better "
                  "evidence, and overhead wires are not in the data.",
        "since": since,
        "counted": date.today().isoformat(),
        "classes": classes,
        "default": {"shares": [round(pooled[k] / total, 3) for k in classes], "trees": [pooled[k] for k in classes]},
        "byDistrict": by_district,
    }


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("equations")
    e.add_argument("--ts6", type=Path, required=True, help="Data/TS6_Growth_coefficients.csv of the archive")
    m = sub.add_parser("mix")
    m.add_argument("--package", type=Path, default=ROOT / "package", help="the data package folder")
    m.add_argument("--since", type=int, default=None, help="first planting year counted (default: classMix.since)")
    a = ap.parse_args(argv)
    g = read_growth()
    if a.cmd == "equations":
        g["equations"] = equations(a.ts6)
        print(f"{len(g['equations']['species'])} species of region {REGION}: " + " ".join(g["equations"]["species"]))
    else:
        if not a.package.is_dir():
            sys.exit(f"no data package at {a.package}")
        g["classMix"] = mix(a.package, a.since or g.get("classMix", {}).get("since", 2016), g)
    if "equations" in g:
        g["equations"] = g.pop("equations")  # the long block stays last
    write_growth(g)
    print(f"wrote {GROWTH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
