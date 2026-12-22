"""Growth and survival of new trees, fixed at one year (config/growth.json horizonYear, 2040).

Without this model every new tree is drawn at one crown (config treeSizes) and all survive.
With it on (config/app.json growth.model), each new tree has

    a size class      one of four, built from USDA Urban Tree Database curves for Queens
    a planting year   config/growth.json planting
    a site type       which sets how likely it is to die

and so, in the horizon year, a crown diameter, a height and a chance of standing. Canopy and
shade are then expected values: a crown counts by the chance its tree is alive, and where
crowns overlap the chances combine as independent events. docs/app/growth-model.md describes
the model, its inputs and what it leaves out.

    years after planting -> trunk diameter -> crown diameter and height   (species_size)
    averaged over a class's species                                       (class_size)
    chance of being alive after t years                                   (survival)
    who stands on a site in the horizon year                              (standing)
    class, planting year and site type of every candidate site            (assign)
    the trees of a setting, grouped by what they share                    (stands)
    expected new canopy from them                                         (expected_canopy_cells)

Until the planting sites file carries a size class and a site type per site, the class is
drawn from a district-level mix (classMix) and the site type is read from the land class
(siteTypeOf). Both are stand-ins, and the summary says so.

Needs only numpy, like the rest of the pipeline.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import numpy as np

from .config import land_class_ids
from .shade.geometry import disc_fractions, stamp_weighted

if TYPE_CHECKING:
    from .district import DistrictData

FIXED = "fixed"  # config growth.model: every new tree at config treeSizes, all surviving
NOT_GIVEN = 255  # in the optional per-site arrays: this site names no class, or no site type

# Repo checkout: <root>/pipeline/src/canopy_pipeline/growth.py -> <root>/config/growth.json.
# In the Lambda image the file is copied next to the package (see pipeline/Dockerfile).
_CANDIDATES = [
    Path(os.environ["CANOPY_GROWTH_CONFIG"]) if os.environ.get("CANOPY_GROWTH_CONFIG") else None,
    Path(__file__).resolve().parent / "growth.json",
    Path(__file__).resolve().parents[3] / "config" / "growth.json",
]


class GrowthError(ValueError):
    """The growth settings ask for something the model cannot give."""


# --- settings ---------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def load_growth() -> dict[str, Any]:
    for p in _CANDIDATES:
        if p is not None and p.is_file():
            return json.loads(p.read_text())
    raise FileNotFoundError("config/growth.json not found; set CANOPY_GROWTH_CONFIG")


def model_name(cfg: dict) -> str:
    """The growth model config/app.json names (growth.model): "fixed", or the model in
    config/growth.json."""
    return cfg.get("growth", {}).get("model", FIXED)


def active(cfg: dict) -> dict | None:
    """The growth settings when the model is on, None under the fixed rule. cfg["growth"]
    may carry its own settings under "settings" (tests and comparisons); otherwise they are
    config/growth.json."""
    name = model_name(cfg)
    if name == FIXED:
        return None
    g = cfg["growth"].get("settings") or load_growth()
    if name != g["model"]:
        raise GrowthError(f"config growth.model is {name!r}; have {FIXED!r} and {g['model']!r}")
    return g


def with_model(cfg: dict, on: bool = True, **changes) -> dict:
    """A copy of the config with the growth model on or off. changes replace top-level blocks
    of the growth settings, merged one level deep: with_model(cfg, planting={"firstYear": 2027})."""
    if not on:
        return {**cfg, "growth": {**cfg.get("growth", {}), "model": FIXED}}
    g = dict(cfg.get("growth", {}).get("settings") or load_growth())
    for k, v in changes.items():
        g[k] = {**g[k], **v} if isinstance(v, dict) and isinstance(g.get(k), dict) else v
    return {**cfg, "growth": {**cfg.get("growth", {}), "model": g["model"], "settings": g}}


def _key(g: dict) -> str:
    """A short name for these exact settings, for caches."""
    return hashlib.sha256(json.dumps(g, sort_keys=True).encode()).hexdigest()[:16]


def class_ids(g: dict) -> list[str]:
    return [c["id"] for c in g["sizeClasses"]]


def site_type_ids(g: dict) -> list[str]:
    return [s["id"] for s in g["siteTypes"]]


def planting_years(g: dict) -> list[int]:
    first, last = int(g["planting"]["firstYear"]), int(g["planting"]["lastYear"])
    if not first <= last <= int(g["horizonYear"]):
        raise GrowthError(f"planting years {first} to {last} must be in order and no later than {g['horizonYear']}")
    return list(range(first, last + 1))


# --- growth of one tree -----------------------------------------------------------------------
def evaluate(eq: dict, x: float) -> float:
    """One Urban Tree Database equation (config/growth.json equations) at x. The forms are the
    archive's table TS4, as written there; for the log forms the third coefficient is the mean
    squared error (mse).

    loglogw1 is written in TS4 with mse/2 inside the outer logarithm, exp(a + b ln(ln(x + 1) +
    mse/2)), unlike loglogw2 to 4. The archive's own range values (Apps min, Apps max) follow
    that form to the last digit, so this does too. Adding mse/2 outside instead, the usual
    correction, changes a crown diameter by under 1% at the sizes used here."""
    form = eq["form"]
    c = [*eq["coef"], 0.0, 0.0, 0.0, 0.0][:5]
    if form in ("lin", "quad", "cub", "quart"):
        return c[0] + c[1] * x + c[2] * x**2 + c[3] * x**3 + c[4] * x**4
    if form == "loglogw1":
        return math.exp(c[0] + c[1] * math.log(math.log(x + 1) + c[2] / 2))
    weight = {"1": 1.0, "2": math.sqrt(x), "3": x, "4": x * x}.get(form[-1])
    if form.startswith("loglogw") and weight is not None:
        return math.exp(c[0] + c[1] * math.log(math.log(x + 1)) + weight * c[2] / 2)
    if form.startswith("expow") and weight is not None:
        return math.exp(c[0] + c[1] * x + weight * c[2] / 2)
    raise GrowthError(f"unknown equation form {form!r}")


def _species(g: dict, code: str) -> dict:
    try:
        return g["equations"]["species"][code]
    except KeyError:
        raise GrowthError(f"no growth equations for species {code!r}") from None


def age_range(g: dict, code: str) -> tuple[float, float]:
    """Years the species' diameter equation may be used on."""
    lo, hi = _species(g, code)["ageFromDbh"]["apps"]
    return float(lo), float(hi)


