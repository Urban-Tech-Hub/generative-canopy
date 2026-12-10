"""Who would plant: the selected trees grouped by the Product Brief's ten land types, each with
who controls the land, who would plant there and the Urban Forest Plan actions that apply.

Privacy rule from the landing page: name owner types and large public or institutional owners,
never individual homeowners. It is enforced twice:
  * the data build only records owner names for lots whose land class maps to a category with
    nameOwners=true (NYCHA campuses, schoolyards, institutions, other City, State and federal sites), so private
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
            "whoWouldPlant": cat.get("whoWouldPlant", ""),
            "ufpActions": cat.get("ufpActions", []),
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


def who_groups(cfg: dict, rows: list[dict]) -> dict:
    """The six groups the map and its legend show, summed from the ten land types, and the share
    of new trees on public land."""
    by_id = {r["id"]: r for r in rows}
    total = max(1, sum(r["trees"] for r in rows))
    groups = []
    for g in cfg["whoGroups"]:
        n = sum(by_id[m]["trees"] for m in g["members"] if m in by_id)
        groups.append({"id": g["id"], "label": g["label"], "color": g["color"], "public": bool(g["public"]),
                       "trees": n, "share": n / total})
    # from integer counts, so all-public is exactly 1.0 (a sum of float shares can miss it); 0.0 with no trees
    public = sum(g["trees"] for g in groups if g["public"])
    return {"groups": groups, "publicShare": public / total}
