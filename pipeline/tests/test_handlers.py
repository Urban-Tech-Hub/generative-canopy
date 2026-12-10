"""The one Lambda handler left in infra/app/template.yaml: the Technion drop ingest."""

from canopy_pipeline.aws import handlers


def test_technion_ingest_waits_for_manifest(mini, monkeypatch):
    store, _ = mini
    monkeypatch.setattr(handlers, "_STORE", store)
    ev = {"detail": {"bucket": {"name": "b"}, "object": {"key": "inbox/technion/d1/baseline_h09.npy"}}}
    assert handlers.technion_ingest_handler(ev, None) == {"skipped": "inbox/technion/d1/baseline_h09.npy"}
