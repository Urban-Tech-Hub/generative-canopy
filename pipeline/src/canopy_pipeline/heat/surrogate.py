"""Train the heat surrogate from precomputed results.

Every heat step leaves pipeline-data/work/<hash>/heat.npz with its input (sun exposure on the
10 m grid) and output. Training pools the precomputed ones per district (engine standin today,
infrared once wired) and fits a ridge regression on the surrogate features. The fit is small
enough to read: one coefficient per feature, saved as JSON next to the R2 and the scenarios it
saw. Swap in a stronger model (gradient boosting, a small CNN exported to ONNX) behind the same
SurrogateHeat interface when real heat data shows the linear fit is not enough.
"""

from __future__ import annotations

from datetime import UTC, datetime

import numpy as np

from ..district import load_district
from ..store import Store, read_json, read_npz, write_json
from . import SURROGATE_FEATURES, surrogate_features, surrogate_key

TRAIN_ENGINES = {"standin", "infrared"}


def train(store: Store, cfg: dict, district_id: str, ridge: float = 1e-3) -> dict:
    dd = load_district(store, cfg, district_id)
    cells = dd.heat["cells"].astype(np.int64)
    xs, ys, used = [], [], []
    for key in store.list("pipeline-data/work/"):
        if not key.endswith("/heat.npz"):
            continue
        z = read_npz(store, key)
        if str(z["district"]) != district_id or str(z["engine"]) not in TRAIN_ENGINES:
            continue
        if str(z["resultsVersion"]) != cfg["resultsVersion"]:
            continue
        X = surrogate_features(dd.heat, z["sun_exp"].astype(np.float32))[cells]
        xs.append(X)
        ys.append(z["full"].astype(np.float32).reshape(-1)[cells])
        used.append(key.split("/")[2])
    # the baseline itself is always a training example
    from . import sun_exposure

    xs.append(surrogate_features(dd.heat, sun_exposure(dd))[cells])
    ys.append(dd.heat["base_value"].reshape(-1)[cells])
    X, y = np.concatenate(xs), np.concatenate(ys)
    A = X.T @ X + ridge * len(X) * np.eye(X.shape[1])
    A[0, 0] -= ridge * len(X)  # do not shrink the intercept
    coef = np.linalg.solve(A, X.T @ y)
    pred = X @ coef
    ss_res = float(((y - pred) ** 2).sum())
    ss_tot = float(((y - y.mean()) ** 2).sum())
    model = {
        "kind": "ridge-v1",
        "district": district_id,
        "features": SURROGATE_FEATURES,
        "coef": [float(c) for c in coef],
        "r2": 1 - ss_res / max(ss_tot, 1e-12),
        "rmse": float(np.sqrt(ss_res / len(y))),
        "n": len(y),
        "trainedOn": sorted(used),
        "resultsVersion": cfg["resultsVersion"],
        "trainedAt": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    write_json(store, surrogate_key(cfg, district_id), model)
    dd.extra.pop("surrogate", None)
    return model


def describe(store: Store, cfg: dict, district_id: str) -> dict | None:
    key = surrogate_key(cfg, district_id)
    return read_json(store, key) if store.exists(key) else None
