"""Lambda entry point for the one function in infra/app/template.yaml: the optional Technion
raster-drop ingest. The public stack computes nothing else; every setting is built ahead with
`canopy precompute` and `canopy prebuild` and uploaded as static files.

Environment (set by infra/app/template.yaml):
    CANOPY_BUCKET            data bucket (data/, pipeline-data/, models/, results/, inbox/)
"""

from __future__ import annotations

import json
import logging

from ..config import load_config
from ..store import store_from_env

log = logging.getLogger()
log.setLevel(logging.INFO)

_STORE = None


def _store():
    global _STORE
    if _STORE is None:
        _STORE = store_from_env()
    return _STORE


# --- Technion drop ingest (EventBridge: S3 Object Created under inbox/technion/) -------------
def technion_ingest_handler(event, context):
    from ..shade.technion import ingest_drop

    key = event.get("detail", {}).get("object", {}).get("key", "")
    if not key.endswith("/manifest.json"):
        return {"skipped": key}  # a drop is ingested when its manifest arrives (upload it last)
    report = ingest_drop(_store(), load_config(), key.rsplit("/", 1)[0] + "/")
    log.info(json.dumps(report))
    return report
