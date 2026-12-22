"""Check the two growth curves of config/growth.json against trees NYC Parks planted.

    uv run python scripts/growth_check.py [--package package] [--markdown]

Reads the packaged data of every district in config/app.json and writes nothing. It uses the
trees whose planting date Parks recorded (vectors_<cd>.gpkg, layer forestry_tree_points) in
two ways:

crowns   Trees planted before the May 2021 lidar flight are matched to the crowns measured
         from it (tree_canopy_2021_<cd>.gpkg, layer tree_crown_objects). A tree's crown is the
         nearest crown within REACH_FT of its point, and it counts as the tree's own when the
         crown is centred on the trunk. Trees standing under a neighbour's crown are left out:
         their own crown cannot be read. Many young trees have no mapped crown at all, so the
         mean over every tree is given as a range: an unmapped crown is somewhere between
         nothing and the smallest crown the lidar usually maps.
trunks   Parks records a trunk diameter again when it inspects a tree. For trees inspected
         half a year or more after planting, trunk diameter by years since planting is set
         beside both curves, and a straight line through the points gives growth per year.

Both set a tree beside the curve of its own size class (speciesClass in config/growth.json).
The results are written up in docs/app/growth-model.md.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline" / "src"))

from canopy_pipeline import growth as G
from growth_inputs import class_of

FLIGHT = "2021-05-16"  # the lidar was flown 12 to 21 May 2021
FT = 0.3048
REACH_FT = 6.56  # a crown this near a tree point (2 m) may be that tree's
CENTRED_FT = 5.0  # its own if the crown's centre is this near, or within a quarter of its width
SMALLEST_SHARE = 0.05  # "the smallest crown usually mapped": this quantile of all mapped crowns
INSPECTED_AFTER = 0.5  # years after planting before an inspection counts
DBH_IN = (1, 15)  # recorded trunk diameters outside this range are taken as errors


def table(head: list[str], rows: list[list[str]], markdown: bool) -> str:
    if markdown:
        lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(head))) + "|"]
        return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])
    widths = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    return "\n".join("  ".join(str(v).ljust(w) if i == 0 else str(v).rjust(w) for i, (v, w) in enumerate(zip(r, widths, strict=True)))
                     for r in [head, *rows])


def class_dbh(g: dict, class_id: str, years: float, curve: str) -> float:
    """Trunk diameter (cm) of a size class: the plain average over its species, as for crowns."""
    species = next(c["species"] for c in g["sizeClasses"] if c["id"] == class_id)
    return sum(G.species_size(g, s, years, curve)[0] for s in species) / len(species)


def read(package: Path, g: dict):
    """(trees, crowns): every district's tree points with dates, size class and matched crown,
    and the diameters (ft) of every mapped crown."""
    import geopandas as gpd
    import numpy as np
    import pandas as pd

    app = json.loads((ROOT / "config" / "app.json").read_text())
    rules = g["speciesClass"]["rules"]
    flight = pd.Timestamp(FLIGHT, tz="UTC")
    trees, crowns = [], []
    for d in app["districts"]:
        cd = d["id"]
        t = gpd.read_file(package / cd / f"vectors_{cd}.gpkg", layer="forestry_tree_points",
                          columns=["objectid", "dbh", "genusspecies", "planteddate", "riskratingdate"])
        t["district"] = cd
        t["planted"] = pd.to_datetime(t["planteddate"], errors="coerce", utc=True)
        t["inspected"] = pd.to_datetime(t["riskratingdate"], errors="coerce", utc=True)
        t["dbh_in"] = pd.to_numeric(t["dbh"], errors="coerce")
        t["cls"] = [class_of(str(s), rules) for s in t["genusspecies"]]
        obj = gpd.read_file(package / cd / f"tree_canopy_2021_{cd}.gpkg", layer="tree_crown_objects", columns=["SHAPE_Area"])
        obj["crown_ft"] = 2 * np.sqrt(obj["SHAPE_Area"] / np.pi)  # the circle of the same area
        obj["centre"] = obj.geometry.centroid
        crowns.append(obj["crown_ft"])
        before = t[t["planted"] < flight]
        near = gpd.sjoin_nearest(before[["objectid", "geometry"]], obj[["crown_ft", "centre", "geometry"]],
                                 how="inner", max_distance=REACH_FT)
        near["off_centre"] = [p.distance(c) for p, c in zip(near.geometry, near["centre"], strict=True)]
        near = near.sort_values("off_centre").drop_duplicates("objectid")
        t = t.merge(near[["objectid", "crown_ft", "off_centre"]], on="objectid", how="left")
        trees.append(pd.DataFrame(t.drop(columns="geometry")))
    t = pd.concat(trees, ignore_index=True)
    t["age_2021"] = (flight - t["planted"]).dt.days / 365.25
    t["years_inspected"] = (t["inspected"] - t["planted"]).dt.days / 365.25
    return t, pd.concat(crowns, ignore_index=True)


def crown_check(t, crowns, g: dict) -> tuple[list[str], list[list[str]], dict]:
    import numpy as np

    smallest = float(crowns.quantile(SMALLEST_SHARE))
    k = t[t["planted"].notna() & (t["age_2021"] > 0) & t["cls"].notna()].copy()
    k["own"] = k["crown_ft"].notna() & (k["off_centre"] <= np.maximum(CENTRED_FT, k["crown_ft"] / 4))
    under_neighbour = k["crown_ft"].notna() & ~k["own"]
    facts = {"planted": len(k), "underNeighbour": int(under_neighbour.sum()), "smallestFt": smallest}
    k = k[~under_neighbour]
    for curve in ("fitted", "observed"):
        k[curve] = [G.class_size(g, c, a, curve)[0] / FT for c, a in zip(k["cls"], k["age_2021"], strict=True)]
    head = ["Years since planting", "Trees", "With a mapped crown", "Mean crown where mapped, ft",
            "Mean over all trees, ft", "Fitted curve, ft", "Observed curve, ft"]
    rows = []
    for year, s in k.groupby(k["age_2021"].astype(int)):
        lo, hi = s["crown_ft"].where(s["own"], 0).mean(), s["crown_ft"].where(s["own"], smallest).mean()
        rows.append([f"{year} to {year + 1}", f"{len(s):,}", f"{s['own'].mean():.0%}", f"{s['crown_ft'][s['own']].mean():.1f}",
                     f"{lo:.1f} to {hi:.1f}", f"{s['fitted'].mean():.1f}", f"{s['observed'].mean():.1f}"])
    facts |= {"compared": len(k), "mapped": int(k["own"].sum()), "oldest": float(k["age_2021"].max())}
    return head, rows, facts


def trunk_check(t, g: dict) -> tuple[list[str], list[list[str]], list[list[str]], dict]:
    import numpy as np

    recorded = t["planted"].notna() & t["dbh_in"].between(*DBH_IN) & t["cls"].notna()
    d = t[recorded & (t["years_inspected"] >= INSPECTED_AFTER)].copy()
    d["cm"] = d["dbh_in"] * 2.54
    for curve in ("fitted", "observed"):
        d[curve] = [class_dbh(g, c, y, curve) for c, y in zip(d["cls"], d["years_inspected"], strict=True)]
    head = ["Years since planting", "Trees", "Mean trunk diameter, cm", "Still 3 in or less", "Fitted curve, cm", "Observed curve, cm"]
    rows = []
    for lo in range(0, 10, 2):
        s = d[(d["years_inspected"] >= max(lo, INSPECTED_AFTER)) & (d["years_inspected"] < lo + 2)]
        if len(s):
            rows.append([f"{lo} to {lo + 2}", f"{len(s):,}", f"{s['cm'].mean():.1f}", f"{(s['dbh_in'] <= 3).mean():.0%}",
                         f"{s['fitted'].mean():.1f}", f"{s['observed'].mean():.1f}"])
    labels = {c["id"]: c["label"] for c in g["sizeClasses"]}
    rate = float(g["growth"]["observedDbhCmPerYear"])
    slopes = []
    for label, s in [("All classes", d), *[(labels[c], d[d["cls"] == c]) for c in labels]]:
        measured, fitted = np.polyfit(s["years_inspected"], s["cm"], 1)[0], np.polyfit(s["years_inspected"], s["fitted"], 1)[0]
        slopes.append([label, f"{len(s):,}", f"{measured:.2f}", f"{fitted:.2f}", f"{rate:.2f}"])
    never = t[recorded & t["inspected"].isna()]
    facts = {"inspected": len(d), "neverInspected": len(never), "plantingIn": float(never["dbh_in"].mean()),
             "longest": float(d["years_inspected"].max())}
    return head, rows, slopes, facts


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--package", type=Path, default=ROOT / "package", help="the data package folder")
    ap.add_argument("--markdown", action="store_true", help="print the tables as Markdown, for the docs")
    a = ap.parse_args(argv)
    if not a.package.is_dir():
        sys.exit(f"no data package at {a.package}")
    g = G.load_growth()
    t, crowns = read(a.package, g)

    head, rows, f = crown_check(t, crowns, g)
    print(f"Crowns measured in May 2021, for trees planted before the flight\n\n"
          f"{f['planted']:,} trees with a recorded planting date and a size class were in the ground at the flight; the "
          f"oldest had been planted {f['oldest']:.1f} years. {f['underNeighbour']:,} stand under a neighbour's crown and are "
          f"left out. Of the other {f['compared']:,}, {f['mapped']:,} have a mapped crown of their own. The smallest crown "
          f"usually mapped is {f['smallestFt']:.1f} ft across; the range in the fifth column takes an unmapped crown as "
          f"nothing, then as that.\n")
    print(table(head, rows, a.markdown))

    head, rows, slopes, f = trunk_check(t, g)
    print(f"\nTrunk diameter at a later inspection\n\n"
          f"{f['inspected']:,} trees were inspected {INSPECTED_AFTER} to {f['longest']:.1f} years after planting. The "
          f"{f['neverInspected']:,} trees never inspected are recorded at {f['plantingIn']:.1f} in ({f['plantingIn'] * 2.54:.1f} cm) "
          f"on average, their size at planting; both curves start at {g['growth']['plantingDbhCm']:.0f} cm.\n")
    print(table(head, rows, a.markdown))
    print("\nTrunk growth, cm a year: a straight line through trunk diameter by years since planting\n")
    print(table(["Size class", "Trees", "Measured", "Fitted curve, same trees", "Observed curve"], slopes, a.markdown))


if __name__ == "__main__":
    main()
