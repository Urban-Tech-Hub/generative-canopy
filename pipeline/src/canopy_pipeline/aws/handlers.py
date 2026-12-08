"""Lambda entry points. One container image, one handler per function (ImageConfig.Command).

Environment (set by infra/app/template.yaml):
    CANOPY_BUCKET            data bucket (data/, pipeline-data/, models/, results/, inbox/)
    CANOPY_STATE_MACHINE     scenario pipeline state machine ARN (api only)
    CANOPY_ORIGIN_SECRET     value CloudFront sends in x-gc-origin-verify (api only)
    CANOPY_LEDGER_TABLE      DynamoDB table for paid-API quotas
    CANOPY_INFRARED_KEY_PARAM SSM parameter holding the Infrared.City key
"""

from __future__ import annotations

import base64
import hmac
import json
import logging
import os

from .. import api
from ..config import load_config
from ..run import set_status, step_heat, step_select, step_shade, step_summarize
from ..store import store_from_env

log = logging.getLogger()
log.setLevel(logging.INFO)

_STORE = None


def _store():
    global _STORE
    if _STORE is None:
        _STORE = store_from_env()
    return _STORE


def _resp(code: int, obj: dict) -> dict:
    return {
        "statusCode": code,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(obj),
    }


def _launch_step_functions(job: dict) -> None:
    import boto3
    from botocore.exceptions import ClientError

    sfn = boto3.client("stepfunctions")
    arn = os.environ["CANOPY_STATE_MACHINE"]
    name = f"{job['hash']}-{os.urandom(3).hex()}"  # unique: a failed run can be retried
    try:
        sfn.start_execution(stateMachineArn=arn, name=name, input=json.dumps(job))
    except ClientError:
        log.exception("start_execution failed")
        raise


# --- API Gateway (HTTP API, payload v2) ----------------------------------------------------
def api_handler(event, context):
    secret = os.environ.get("CANOPY_ORIGIN_SECRET", "")
    got = (event.get("headers") or {}).get("x-gc-origin-verify", "")
    if secret and not hmac.compare_digest(secret, got):
        return _resp(403, {"error": "forbidden"})  # only CloudFront may call the API

    cfg = load_config()
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "")
    store = _store()
    if path == "/api/health":
        return _resp(*api.health(cfg))
    if method == "GET" and path.startswith("/api/scenarios/"):
        return _resp(*api.get_scenario(store, path.rsplit("/", 1)[-1]))
    if method == "POST" and path == "/api/scenarios":
        if not cfg["delivery"]["onDemand"]:
            return _resp(404, {"error": "not found"})  # stored results only, as the dev server without --on-demand
        body = event.get("body") or ""
        raw = base64.b64decode(body) if event.get("isBase64Encoded") else body.encode()
        return _resp(*api.post_scenario(store, cfg, raw, _launch_step_functions))
    return _resp(404, {"error": "not found"})


# --- Step Functions tasks -------------------------------------------------------------------
# Input is the job from api.post_scenario / run.prepare: {hash, mode, engines, allowPaid}.
# Each returns the job plus its own timing so the next state receives everything.
def _task(fn, job: dict, **kw) -> dict:
    out = fn(_store(), load_config(), job["hash"], **kw)
    job = dict(job)
    job.setdefault("timings", {})[fn.__name__.removeprefix("step_")] = out
    return job


def select_handler(job, context):
    return _task(step_select, job)


def shade_handler(job, context):
    return _task(step_shade, job, engine=job["engines"]["shade"])


def heat_handler(job, context):
    # allowPaid comes only from operator-started precompute executions (see run.prepare);
    # the public API always sends False.
    return _task(step_heat, job, engine=job["engines"]["heat"], allowPaid=bool(job.get("allowPaid")))


def summarize_handler(job, context):
    return _task(step_summarize, job, timings=job.get("timings"))


def failed_handler(job, context):
    err = job.get("error", {})
    cause = err.get("Cause", "") if isinstance(err, dict) else str(err)
    try:
        cause = json.loads(cause).get("errorMessage", cause)
    except (ValueError, AttributeError):
        pass
    set_status(_store(), job["hash"], "failed", error=str(cause)[:300])
    return job


# --- Technion drop ingest (EventBridge: S3 Object Created under inbox/technion/) -------------
def technion_ingest_handler(event, context):
    from ..shade.technion import ingest_drop

    key = event.get("detail", {}).get("object", {}).get("key", "")
    if not key.endswith("/manifest.json"):
        return {"skipped": key}  # a drop is ingested when its manifest arrives (upload it last)
    report = ingest_drop(_store(), load_config(), key.rsplit("/", 1)[0] + "/")
    log.info(json.dumps(report))
    return report
