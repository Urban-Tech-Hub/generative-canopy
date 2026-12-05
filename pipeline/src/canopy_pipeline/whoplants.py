"""Who would have to plant: the selected trees grouped by who controls the land.

Privacy rule from the landing page: name owner types and large public or institutional owners,
never individual homeowners. It is enforced twice:
  * the data build only records owner names for lots whose land class maps to a category with
    nameOwners=true (public housing, schools, institutions, other public land), so private
    names never enter pipeline data;
  * here, names are only emitted when ownerNaming.enabled is on (it is off while results are
    synthetic) and an owner has at least ownerNaming.minSites trees.
"""

from __future__ import annotations

from collections import Counter

import numpy as np

from .district import DistrictData


def who_plants(dd: DistrictData, cfg: dict, idx: np.ndarray) -> list[dict]:
    classes = cfg["landClasses"]
    cats = {c["id"]: c for c in cfg["whoPlants"]}
    cls = dd.cand["cls"][idx]
    owner = dd.cand["owner"][idx]
    n = max(1, len(idx))
    naming = cfg["ownerNaming"]
    rows = []
    for cat_id, cat in cats.items():
        members = [i for i, c in enumerate(classes) if c["whoPlants"] == cat_id]
        sel = np.isin(cls, members)
        count = int(sel.sum())
        row = {
            "id": cat_id,
            "label": cat["label"],
            "color": cat["color"],
            "controller": cat["controller"],
            "programs": cat.get("programs", []),
            "trees": count,
            "share": count / n,
            "owners": [],
        }
        if naming["enabled"] and cat.get("nameOwners") and count:
            counts = Counter(int(o) for o in owner[sel] if o >= 0)
            row["owners"] = [
                {"name": dd.owners[o], "trees": k}
                for o, k in counts.most_common()
                if k >= naming["minSites"]
            ]
        rows.append(row)
    return sorted(rows, key=lambda r: -r["trees"])
