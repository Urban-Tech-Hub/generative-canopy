"""What the new trees of a setting would cost, and who would pay (config/costs.json,
docs/app/cost-model.md).

Off unless config/app.json cost.model names the model in config/costs.json, and it needs the
growth model on: the growth model says when each tree is planted, how likely it is to die in
each year and when it is replaced, and this module puts prices on that history.

For one site, from its planting year to the horizon year:

    planting      the first tree, at the price of its kind of ground, plus the price of opening
                  the pavement if the site is paved
    replacing     each tree planted to replace one that died, at the planting price (the
                  opening is already there). A public tree that dies inside the contractor's
                  guarantee is replaced at no cost
    care          each year a living tree stands, after the years the planting contract covers

Every price is in the dollars of config baseYear and rises by escalation.ratePerYear a year, so
each cost is counted in the dollars of the year it is spent. Three levels (low, mid, high) run
through every price.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from . import growth as growth_mod

if TYPE_CHECKING:
    from .district import DistrictData

OFF = "off"
LEVELS = ("low", "mid", "high")

# Repo checkout: <root>/pipeline/src/canopy_pipeline/cost.py -> <root>/config/costs.json.
# In the Lambda image the file is copied next to the package (see pipeline/Dockerfile).
_CANDIDATES = [
    Path(os.environ["CANOPY_COSTS_CONFIG"]) if os.environ.get("CANOPY_COSTS_CONFIG") else None,
    Path(__file__).resolve().parent / "costs.json",
    Path(__file__).resolve().parents[3] / "config" / "costs.json",
]


class CostError(ValueError):
    """The cost settings ask for something the model cannot give."""


@lru_cache(maxsize=1)
def load_costs() -> dict[str, Any]:
    for p in _CANDIDATES:
        if p is not None and p.is_file():
            return json.loads(p.read_text())
    raise FileNotFoundError("config/costs.json not found; set CANOPY_COSTS_CONFIG")


def model_name(cfg: dict) -> str:
    return cfg.get("cost", {}).get("model", OFF)


def active(cfg: dict) -> dict | None:
    """The cost settings when the model is on, None when it is off. cfg["cost"] may carry its
    own settings under "settings" (tests); otherwise they are config/costs.json."""
    name = model_name(cfg)
    if name == OFF:
        return None
    k = cfg["cost"].get("settings") or load_costs()
    if name != k["model"]:
        raise CostError(f"config cost.model is {name!r}; have {OFF!r} and {k['model']!r}")
    return k


def with_model(cfg: dict, on: bool = True, **changes) -> dict:
    """A copy of the config with the cost model on or off. changes replace top-level blocks of
    the cost settings, merged one level deep: with_model(cfg, escalation={"ratePerYear": 0})."""
    if not on:
        return {**cfg, "cost": {**cfg.get("cost", {}), "model": OFF}}
    k = dict(cfg.get("cost", {}).get("settings") or load_costs())
    for name, v in changes.items():
        k[name] = {**k[name], **v} if isinstance(v, dict) and isinstance(k.get(name), dict) else v
    return {**cfg, "cost": {**cfg.get("cost", {}), "model": k["model"], "settings": k}}


def site_schedule(g: dict, site_type: str, planted: int, guarantee_years: int = 0,
                  free_years: int = 0) -> dict[str, np.ndarray]:
    """One site, year by year from its planting year to the horizon year (index 0 is the
    planting year). Expected numbers of:

        first     first plantings (the share of such sites that get a tree, in year 0)
        paid      replacement plantings that are paid for
        free      replacement plantings the contractor owes: the tree that died was in its
                  first guarantee_years years
        care      living trees past their first free_years years, so needing paid care

    The same history as growth.standing: with replacement "next_year" a tree that dies in a
    year is replaced the year after; with "none" it is not. paid + free add up to
    growth.replantings."""
    years = int(g["horizonYear"]) - int(planted)
    if years < 0:
        raise CostError(f"planting year {planted} is after the horizon year {g['horizonYear']}")
    share = growth_mod.planted_share(g, site_type)
    mode = g["replacement"]["mode"]
    if mode not in ("none", "next_year"):
        raise CostError(f"unknown replacement mode {mode!r}; have 'none' and 'next_year'")
    early, later = growth_mod.annual_mortality(g, site_type)
    n = int(g["survival"]["earlyYears"])
    first, paid, free, care = (np.zeros(years + 1) for _ in range(4))
    first[0] = share
    by_age: dict[int, float] = {0: 1.0}
    owed = due = 0.0  # last year's dead trees: replaced free, replaced at a price
    for y in range(1, years + 1):
        care[y] = share * sum(p for age, p in by_age.items() if age >= free_years)
        nxt: dict[int, float] = {}
        died_owed = died_due = 0.0
        for age, p in by_age.items():
            m = early if age < n else later
            nxt[age + 1] = p * (1 - m)
            if age < guarantee_years:
                died_owed += p * m
            else:
                died_due += p * m
        if mode == "next_year":
            if owed or due:
                nxt[0] = owed + due
            free[y], paid[y] = share * owed, share * due
        by_age, owed, due = nxt, died_owed, died_due
    return {"first": first, "paid": paid, "free": free, "care": care}


def _levels(d: dict) -> np.ndarray:
    return np.array([float(d[k]) for k in LEVELS])


def _zero() -> dict[str, np.ndarray]:
    return {k: np.zeros(3) for k in ("planting", "pavement", "replacing", "care")}


def summary_block(dd: DistrictData, cfg: dict, k: dict, idx: np.ndarray) -> dict:
    """The cost block of summary.json for the trees of one setting: totals at three levels,
    split by what the money is for, by the ten land types and by the six groups of the map."""
    g = growth_mod.active(cfg)
    if g is None:
        raise CostError("the cost model needs the growth model on (config/app.json growth.model)")
    idx = np.asarray(idx, np.int64)
    a = growth_mod.assign(dd, cfg, g)
    types = growth_mod.site_type_ids(g)
    horizon, base, rate = int(g["horizonYear"]), int(k["baseYear"]), float(k["escalation"]["ratePerYear"])
    cats = [c["id"] for c in cfg["whoPlants"]]
    cat_of_class = np.array([cats.index(c["whoPlants"]) for c in cfg["landClasses"]])
    cat = cat_of_class[dd.cand["cls"][idx]]
    paved = dd.cand["paved"][idx].astype(bool) if "paved" in dd.cand else np.zeros(len(idx), bool)
    year, site = a.year[idx].astype(np.int64), a.site[idx].astype(np.int64)
    private_kinds = set(k["care"]["privateKinds"])
    do_replace, do_care = bool(k["scope"]["replacing"]), bool(k["scope"]["care"])
    extra = _levels(k["pavement"])

    by_cat = [_zero() for _ in cats]
    trees = np.zeros(len(cats), np.int64)
    paved_trees = np.zeros(len(cats), np.int64)
    replant_paid = replant_free = 0.0
    code = ((cat * 2 + paved) * 10_000 + year) * 100 + site
    for value in np.unique(code):
        n = int((code == value).sum())
        s, y0 = int(value % 100), int(value // 100 % 10_000)
        is_paved, c = bool(value // 1_000_000 % 2), int(value // 2_000_000)
        kind = k["planting"]["kindOf"][cats[c]]
        unit = _levels(k["planting"]["kinds"][kind])
        care_k = k["care"]["private" if kind in private_kinds else "public"]
        sch = site_schedule(g, types[s], y0, int(care_k["guaranteeYears"]), int(care_k["freeYears"]))
        esc = (1 + rate) ** (np.arange(y0, horizon + 1) - base)
        out = by_cat[c]
        out["planting"] += n * float(sch["first"] @ esc) * unit
        if is_paved:
            out["pavement"] += n * float(sch["first"] @ esc) * extra
            paved_trees[c] += n
        if do_replace:
            out["replacing"] += n * float(sch["paid"] @ esc) * unit
            replant_paid += n * float(sch["paid"].sum())
            replant_free += n * float(sch["free"].sum())
        if do_care:
            out["care"] += n * float(sch["care"] @ esc) * _levels(care_k)
        trees[c] += n

    def money(v: np.ndarray) -> dict:
        return {lv: float(x) for lv, x in zip(LEVELS, v, strict=True)}

    def total(parts: dict) -> np.ndarray:
        return sum(parts.values(), np.zeros(3))

    who = {c["id"]: c for c in cfg["whoPlants"]}
    lands = [{"id": cid, "label": who[cid]["label"], "trees": int(trees[i]), "pavedTrees": int(paved_trees[i]),
              **money(total(by_cat[i])), "whoPays": k["whoPays"].get(cid, "")}
             for i, cid in enumerate(cats) if trees[i]]
    groups = []
    for grp in cfg["whoGroups"]:
        v = sum((total(by_cat[cats.index(m)]) for m in grp["members"]), np.zeros(3))
        groups.append({"id": grp["id"], "public": bool(grp["public"]), **money(v)})
    parts = {name: money(sum((b[name] for b in by_cat), np.zeros(3))) for name in _zero()}
    all_ = sum((total(b) for b in by_cat), np.zeros(3))
    public = sum(x["mid"] for x in groups if x["public"])
    return {
        "model": k["model"],
        "baseYear": base,
        "ratePerYear": rate,
        "fromYear": int(g["planting"]["firstYear"]),
        "toYear": horizon,
        "covers": {"replacing": do_replace, "care": do_care},
        "total": money(all_),
        "parts": parts,
        "publicShare": float(public / all_[1]) if all_[1] > 0 else 0.0,
        "byLand": sorted(lands, key=lambda r: -r["mid"]),
        "byGroup": groups,
        "pavedTrees": int(paved_trees.sum()),
        "pavementPlaceholder": bool(k["pavement"].get("placeholder", False)),
        # replacement plantings paid for, and those the planting contractor owes
        "replantingsPaid": replant_paid,
        "replantingsFree": replant_free,
    }