def dbh_range(g: dict, code: str) -> tuple[float, float]:
    """Trunk diameters (cm) the species' crown and height equations may be used on."""
    lo, hi = _species(g, code)["dbhFromAge"]["apps"]
    return float(lo), float(hi)


def planting_offset(g: dict, code: str) -> float:
    """The age on the species' fitted curve at which a tree is as thick as one planted today
    (growth.plantingDbhCm): the curve starts there. Zero if the curve is already thicker at
    age 0."""
    eq = _species(g, code)["dbhFromAge"]
    want = float(g["growth"]["plantingDbhCm"])
    lo, hi = age_range(g, code)
    lo = max(lo, 1e-6)  # the log forms are not defined at age 0
    if evaluate(eq, lo) >= want:
        return 0.0
    if evaluate(eq, hi) < want:
        raise GrowthError(f"species {code} never reaches {want} cm")
    for _ in range(60):  # bisection; the curves rise with age over the range used here
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if evaluate(eq, mid) < want else (lo, mid)
    return (lo + hi) / 2


def species_size(g: dict, code: str, years: float, curve: str | None = None) -> tuple[float, float, float]:
    """(trunk diameter cm, crown diameter m, height m) of one species `years` after planting.

    curve "fitted" follows the species' own diameter-by-age equation from the planting offset;
    "observed" adds growth.observedDbhCmPerYear a year to the planting diameter. Raises
    GrowthError outside the range an equation may be used on."""
    curve = curve or g["growth"]["curve"]
    sp = _species(g, code)
    if years < 0:
        raise GrowthError("years after planting cannot be negative")
    if curve == "fitted":
        age = years + planting_offset(g, code)
        if age > age_range(g, code)[1] + 1e-6:
            raise GrowthError(f"{code}: age {age:.1f} is beyond the equation's {age_range(g, code)[1]:.0f} years")
        dbh = evaluate(sp["dbhFromAge"], max(age, 1e-6))  # the log forms are not defined at age 0
    elif curve == "observed":
        dbh = float(g["growth"]["plantingDbhCm"]) + float(g["growth"]["observedDbhCmPerYear"]) * years
    else:
        raise GrowthError(f"unknown growth curve {curve!r}; have 'fitted' and 'observed'")
    lo, hi = dbh_range(g, code)
    if not lo - 1e-6 <= dbh <= hi + 1e-6:
        raise GrowthError(f"{code}: trunk diameter {dbh:.1f} cm is outside the equations' {lo} to {hi} cm")
    return dbh, evaluate(sp["crownFromDbh"], dbh), evaluate(sp["heightFromDbh"], dbh)


