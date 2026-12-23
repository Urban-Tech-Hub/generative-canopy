"""The planting sites file: what the planting land layer hands the tool's data build.

Format 1. The specification, with examples, is docs/app/planting-sites-contract.md. This
module holds the names and the rules that can be tested on plain columns, so the writer
(scripts/planting_land.py), the reader (scripts/build_app_data.py), the checker
(scripts/check_planting_sites.py) and the tests all use one definition. It needs only numpy.

    <dir>/<cd>_tree_sites.gpkg          one GeoPackage per community district, EPSG:2263 (feet)
        parks_empty_street_spaces       points: street-tree sites in existing tree beds
        sites_<layout>                  points: every other site (the tool reads sites_all)

<dir> and <layout> come from config siting.sites. A site is a place a tree could stand. The
file lists every one and applies no spacing; the placement engine spaces them and decides
which get a tree.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np

FORMAT = 1
CRS = "EPSG:2263"  # NAD83 / New York Long Island, US survey feet
STREET_SPACES_LAYER = "parks_empty_street_spaces"

# Columns of a sites_<layout> layer. Every value is text.
REQUIRED = ("land_class", "ground", "bbl")
OPTIONAL = ("size", "step")
GROUND = ("open", "paved")
STREET = "street"  # the land class of a site in the right of way
OFF_LOT = (STREET, "park")  # the only land classes a site off every tax lot may have


def file_name(cd: str) -> str:
    return f"{cd}_tree_sites.gpkg"


def layout_layer(layout: str) -> str:
    return f"sites_{layout}"


def problems(columns: Mapping[str, Sequence[str]], x: np.ndarray, y: np.ndarray,
             class_ids: Sequence[str], size_ids: Sequence[str]) -> list[str]:
    """Every rule a sites_<layout> layer breaks, as sentences; empty when it breaks none.

    columns   the layer's attribute columns by name (text values; a missing value is "")
    x, y      site coordinates in the file's CRS, feet
    class_ids config landClasses ids; size_ids config treeSizes ids

    1. The columns land_class, ground and bbl are present.
    2. land_class is a config landClasses id.
    3. ground is "open" or "paved".
    4. bbl is "" (off every tax lot) or the 10 digits of a tax lot's borough, block and lot.
    5. A site off every tax lot has land class "street" or "park".
    6. A street site is off every tax lot and on open ground.
    7. A site on paved ground is on a tax lot.
    8. size, when the column is present, is "" or a config treeSizes id.
    9. Coordinates are finite, and no two sites share a point.
    """
    missing = [c for c in REQUIRED if c not in columns]
    if missing:
        why = "a file written before Dec 10, 2026 needs scripts/planting_land.py run again"
        return [f"missing column(s) {', '.join(missing)}: the layer is not planting sites format {FORMAT} ({why})"]
    n = len(x)
    col = {k: np.array(["" if v is None else str(v) for v in columns[k]], dtype=object) for k in columns}
    if any(len(v) != n for v in col.values()) or len(y) != n:
        return ["columns and coordinates differ in length"]
    out = []

    def count(mask: np.ndarray, what: str, example=None) -> None:
        if mask.any():
            eg = f' (for example "{example[mask][0]}")' if example is not None else ""
            out.append(f"{int(mask.sum()):,} sites {what}{eg}")

    land, ground, bbl = col["land_class"], col["ground"], col["bbl"]
    count(~np.isin(land, list(class_ids)), "have a land_class that is not in config landClasses", land)
    count(~np.isin(ground, GROUND), 'have a ground that is not "open" or "paved"', ground)
    on_lot = bbl != ""
    count(on_lot & ~np.array([len(b) == 10 and b.isdigit() for b in bbl], bool), "have a bbl that is not 10 digits", bbl)
    count(~on_lot & ~np.isin(land, OFF_LOT), 'are off every tax lot but not land class "street" or "park"', land)
    count((land == STREET) & (on_lot | (ground != "open")), "are street sites on a tax lot or on paved ground")
    count((ground == "paved") & ~on_lot, "are on paved ground but off every tax lot")
    if "size" in col:
        count(~np.isin(col["size"], ["", *size_ids]), "have a size that is not in config treeSizes", col["size"])
    finite = np.isfinite(x) & np.isfinite(y)
    count(~finite, "have no usable coordinates")
    pts = np.round(np.stack([x[finite], y[finite]], 1) * 100).astype(np.int64)  # hundredths of a foot
    dup = len(pts) - len(np.unique(pts, axis=0))
    if dup:
        out.append(f"{dup:,} sites stand on a point another site already has")
    return out
