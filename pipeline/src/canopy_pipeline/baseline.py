"""Today's trees in the horizon year: canopy carried forward by the change measured between
two lidar flights (docs/app/todays-trees-model.md, config/baseline.json).

The growth model (growth.py) is about the trees the tool plants. This one is about the canopy
that is already there. For each kind of land in a district it takes the canopy gained and
lost between 2017 and 2021 and carries today's canopy forward to the horizon year. It gives
areas, not a map: baseline_map.py turns them into the crowns that shade and heat use.

The model is off unless config baseline.model names it. With it on, the canopy the tool
reports for a setting is

    today's canopy in the horizon year  +  the new trees' canopy x the share of today's open
                                           ground that today's trees have not grown over

No numpy and no district files: everything comes from the measured block of the settings.
"""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path
from typing import Any

FIXED = "fixed"  # config baseline.model: today's canopy stays as it is

# Repo checkout: <root>/pipeline/src/canopy_pipeline/baseline.py -> <root>/config/baseline.json.
# In the Lambda image the file is copied next to the package (see pipeline/Dockerfile).
_CANDIDATES = [
    Path(os.environ["CANOPY_BASELINE_CONFIG"]) if os.environ.get("CANOPY_BASELINE_CONFIG") else None,
    Path(__file__).resolve().parent / "baseline.json",
    Path(__file__).resolve().parents[3] / "config" / "baseline.json",
]
METHODS = ("trend", "line", "hold")


class BaselineError(ValueError):
    """The settings ask for something the model cannot give."""


# --- settings ---------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def load_baseline() -> dict[str, Any]:
    for p in _CANDIDATES:
        if p is not None and p.is_file():
            return json.loads(p.read_text())
    raise FileNotFoundError("config/baseline.json not found; set CANOPY_BASELINE_CONFIG")


def model_name(cfg: dict) -> str:
    """The model config/app.json names (baseline.model): "fixed", or the one in
    config/baseline.json."""
    return cfg.get("baseline", {}).get("model", FIXED)


def active(cfg: dict) -> dict | None:
    """The settings when the model is on, None when today's canopy is held as it is.
    cfg["baseline"] may carry its own settings under "settings" (tests and comparisons);
    otherwise they are config/baseline.json."""
    name = model_name(cfg)
    if name == FIXED:
        return None
    b = cfg["baseline"].get("settings") or load_baseline()
    if name != b["model"]:
        raise BaselineError(f"config baseline.model is {name!r}; have {FIXED!r} and {b['model']!r}")
    return b


def with_model(cfg: dict, on: bool = True, **changes) -> dict:
    """A copy of the config with the model on or off. changes replace top-level blocks of the
    settings, merged one level deep: with_model(cfg, projection={"method": "line"})."""
    if not on:
        return {**cfg, "baseline": {**cfg.get("baseline", {}), "model": FIXED}}
    b = dict(cfg.get("baseline", {}).get("settings") or load_baseline())
    for k, v in changes.items():
        b[k] = {**b[k], **v} if isinstance(v, dict) and isinstance(b.get(k), dict) else v
    return {**cfg, "baseline": {**cfg.get("baseline", {}), "model": b["model"], "settings": b}}


# --- one kind of land ---------------------------------------------------------------------------
def interval_years(b: dict) -> int:
    return int(b["measured"]["toYear"]) - int(b["measured"]["fromYear"])


def years_ahead(b: dict) -> int:
    n = int(b["horizonYear"]) - int(b["measured"]["toYear"])
    if n < 0:
        raise BaselineError(f"horizon year {b['horizonYear']} is before the last flight, {b['measured']['toYear']}")
    return n


