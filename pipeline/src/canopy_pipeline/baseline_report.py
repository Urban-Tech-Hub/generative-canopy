"""`canopy baseline`: what the today's-trees model says, beside holding today's canopy as it is.

Nothing is stored and no setting is built, so it is safe to run at any time. Per district it
prints what was measured between the two flights for each kind of land, and the canopy in the
horizon year with every switch on: with today's canopy held, with the model as
config/baseline.json sets it, and with one setting changed at a time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from . import baseline as B
from .district import load_district
from .growth_report import table
from .select import parts

if TYPE_CHECKING:
    from .store import Store

# One change at a time to config/baseline.json blocks.
ALTERNATIVES = [
    ("all the measured gain counted", {"gain": {"planted": "share", "plantedShare": 0.0}}),
    ("12% of the gain left out everywhere (results r14)", {"gain": {"planted": "share", "plantedShare": 0.12}}),
    ("net change continues as a straight line", {"projection": {"method": "line"}}),
    ("new trees' canopy added in full", {"newTrees": {"overlap": "none"}}),
]


def private_classes(cfg: dict) -> list[str]:
    return [c for t in cfg["landTiers"] if not t["public"] for c in t["classes"]]


def measured_rows(cfg: dict, b: dict, district_id: str) -> tuple[list[str], list[list[str]]]:
    """Per kind of land: its area, canopy at each flight, the yearly loss and gain fitted to
    them, and its canopy in the horizon year as the settings have it."""
    labels = {c["id"]: c["label"] for c in cfg["landClasses"]}
    y0, y1, t = b["measured"]["fromYear"], b["measured"]["toYear"], B.interval_years(b)
    head = ["Kind of land", "Acres", f"Canopy {y0}", f"Canopy {y1}", "Lost a year", "Gained a year, acres",
            f"Today's trees in {b['horizonYear']}"]  # fmt: skip
    rows = []
    for cid, r in b["measured"]["districts"][district_id].items():
        rate, gain = B.yearly(r, t)
        rows.append([labels.get(cid, cid), f"{r['acres']:,.0f}", f"{100 * r['canopy2017'] / r['acres']:.1f}%",
                     f"{100 * r['canopy2021'] / r['acres']:.1f}%", f"{100 * rate:.1f}%", f"{gain:.2f}",
                     f"{100 * B.carry(r, b) / r['acres']:.1f}%"])  # fmt: skip
    p = B.project(b, district_id)
    c17 = sum(r["canopy2017"] for r in b["measured"]["districts"][district_id].values())
    rows.append(["All land", f"{p['acres']:,.0f}", f"{100 * c17 / p['acres']:.1f}%", f"{100 * p['today'] / p['acres']:.1f}%",
                 "", "", f"{100 * p['horizon'] / p['acres']:.1f}%"])  # fmt: skip
    return head, rows


def district_rows(store: Store, cfg: dict, district_id: str) -> tuple[list[str], list[list[str]], dict]:
    """Canopy in the horizon year with every switch on, one row per reading of today's trees."""
    dd = load_district(store, cfg, district_id)
    b = B.active(B.with_model(cfg))
    year = b["horizonYear"]
    head = ["Today's trees", f"Their canopy in {year}", "Change", "New trees add, all four switches", f"Canopy in {year}"]
    rows, figures = [], {"today": dd.canopy_today_pct}

    def row(label: str, c: dict) -> None:
        pt = parts(dd, c)
        base = pt.get("todaysTreesPct", pt["todayPct"])
        rows.append([label, f"{base:.1f}%", f"{base - pt['todayPct']:+.1f}", f"+{pt['all']['canopyPct'] - base:.1f}",
                     f"{pt['all']['canopyPct']:.1f}%"])  # fmt: skip
        figures[label] = {"todaysTreesPct": base, "canopyPct": pt["all"]["canopyPct"]}

    on = B.model_name(cfg) != B.FIXED
    row("Held as they are" + ("" if on else " (in use)"), B.with_model(cfg, on=False))
    row("Model as set" + (" (in use)" if on else ""), B.with_model(cfg))
    for label, change in ALTERNATIVES:
        row(f"One change: {label}", B.with_model(cfg, **change))
    # a what-if on the model as set, not a setting: half the measured loss on private land
    halved = B.project(b, district_id, loss_factor=dict.fromkeys(private_classes(cfg), 0.5))
    then = dd.canopy_today_pct * halved["horizon"] / halved["today"]
    rows.append(["What if: loss on private land is halved", f"{then:.1f}%", f"{then - dd.canopy_today_pct:+.1f}", "", ""])
    figures["private loss halved"] = {"todaysTreesPct": then}
    return head, rows, figures


def report(store: Store, cfg: dict, districts: list[str] | None = None, markdown: bool = False) -> dict:
    b = B.active(B.with_model(cfg))
    out = {}
    m = b["measured"]
    print(f"Model {b['model']}: today's canopy carried from {m['toYear']} to {b['horizonYear']} by the change measured "
          f"{m['fromYear']} to {m['toYear']}; method {b['projection']['method']}; "
          f"gain from trees new since {m['fromYear']} left out "
          + ("as measured on each kind of land. " if b["gain"].get("planted") == "measured"
             else f"as {100 * b['gain']['plantedShare']:.0f}% everywhere. ") +
          f"In config/app.json the model is {B.model_name(cfg)!r}.\n")  # fmt: skip
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        print(f"{d['id']} {d['name']}: measured, by kind of land")
        print(table(*measured_rows(cfg, b, d["id"]), markdown) + "\n")
        head, rows, figures = district_rows(store, cfg, d["id"])
        print(f"{d['id']} {d['name']}: canopy in {b['horizonYear']}, today {figures['today']:.1f}%")
        print(table(head, rows, markdown) + "\n")
        out[d["id"]] = figures
    return out
