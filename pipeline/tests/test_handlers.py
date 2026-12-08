"""The Lambda handlers, wired the way infra/app/template.yaml wires them, without AWS:
API Gateway events into api_handler, and the state machine's Select -> Shade -> Heat ->
Summarize chain (MarkFailed on error) run in-process in place of Step Functions."""

import json

import pytest
from canopy_pipeline.aws import handlers
from canopy_pipeline.run import read_status, rkey
from canopy_pipeline.store import read_json

from .conftest import scenario

SECRET = "s" * 40


def run_state_machine(job: dict, fail_at: str | None = None) -> dict:
    steps = [handlers.select_handler, handlers.shade_handler, handlers.heat_handler, handlers.summarize_handler]
    try:
        for step in steps:
            if fail_at and step.__name__.startswith(fail_at):
                raise RuntimeError(f"{fail_at} blew up")
            job = step(job, None)
        return job
    except Exception as e:  # noqa: BLE001 - States.ALL: ResultPath $.error, then MarkFailed
        cause = json.dumps({"errorMessage": str(e), "errorType": type(e).__name__})
        return handlers.failed_handler({**job, "error": {"Error": type(e).__name__, "Cause": cause}}, None)


def event(method: str, path: str, body: dict | None = None, secret: str = SECRET) -> dict:
    return {
        "rawPath": path,
        "requestContext": {"http": {"method": method}},
        "headers": {"x-gc-origin-verify": secret},
        "body": json.dumps(body) if body is not None else None,
        "isBase64Encoded": False,
    }


def with_on_demand(cfg: dict, on: bool) -> dict:
    return {**cfg, "delivery": {**cfg["delivery"], "onDemand": on}}


@pytest.fixture()
def lam(mini, cfg, monkeypatch):
    store, _ = mini
    jobs: list[dict] = []
    monkeypatch.setattr(handlers, "load_config", lambda: with_on_demand(cfg, True))
    monkeypatch.setattr(handlers, "_STORE", store)
    monkeypatch.setattr(handlers, "_launch_step_functions", jobs.append)
    monkeypatch.setenv("CANOPY_ORIGIN_SECRET", SECRET)
    return store, jobs


def test_api_starts_pipeline_and_chain_finishes(lam):
    store, jobs = lam
    r = handlers.api_handler(event("POST", "/api/scenarios", scenario()), None)
    assert r["statusCode"] == 202 and r["headers"]["cache-control"] == "no-store"
    h = json.loads(r["body"])["hash"]
    assert len(jobs) == 1 and jobs[0]["allowPaid"] is False

    out = run_state_machine(jobs[0])
    assert set(out["timings"]) == {"select", "shade", "heat", "summarize"}
    assert read_json(store, rkey(h, "summary.json"))["hash"] == h

    r = handlers.api_handler(event("GET", f"/api/scenarios/{h}"), None)
    assert json.loads(r["body"])["state"] == "ready"


def test_failure_marks_scenario_failed(lam):
    store, jobs = lam
    h = json.loads(handlers.api_handler(event("POST", "/api/scenarios", scenario(level="full")), None)["body"])["hash"]
    run_state_machine(jobs[0], fail_at="shade")
    st = read_status(store, h)
    assert st["state"] == "failed" and "shade blew up" in st["error"]
    assert json.loads(handlers.api_handler(event("GET", f"/api/scenarios/{h}"), None)["body"])["state"] == "failed"


def test_post_refused_unless_on_demand(lam, cfg, monkeypatch):
    store, jobs = lam
    monkeypatch.setattr(handlers, "load_config", lambda: with_on_demand(cfg, False))
    before = sorted(p for p in store.root.rglob("*"))
    r = handlers.api_handler(event("POST", "/api/scenarios", scenario()), None)
    assert r["statusCode"] == 404 and json.loads(r["body"]) == {"error": "not found"}  # as the dev server
    assert jobs == [] and sorted(p for p in store.root.rglob("*")) == before  # nothing started or written
    assert handlers.api_handler(event("GET", "/api/health"), None)["statusCode"] == 200


def test_api_answers_only_through_cloudfront(lam):
    assert handlers.api_handler(event("GET", "/api/health", secret="wrong"), None)["statusCode"] == 403
    assert handlers.api_handler(event("GET", "/api/health"), None)["statusCode"] == 200
    assert handlers.api_handler(event("GET", "/api/nope"), None)["statusCode"] == 404


def test_technion_ingest_waits_for_manifest(lam):
    ev = {"detail": {"bucket": {"name": "b"}, "object": {"key": "inbox/technion/d1/baseline_h09.npy"}}}
    assert handlers.technion_ingest_handler(ev, None) == {"skipped": "inbox/technion/d1/baseline_h09.npy"}
