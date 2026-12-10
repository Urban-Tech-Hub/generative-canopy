"""Planting sites format 1 (docs/app/planting-sites-contract.md) and the owner split behind it."""

import numpy as np
import pytest
from canopy_pipeline import sites
from canopy_pipeline.landclass import COLUMNS, LOT_CLASSES, lot_classes


def layer(**override):
    """A small valid layer: a median, a park site off every lot, a yard and a paved lot."""
    cols = {
        "land_class": ["street", "park", "home", "commercial"],
        "ground": ["open", "open", "open", "paved"],
        "bbl": ["", "", "2026940097", "2027810500"],
    }
    cols.update(override)
    n = len(cols["land_class"])
    return cols, np.arange(n) * 30.0 + 1_000_000, np.full(n, 240_000.0)


def check(cfg, cols, x, y):
    return sites.problems(cols, x, y, [c["id"] for c in cfg["landClasses"]], [s["id"] for s in cfg["treeSizes"]])


def test_a_valid_layer_has_no_problems(cfg):
    assert check(cfg, *layer()) == []
    assert check(cfg, *layer(size=["", "m", "l", "s"], step=["a", "b", "c", "d"])) == []  # optional columns
    assert check(cfg, {k: [] for k in sites.REQUIRED}, np.zeros(0), np.zeros(0)) == []  # no sites at all
    assert sites.file_name("202") == "202_tree_sites.gpkg" and sites.layout_layer("B") == "sites_B"


@pytest.mark.parametrize(("override", "says"), [
    ({"land_class": ["row", "park", "home", "commercial"]}, "not in config landClasses"),
    ({"ground": ["open", "open", "grass", "paved"]}, 'not "open" or "paved"'),
    ({"bbl": ["", "", "20269400", "2027810500"]}, "not 10 digits"),
    ({"bbl": ["", "", "", "2027810500"]}, "off every tax lot"),  # a yard with no lot
    ({"bbl": ["2026940001", "", "2026940097", "2027810500"]}, "street sites on a tax lot"),
    ({"ground": ["paved", "open", "open", "paved"]}, "street sites on a tax lot or on paved ground"),
    ({"ground": ["open", "paved", "open", "paved"]}, "paved ground but off every tax lot"),
    ({"size": ["", "xl", "", ""]}, "not in config treeSizes"),
])
def test_each_rule_is_named_when_broken(cfg, override, says):
    found = check(cfg, *layer(**override))
    assert any(says in p for p in found), found


def test_columns_and_coordinates(cfg):
    cols, x, y = layer()
    old = {"step": ["a"] * 4, "land_class": cols["land_class"], "bbl": cols["bbl"]}  # written before format 1
    assert "missing column(s) ground" in check(cfg, old, x, y)[0]
    assert "differ in length" in check(cfg, cols, x[:3], y[:3])[0]
    x2 = x.copy()
    x2[1] = x2[0]
    assert any("another site already has" in p for p in check(cfg, cols, x2, y))
    x3 = x.copy()
    x3[2] = np.nan
    assert any("no usable coordinates" in p for p in check(cfg, cols, x3, y))
    none = {**cols, "bbl": [None, None, "2026940097", "2027810500"]}  # a missing value reads as ""
    assert check(cfg, none, x, y) == []


def test_land_classes_match_the_config(cfg):
    ids = [c["id"] for c in cfg["landClasses"]]
    assert ids == [sites.STREET, *LOT_CLASSES]
    assert set(sites.OFF_LOT) <= set(ids)
    tiered = {c for t in cfg["landTiers"] for c in t["classes"]}
    assert tiered == set(ids)  # every land class belongs to a land tier


def test_owner_split():
    pd = pytest.importorskip("pandas")
    rows = [  # OwnerName, OwnerType, LandUse, BldgClass -> land class
        ("SMITH, JANE", "P", "01", "A1", "home"),
        ("123 MAIN REALTY LLC", "P", "02", "C1", "apartment"),
        ("BODEGA CORP", "", "05", "K1", "commercial"),
        ("ST MARYS CHURCH", "X", "08", "M1", "institution"),
        ("ACME METALS INC", "", "06", "F1", "industrial_other"),
        ("NYC DEPT OF SMALL BUSINESS SERVICES", "C", "06", "E1", "other_public"),
        ("NYC TRANSIT AUTHORITY", "X", "07", "U1", "state_federal"),  # public owner marked only tax-exempt
        ("CITY OF NEW YORK REALTY LLC", "P", "05", "K1", "commercial"),  # a firm, whatever its name
        ("NYC HOUSING AUTHORITY", "O", "03", "D3", "public_housing"),
        ("PACT RENAISSANCE COLLABORATIVE", "O", "03", "D3", "public_housing"),  # converted NYCHA campus
        ("NYC PARKS AND RECREATION", "C", "09", "Q1", "park"),
        ("NYC DEPARTMENT OF EDUCATION", "C", "08", "W1", "public_school"),
        ("CHARTER SCHOOL FOUNDATION", "X", "08", "W8", "public_school"),
        (None, None, None, None, "industrial_other"),  # nothing known
    ]
    lots = pd.DataFrame([r[:4] for r in rows], columns=list(COLUMNS))
    got = lot_classes(lots)
    assert list(got) == [r[4] for r in rows]
    assert set(got) <= set(LOT_CLASSES)
