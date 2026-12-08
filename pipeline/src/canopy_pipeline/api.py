"""HTTP API of the local dev server (devserver.py). The deployed stack has no API: it serves
stored results only.

    POST /api/scenarios          body: scenario -> 200 {hash, state: ready} if cached,
                                                   202 {hash, state: queued|running} otherwise
                                 (only with `canopy serve --on-demand`)
    GET  /api/scenarios/<hash>   -> status (404 if unknown)
    GET  /api/health             -> {ok, resultsVersion}

Browsers normally skip the API entirely: they compute the scenario hash themselves and fetch
results/<hash>/summary.json. The API is only hit on a miss, in development.

The API can never choose an engine or spend paid API quota: it always launches the
"interactive" engines from config/app.json, and allowPaid is false.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from datetime import UTC, datetime

from .run import is_ready, prepare, read_status, set_status
from .scenario import ScenarioError, is_hash
from .store import Store

Launcher = Callable[[dict], None]  # receives the job input
STALE_SECONDS = 600
MAX_BODY = 4096


def _age(st: dict) -> float:
    try:
        return (datetime.now(UTC) - datetime.fromisoformat(st["updated"])).total_seconds()
    except (KeyError, ValueError):
        return 1e9


def post_scenario(store: Store, cfg: dict, body: bytes, launch: Launcher) -> tuple[int, dict]:
    if len(body) > MAX_BODY:
        return 413, {"error": "request too large"}
    try:
        raw = json.loads(body or b"{}")
        h, _sc, job = prepare(store, cfg, raw, mode="interactive")
    except (ScenarioError, json.JSONDecodeError) as e:
        return 400, {"error": str(e)}
    if is_ready(store, h):
        return 200, {"hash": h, "state": "ready"}
    st = read_status(store, h)
    if st and st["state"] in ("queued", "running") and _age(st) < STALE_SECONDS:
        return 202, {"hash": h, "state": st["state"]}
    set_status(store, h, "queued")
    try:
        launch(job)
    except Exception as e:  # noqa: BLE001 - surface any launcher failure to the client
        set_status(store, h, "failed", error=f"launch: {type(e).__name__}")
        return 502, {"hash": h, "state": "failed", "error": "could not start the pipeline"}
    return 202, {"hash": h, "state": "queued"}


def get_scenario(store: Store, h: str) -> tuple[int, dict]:
    if not is_hash(h):
        return 400, {"error": "bad hash"}
    if is_ready(store, h):
        return 200, {"hash": h, "state": "ready"}
    st = read_status(store, h)
    if st is None:
        return 404, {"error": "unknown scenario"}
    return 200, {k: st[k] for k in ("hash", "state", "step", "error", "updated") if k in st}


def health(cfg: dict) -> tuple[int, dict]:
    return 200, {"ok": True, "resultsVersion": cfg["resultsVersion"], "dataVersion": cfg["dataVersion"]}