def yearly(row: dict, years: int) -> tuple[float, float]:
    """(share of canopy lost each year, acres gained each year) that turn canopy2017 into
    canopy2021 over the interval, when each year loses the same share of the canopy standing
    and gains the same area. Canopy gained in the interval is itself exposed to loss, so the
    yearly gain is a little more than gained / years."""
    c0, lost, gained = float(row["canopy2017"]), float(row["lost"]), float(row["gained"])
    if c0 <= 0 or lost <= 0:
        return 0.0, gained / years
    share = min(lost / c0, 1.0)
    if share >= 1.0:  # every cell of canopy was lost: nothing to fit a yearly rate to
        return 1.0, gained
    rate = 1 - (1 - share) ** (1 / years)
    return rate, gained * rate / share


def planted_share(row: dict, b: dict) -> float:
    """The share of a kind of land's measured gain that is left out as trees new since the
    first flight, so that only the trees standing today are grown.

    gain.planted "measured": the land's own share, gainedNew / gained (gain on patches of
    canopy that hold no canopy of the first flight, counted by scripts/baseline_inputs.py).
    "share": gain.plantedShare for every kind of land."""
    mode = b["gain"].get("planted", "share")
    if mode == "share":
        return float(b["gain"]["plantedShare"])
    if mode != "measured":
        raise BaselineError(f"unknown gain.planted {mode!r}; have 'measured' and 'share'")
    if "gainedNew" not in row:
        raise BaselineError("gain.planted is 'measured' but the measured rows have no gainedNew; "
                            "run scripts/baseline_inputs.py")
    gained = float(row["gained"])
    return min(max(float(row["gainedNew"]) / gained, 0.0), 1.0) if gained > 0 else 0.0


def carry(row: dict, b: dict, years: int | None = None, method: str | None = None, loss_factor: float = 1.0) -> float:
    """Acres of canopy on one kind of land `years` after the last flight (default: in the
    horizon year), from the canopy at that flight.

    trend   lose the same share and gain the same area every year, as measured
    line    the net change per year between the flights continues unchanged
    hold    no change

    The gain from trees new since the first flight is left out (planted_share). loss_factor scales
    the yearly loss (0.5: half the measured loss), for what-if tables. The result stays
    between 0 and the land's area."""
    method = method or b["projection"]["method"]
    if method not in METHODS:
        raise BaselineError(f"unknown projection method {method!r}; have {', '.join(METHODS)}")
    n = years_ahead(b) if years is None else years
    t = interval_years(b)
    now = float(row["canopy2021"])
    keep = 1 - planted_share(row, b)
    if method == "hold" or n == 0:
        out = now
    elif method == "line":
        out = now + n * (keep * float(row["gained"]) - loss_factor * float(row["lost"])) / t
    else:
        rate, gain = yearly(row, t)
        rate, gain = rate * loss_factor, gain * keep
        left = (1 - rate) ** n
        out = now * left + (gain * (1 - left) / rate if rate > 0 else gain * n)
    return min(max(out, 0.0), float(row["acres"]))


# --- a district -----------------------------------------------------------------------------------
def _rows(b: dict, district_id: str) -> dict[str, dict]:
    rows = b["measured"]["districts"].get(district_id)
    if not rows:
        raise BaselineError(f"config/baseline.json has no measured canopy change for district {district_id}")
    return rows


def project(b: dict, district_id: str, method: str | None = None, loss_factor: dict[str, float] | None = None) -> dict:
    """The district's canopy at the last flight and in the horizon year, in acres, with the
    same for each kind of land. loss_factor scales the yearly loss of the classes it names."""
    by_class, land, now, then = {}, 0.0, 0.0, 0.0
    for cid, row in _rows(b, district_id).items():
        c = carry(row, b, method=method, loss_factor=(loss_factor or {}).get(cid, 1.0))
        by_class[cid] = {"acres": float(row["acres"]), "today": float(row["canopy2021"]), "horizon": c}
        land, now, then = land + float(row["acres"]), now + float(row["canopy2021"]), then + c
    return {"acres": land, "today": now, "horizon": then, "byClass": by_class}


def change_factor(b: dict, district_id: str, method: str | None = None) -> float:
    """Today's canopy in the horizon year as a multiple of today's canopy."""
    p = project(b, district_id, method)
    return p["horizon"] / p["today"] if p["today"] > 0 else 1.0