def class_size(g: dict, class_id: str, years: float, curve: str | None = None) -> tuple[float, float]:
    """(crown diameter m, height m) of a size class `years` after planting: the plain average
    over the class's species."""
    for c in g["sizeClasses"]:
        if c["id"] == class_id:
            sizes = [species_size(g, code, years, curve) for code in c["species"]]
            return sum(s[1] for s in sizes) / len(sizes), sum(s[2] for s in sizes) / len(sizes)
    raise GrowthError(f"unknown size class {class_id!r}")


def crown_table(g: dict, ages: tuple[float, ...] | None = None, curve: str | None = None) -> list[dict]:
    """Crown diameter and height of each size class at some ages (years after planting);
    without ages, at the ages the planting years give in the horizon year. For the placement
    engines and the docs."""
    if ages is None:
        ages = tuple(sorted({int(g["horizonYear"]) - y for y in planting_years(g)}))
    out = []
    for c in g["sizeClasses"]:
        sizes = [class_size(g, c["id"], t, curve) for t in ages]
        out.append({"id": c["id"], "label": c["label"], "species": list(c["species"]), "ages": list(ages),
                    "crownDiameterM": [s[0] for s in sizes], "heightM": [s[1] for s in sizes]})
    return out


# --- survival ---------------------------------------------------------------------------------
def _site_type(g: dict, site_type: str) -> dict:
    for s in g["siteTypes"]:
        if s["id"] == site_type:
            return s
    raise GrowthError(f"unknown site type {site_type!r}")


def annual_mortality(g: dict, site_type: str, case: str | None = None) -> tuple[float, float]:
    """(early, later): the chance a tree on this kind of site dies in one of its first
    survival.earlyYears years, and in a later year. The case's rates times the site type's
    mortalityFactor; a site type with its own earlyRate (yards) uses it, scaled with the case."""
    sv = g["survival"]
    rates = sv["cases"][case or sv["case"]]
    st = _site_type(g, site_type)
    factor = float(st.get("mortalityFactor", 1.0))
    early, later = rates["early"] * factor, rates["later"] * factor
    if "earlyRate" in st:
        early = st["earlyRate"] * rates["early"] / sv["cases"]["central"]["early"]
    if "laterRate" in st:
        later = st["laterRate"] * rates["later"] / sv["cases"]["central"]["later"]
    return min(early, 1.0), min(later, 1.0)


def planted_share(g: dict, site_type: str) -> float:
    """The share of this kind of site that gets its tree at all (yards: giveaway trees that
    are never planted). 1 unless the site type says otherwise."""
    return float(_site_type(g, site_type).get("plantedShare", 1.0))


def survival(g: dict, years: float, site_type: str = "street", case: str | None = None) -> float:
    """The chance a tree planted on this kind of site is alive `years` later. It does not
    include planted_share."""
    early, later = annual_mortality(g, site_type, case)
    n = float(g["survival"]["earlyYears"])
    return (1 - early) ** min(years, n) * (1 - later) ** max(years - n, 0.0)


def standing(g: dict, site_type: str, planted: int, case: str | None = None) -> tuple[list[tuple[int, float]], float]:
    """Who stands on a site in the horizon year: ([(age of the tree, chance)], chance the site
    is empty). The chances add up to 1.

    replacement.mode "none": the tree planted first, by its chance of being alive.
    "next_year": a tree that dies in a year leaves the site empty at that year's end and a new
    tree, age 0, takes its place the year after; so the site holds a tree of some age or is
    in its empty year. A yard whose tree was never planted (planted_share) stays empty in
    both readings."""
    who, empty, _replanted = _site_history(g, site_type, planted, case)
    return who, empty


def replantings(g: dict, site_type: str, planted: int, case: str | None = None) -> float:
    """How many replacement trees one site is expected to take by the horizon year, on top of
    the tree planted first. 0 with replacement.mode "none". A tree that dies in the horizon
    year itself is replaced the year after, so it is not counted; nor is a yard never planted."""
    return _site_history(g, site_type, planted, case)[2]


