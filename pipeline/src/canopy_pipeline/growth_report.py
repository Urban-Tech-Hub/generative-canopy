"""`canopy growth`: what the growth and survival model says, beside the rule in use.

Nothing is stored and no setting is built, so it is safe to run at any time. It prints the
crown of each size class, survival by site type, and, per district, canopy with every switch
on under the fixed rule (one crown, every tree alive), under the model as config/growth.json
sets it, and under each alternative of the open decisions taken one at a time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import growth as G
from .config import switch_tiers
from .district import load_district
from .select import parts

if TYPE_CHECKING:
    from .store import Store

FT = 0.3048

# One alternative per open decision or range, as changes to config/growth.json blocks.
ALTERNATIVES = [
    ("growth as observed on NYC street trees", {"growth": {"curve": "observed"}}),
    ("planting spread over 2027 to 2034", {"planting": {"firstYear": 2027, "lastYear": 2034}}),
    ("planting spread over 2027 to 2030", {"planting": {"firstYear": 2027, "lastYear": 2030}}),
    ("dead trees replaced the next year", {"replacement": {"mode": "next_year"}}),
    ("low mortality", {"survival": {"case": "low"}}),
    ("high mortality", {"survival": {"case": "high"}}),
]


def table(head: list[str], rows: list[list[str]], markdown: bool) -> str:
    if markdown:
        lines = ["| " + " | ".join(head) + " |", "|" + "|".join("---" if i == 0 else "---:" for i in range(len(head))) + "|"]
        return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in rows])
    widths = [max(len(str(r[i])) for r in [head, *rows]) for i in range(len(head))]
    return "\n".join(
        "  ".join(str(v).ljust(w) if i == 0 else str(v).rjust(w) for i, (v, w) in enumerate(zip(r, widths, strict=True)))
        for r in [head, *rows]
    )


def crown_rows(g: dict) -> tuple[list[str], list[list[str]]]:
    """Crown diameter of each size class, in feet: at the model's ages, and along the curve."""
    model_ages = sorted({int(g["horizonYear"]) - y for y in G.planting_years(g)})
    ages = sorted({*model_ages, 10, 14, 20, 40})
    head = ["Size class", "Built from", *[f"{t} yr" for t in ages], *[f"{t} yr, observed growth" for t in model_ages]]
    rows = []
    for c in g["sizeClasses"]:
        names = ", ".join(g["equations"]["species"][s]["name"] for s in c["species"])
        fitted = [f"{G.class_size(g, c['id'], t, 'fitted')[0] / FT:.1f}" for t in ages]
        observed = [f"{G.class_size(g, c['id'], t, 'observed')[0] / FT:.1f}" for t in model_ages]
        rows.append([c["label"], names, *fitted, *observed])
    return head, rows


def survival_rows(g: dict) -> tuple[list[str], list[list[str]]]:
    """The chance a tree stands in the horizon year, by site type, for a tree planted in the
    first planting year, under the three cases."""
    years = int(g["horizonYear"]) - G.planting_years(g)[0]
    used = set(g["siteTypeOf"]["byLandClass"].values()) | {g["siteTypeOf"]["paved"]}
    head = ["Site type", "Used today", f"Alive after {years} years, low mortality", "central", "high"]
    rows = []
    for s in g["siteTypes"]:
        alive = [G.planted_share(g, s["id"]) * G.survival(g, years, s["id"], case) for case in ("low", "central", "high")]
        rows.append([s["label"], "yes" if s["id"] in used else "no", *[f"{v:.0%}" for v in alive]])
    return head, rows


def district_rows(store: Store, cfg: dict, district_id: str) -> tuple[list[str], list[list[str]], dict]:
    """Canopy with every switch on, one row per rule, and what each switch adds on its own."""
    dd = load_district(store, cfg, district_id)
    switches = list(switch_tiers(cfg))
    head = ["Rule", "Canopy, all four switches", "Points added", *[f"{s} alone" for s in switches], "Trees standing"]
    rows, figures = [], {}

    def row(label: str, c: dict) -> None:
        pt = parts(dd, c)
        added = pt["all"]["canopyPct"] - pt["todayPct"]
        g = G.active(c)
        idx = _all_trees(dd, c)
        standing = f"{G.summary_block(dd, c, g, idx)['expectedStanding']:,.0f}" if g else f"{len(idx):,}"
        rows.append([label, f"{pt['all']['canopyPct']:.1f}%", f"+{added:.1f}",
                     *[f"+{pt['switches'][s]['canopyPts']:.1f}" for s in switches], standing])
        figures[label] = {"canopyPct": pt["all"]["canopyPct"], "added": added, "trees": pt["all"]["trees"]}

    row("Rule in use: 27 ft crown, every tree alive", G.with_model(cfg, on=False))
    base = G.with_model(cfg)
    g = G.active(base)
    row(f"{g['horizonYear']} model as set", base)
    for label, change in ALTERNATIVES:
        row(f"{g['horizonYear']} model, one change: {label}", G.with_model(cfg, **change))
    figures["today"] = dd.canopy_today_pct
    return head, rows, figures


def _all_trees(dd, cfg):
    from .placement import place_district

    return place_district(dd, cfg).idx


def report(store: Store, cfg: dict, districts: list[str] | None = None, markdown: bool = False) -> None:
    g = G.active(G.with_model(cfg))
    a = G.assumptions(g)
    print(f"Growth model {a['model']}: year {a['year']}, {a['curve']} growth, {a['survivalCase']} survival, "
          f"planting {a['planting']['firstYear']} to {a['planting']['lastYear']}, replacement {a['replacement']}. "
          f"config growth.model is {G.model_name(cfg)!r}.\n")
    print("Crown diameter by size class, feet, years after planting\n")
    print(table(*crown_rows(g), markdown))
    print("\nChance a tree stands, by site type\n")
    print(table(*survival_rows(g), markdown))
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        head, rows, figures = district_rows(store, cfg, d["id"])
        mix = ", ".join(f"{k} {v:.0%}" for k, v in zip(G.class_ids(g), G.class_mix(g, d["id"]), strict=True))
        trees = figures["Rule in use: 27 ft crown, every tree alive"]["trees"]
        print(f"\n{d['id']} {d['short']}: canopy today {figures['today']:.1f}%, {trees:,} new trees with every "
              f"switch on. Class mix: {mix}\n")
        print(table(head, rows, markdown))
    print("\nPoints are points of district canopy. Trees standing is the expected number of sites holding a living "
          "tree in the model's year. Today's trees are left as they are in every row.")