def horizon_pct(b: dict, district_id: str, today_pct: float) -> float:
    """Today's trees in the horizon year, as a share of the district, on the tool's own
    figure for today's canopy (so the two never disagree about today)."""
    return min(100.0, today_pct * change_factor(b, district_id))


def open_ground_kept(b: dict, today_pct: float, then_pct: float) -> float:
    """The share of a new tree's canopy that still counts in the horizon year. The tool counts
    a new crown only over ground that is open today. Where today's trees grow, some of that
    ground is under their canopy by then, so new canopy is scaled by the share of today's
    open ground still open. 1 where today's canopy holds or shrinks."""
    mode = b["newTrees"]["overlap"]
    if mode == "none" or then_pct <= today_pct or today_pct >= 100.0:
        return 1.0
    if mode != "open_ground":
        raise BaselineError(f"unknown newTrees.overlap {mode!r}; have 'open_ground' and 'none'")
    return max(0.0, (100.0 - then_pct) / (100.0 - today_pct))


def canopy_pct(b: dict, district_id: str, today_pct: float, new_pts: float) -> float:
    """The district's canopy in the horizon year: today's trees then, plus the new trees'
    points of canopy (computed as if today's canopy stood still) on the ground still open."""
    then = horizon_pct(b, district_id, today_pct)
    return then + new_pts * open_ground_kept(b, today_pct, then)


# --- what goes in the stored results ----------------------------------------------------------
def _district_planted_share(b: dict, district_id: str) -> float:
    rows = _rows(b, district_id).values()
    gained = sum(float(r["gained"]) for r in rows)
    return sum(float(r["gained"]) * planted_share(r, b) for r in rows) / gained if gained > 0 else 0.0


def published_block(b: dict, today_pct: float, then_meta: dict | None) -> dict | None:
    """What published growth and death rates would make of today's trees, for the comparison
    beside the model's figure: the district build's multiples (baseline_map.published_factors,
    kept in the district's meta.json) on the tool's own figure for today's canopy. None for a
    district built before the comparison was."""
    pub = (then_meta or {}).get("published")
    if not pub or not pub.get("rows"):
        return None
    rows = sorted(pub["rows"], key=lambda r: r["deathsPerYear"])
    return {
        "trunkCmPerYear": float(pub["trunkCmPerYear"]),
        "cases": [{"deathsPerYear": float(r["deathsPerYear"]), "pct": min(100.0, today_pct * float(r["factor"]))}
                  for r in rows],
    }


def summary_block(cfg: dict, b: dict, district_id: str, today_pct: float, then_meta: dict | None = None) -> dict:
    """The baseline block of summary.json: the same for every setting of a district.
    then_meta: the district's meta.json block "then", for the published-rates comparison."""
    p = project(b, district_id)
    then = horizon_pct(b, district_id, today_pct)
    labels = {c["id"]: c["label"] for c in cfg["landClasses"]}
    return {
        "model": b["model"],
        "year": int(b["horizonYear"]),
        "method": b["projection"]["method"],
        "measured": {"fromYear": int(b["measured"]["fromYear"]), "toYear": int(b["measured"]["toYear"])},
        "planted": b["gain"].get("planted", "share"),
        # the share of the district's measured gain left out as trees new since the first flight
        "plantedShare": _district_planted_share(b, district_id),
        "todayPct": today_pct,
        "pct": then,  # today's trees in the horizon year, with no new tree
        "changePts": then - today_pct,
        "newTreesKept": open_ground_kept(b, today_pct, then),
        "crowns": b["map"]["crowns"],
        **({"published": pub} if (pub := published_block(b, today_pct, then_meta)) else {}),
        "byClass": [
            {
                "id": cid,
                "label": labels.get(cid, cid),
                "acres": r["acres"],
                "todayPct": 100.0 * r["today"] / r["acres"] if r["acres"] else 0.0,
                "pct": 100.0 * r["horizon"] / r["acres"] if r["acres"] else 0.0,
            }
            for cid, r in p["byClass"].items()
        ],
    }