def _site_history(g: dict, site_type: str, planted: int, case: str | None) -> tuple[list[tuple[int, float]], float, float]:
    """One site from its planting year to the horizon year: standing's two values, then the
    expected number of replacement plantings (replantings)."""
    years = int(g["horizonYear"]) - int(planted)
    if years < 0:
        raise GrowthError(f"planting year {planted} is after the horizon year {g['horizonYear']}")
    share = planted_share(g, site_type)
    mode = g["replacement"]["mode"]
    if mode == "none":
        p = share * survival(g, years, site_type, case)
        return [(years, p)], 1 - p, 0.0
    if mode != "next_year":
        raise GrowthError(f"unknown replacement mode {mode!r}; have 'none' and 'next_year'")
    early, later = annual_mortality(g, site_type, case)
    n = int(g["survival"]["earlyYears"])
    by_age: dict[int, float] = {0: 1.0}
    empty = replanted = 0.0
    for _ in range(years):
        nxt: dict[int, float] = {}
        died = 0.0
        for age, p in by_age.items():
            m = early if age < n else later
            nxt[age + 1] = p * (1 - m)
            died += p * m
        if empty:
            nxt[0] = empty  # last year's dead tree is replaced
            replanted += empty
        by_age, empty = nxt, died
    out = [(age, share * p) for age, p in sorted(by_age.items()) if p > 0]
    return out, 1 - sum(p for _a, p in out), share * replanted


# --- every candidate site: class, planting year, site type --------------------------------------
@dataclass(frozen=True)
class Assignment:
    cls: np.ndarray  # uint8 per candidate: index into sizeClasses
    year: np.ndarray  # int16 per candidate: planting year
    site: np.ndarray  # uint8 per candidate: index into siteTypes
    class_from_mix: bool  # the classes came from the district mix, not from the sites file
    site_from_land_class: bool  # the site types came from the land class, not from the sites file


def _unit(x: np.ndarray, y: np.ndarray, salt: int) -> np.ndarray:
    """A number in [0, 1) per site that depends only on where the site stands (to the
    decimeter), so a site keeps its draw when the candidate list is rebuilt."""
    xi = np.round(np.asarray(x, np.float64) * 10).astype(np.int64).astype(np.uint64)
    yi = np.round(np.asarray(y, np.float64) * 10).astype(np.int64).astype(np.uint64)
    h = xi * np.uint64(0x9E3779B97F4A7C15) + yi * np.uint64(0xC2B2AE3D27D4EB4F) + np.uint64(salt)
    for shift, mult in ((30, 0xBF58476D1CE4E5B9), (27, 0x94D049BB133111EB)):  # splitmix64 finalizer
        h = (h ^ (h >> np.uint64(shift))) * np.uint64(mult)
    h ^= h >> np.uint64(31)
    return (h >> np.uint64(11)).astype(np.float64) / float(1 << 53)


def class_mix(g: dict, district_id: str) -> np.ndarray:
    """The district's share of new trees in each size class (classMix), summing to 1."""
    mix = g["classMix"]
    if list(mix["classes"]) != class_ids(g):
        raise GrowthError("classMix.classes does not match sizeClasses; run scripts/growth_inputs.py mix")
    shares = np.array(mix["byDistrict"].get(district_id, mix["default"])["shares"], np.float64)
    if len(shares) != len(g["sizeClasses"]) or shares.min() < 0 or shares.sum() <= 0:
        raise GrowthError(f"classMix for district {district_id} is not a share per size class")
    return shares / shares.sum()


def assign(dd: DistrictData, cfg: dict, g: dict) -> Assignment:
    """The size class, planting year and site type of every candidate site in the district.
    None depends on the switches, so a site is the same tree in every setting.

    A candidate array growth_class or site_type (uint8, NOT_GIVEN where the sites file says
    nothing) is used where it is given; neither exists yet, so today the class is drawn from
    the district mix and the site type is read from the land class."""
    key = "growth:assign:" + _key(g)
    if key in dd.extra:
        return dd.extra[key]
    c = dd.cand
    n = len(c["x"])
    cum = np.cumsum(class_mix(g, dd.id))
    cls = np.minimum(np.searchsorted(cum, _unit(c["x"], c["y"], 1), side="right"), len(cum) - 1).astype(np.uint8)
    given = c["growth_class"] if "growth_class" in c else np.full(n, NOT_GIVEN, np.uint8)
    cls = np.where(given != NOT_GIVEN, given, cls).astype(np.uint8)

    years = np.array(planting_years(g), np.int16)
    year = years[np.minimum((_unit(c["x"], c["y"], 2) * len(years)).astype(np.int64), len(years) - 1)]

    rule, types = g["siteTypeOf"], site_type_ids(g)
    by_class = np.array([types.index(rule["byLandClass"][k]) for k in land_class_ids(cfg)], np.uint8)
    site = by_class[c["cls"]]
    if "paved" in c:
        site = np.where(c["paved"].astype(bool), types.index(rule["paved"]), site).astype(np.uint8)
    given_site = c["site_type"] if "site_type" in c else np.full(n, NOT_GIVEN, np.uint8)
    site = np.where(given_site != NOT_GIVEN, given_site, site).astype(np.uint8)

    out = Assignment(cls=cls, year=year, site=site, class_from_mix=bool((given == NOT_GIVEN).all()),
                     site_from_land_class=bool((given_site == NOT_GIVEN).all()))
    dd.extra[key] = out
    return out


# --- the trees of a setting --------------------------------------------------------------------
@dataclass(frozen=True)
class Stand:
    """Trees that share a size class, a planting year and a site type, and so everything the
    model says about them."""

    pos: np.ndarray  # positions into the idx these stands were built from
    cls: int  # index into sizeClasses
    year: int  # planting year
    site: int  # index into siteTypes
    states: tuple[tuple[float, float, float], ...]  # (crown radius m, height m, chance) of each
    # tree that may stand there in the horizon year; one entry unless dead trees are replaced
    crown_m: float  # crown diameter of the tree planted first, if it is alive
    height_m: float  # its height
    alive: float  # the chance that first tree is alive
    occupied: float  # the chance the site holds a living tree of any age
    replanted: float  # replacement trees the site is expected to take by the horizon year


def _curve_for(g: dict, site_type: str) -> str:
    return _site_type(g, site_type).get("curve") or g["growth"]["curve"]


def stands(dd: DistrictData, cfg: dict, g: dict, idx: np.ndarray) -> list[Stand]:
    """The trees at candidate indices idx, grouped by size class, planting year and site type."""
    a = assign(dd, cfg, g)
    idx = np.asarray(idx, np.int64)
    classes, types, horizon = class_ids(g), site_type_ids(g), int(g["horizonYear"])
    code = a.cls[idx].astype(np.int64) * 1_000_000 + a.year[idx].astype(np.int64) * 100 + a.site[idx]
    out = []
    for value in np.unique(code):
        k, year, s = int(value // 1_000_000), int(value // 100 % 10_000), int(value % 100)
        curve = _curve_for(g, types[s])
        who, _empty = standing(g, types[s], year)
        states = []
        for age, p in who:
            crown, height = class_size(g, classes[k], age, curve)
            states.append((crown / 2, height, p))
        crown, height = class_size(g, classes[k], horizon - year, curve)
        out.append(Stand(pos=np.flatnonzero(code == value), cls=k, year=year, site=s, states=tuple(states),
                         crown_m=crown, height_m=height,
                         alive=planted_share(g, types[s]) * survival(g, horizon - year, types[s]),
                         occupied=sum(p for _a, p in who), replanted=replantings(g, types[s], year)))
    return out


def expected_canopy_cells(dd: DistrictData, cfg: dict, g: dict, idx: np.ndarray) -> float:
    """Expected new canopy inside the district from these trees in the horizon year, in 2 m
    cells (a fraction of a cell counts).

    A cell under today's canopy adds nothing. Elsewhere the chance a cell is under a new crown
    is 1 - the product over the trees that could cover it of (1 - chance that tree stands x
    share of the cell its crown covers): crowns that overlap are not counted twice, and a tree
    counts by its chance of being alive. Crowns here are a few cells wide, so a cell at a
    crown's edge counts by the share of it the crown covers."""
    idx = np.asarray(idx, np.int64)
    if len(idx) == 0:
        return 0.0
    c, grid = dd.cand, dd.grid
    cells, logs = [], []
    for st in stands(dd, cfg, g, idx):
        cover: dict[tuple[int, int], float] = {}
        for radius, _height, p in st.states:
            dr, dc, frac = disc_fractions(radius, grid.cell)
            for r_, c_, f_ in zip(dr.tolist(), dc.tolist(), frac.tolist(), strict=True):
                cover[(r_, c_)] = cover.get((r_, c_), 0.0) + p * f_
        if not cover:
            continue
        off = np.array(list(cover), np.int32)
        q = np.minimum(np.array(list(cover.values()), np.float64), 1 - 1e-9)
        i = idx[st.pos]
        flat, w = stamp_weighted(grid, c["x"][i], c["y"][i], off[:, 0], off[:, 1], np.log1p(-q))
        cells.append(flat)
        logs.append(w)
    if not cells:
        return 0.0
    flat, inv = np.unique(np.concatenate(cells), return_inverse=True)
    covered = 1 - np.exp(np.bincount(inv, weights=np.concatenate(logs)))
    new = dd.cd.reshape(-1)[flat] & ~dd.canopy.reshape(-1)[flat]
    return float(covered[new].sum())


# --- what goes in the stored results --------------------------------------------------------------
def per_tree(dd: DistrictData, cfg: dict, g: dict, idx: np.ndarray) -> dict[str, np.ndarray]:
    """Per tree of idx: its size class, planting year and site type (indices), the crown
    diameter and height of the tree planted first, the chance it is alive in the horizon
    year, the chance the site holds a living tree of any age, and the replacement trees it
    is expected to take by then."""
    n = len(idx)
    out = {"cls": np.zeros(n, np.uint8), "year": np.zeros(n, np.int16), "site": np.zeros(n, np.uint8),
           "crownDiameterM": np.zeros(n, np.float32), "heightM": np.zeros(n, np.float32),
           "alive": np.zeros(n, np.float32), "occupied": np.zeros(n, np.float32),
           "replanted": np.zeros(n, np.float32)}
    for st in stands(dd, cfg, g, idx):
        for k, v in (("cls", st.cls), ("year", st.year), ("site", st.site), ("crownDiameterM", st.crown_m),
                     ("heightM", st.height_m), ("alive", st.alive), ("occupied", st.occupied),
                     ("replanted", st.replanted)):
            out[k][st.pos] = v
    return out


def assumptions(g: dict) -> dict:
    """The settings a result was built with, for summary.json."""
    return {
        "model": g["model"],
        "year": int(g["horizonYear"]),
        "curve": g["growth"]["curve"],
        "survivalCase": g["survival"]["case"],
        "planting": {"firstYear": int(g["planting"]["firstYear"]), "lastYear": int(g["planting"]["lastYear"])},
        "replacement": g["replacement"]["mode"],
    }


def site_columns(dd: DistrictData, cfg: dict, g: dict, idx: np.ndarray) -> dict:
    """The growth columns of sites.json: per tree, what the model says about it."""
    t = per_tree(dd, cfg, g, idx)
    return {
        **assumptions(g),
        "classes": class_ids(g),
        "classLabels": [c["label"] for c in g["sizeClasses"]],
        "siteTypes": site_type_ids(g),
        "cls": t["cls"].astype(int).tolist(),
        "siteType": t["site"].astype(int).tolist(),
        "plantYear": t["year"].astype(int).tolist(),
        # decimeters, like x and y; the crown and height of the tree planted first, if alive
        "crownDm": np.round(t["crownDiameterM"] * 10).astype(int).tolist(),
        "heightDm": np.round(t["heightM"] * 10).astype(int).tolist(),
        "alivePct": np.round(t["alive"] * 100).astype(int).tolist(),
    }


def summary_block(dd: DistrictData, cfg: dict, g: dict, idx: np.ndarray) -> dict:
    """The growth block of summary.json for the trees of one setting."""
    a = assign(dd, cfg, g)
    t = per_tree(dd, cfg, g, idx)
    n = len(idx)
    classes = {}
    for k, c in enumerate(g["sizeClasses"]):
        m = t["cls"] == k
        classes[c["id"]] = {
            "label": c["label"],
            "trees": int(m.sum()),
            "crownDiameterM": float(t["crownDiameterM"][m].mean()) if m.any() else None,
            "expectedAlive": float(t["alive"][m].sum()),
        }
    return {
        **assumptions(g),
        "treesPlanted": n,
        "expectedAlive": float(t["alive"].sum()),  # of the trees planted first
        "expectedStanding": float(t["occupied"].sum()),  # sites holding a living tree of any age
        # replacement trees planted by the horizon year, on top of treesPlanted; 0 if none are replaced
        "expectedReplantings": float(t["replanted"].sum()),
        "meanCrownDiameterM": float(t["crownDiameterM"].mean()) if n else None,
        "byClass": classes,
        "classFrom": "district mix" if a.class_from_mix else "sites file",
        "siteTypeFrom": "land class" if a.site_from_land_class else "sites file",
        "note": "Each new tree at its crown in the horizon year, counted by its chance of being alive. "
                "Today's trees are left as they are.",
    }
