"""Command line: `uv run canopy <command>` (store = CANOPY_BUCKET or CANOPY_DATA_DIR).

    serve        local dev server (stand-in for CloudFront + API + Step Functions)
    precompute   run every preset scenario with the precompute engines, then train surrogates
    train        retrain the heat surrogate from precomputed results
    run          run one scenario and print its summary
    ingest       ingest a Technion shade drop folder already in the store
    technion-kit write what the Technion lab needs to compute shade for a district
"""

from __future__ import annotations

import argparse
import json
import time

from .config import load_config


def presets(cfg: dict, districts: list[str] | None = None) -> list[dict]:
    """The scenarios worth having before anyone asks: each strategy at the default priorities
    and the district's target. The browser's first view of each district hits one of these."""
    weights = {p["id"]: p["defaultWeight"] for p in cfg["priorityTypes"]}
    out = []
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        for s in cfg["strategies"]:
            out.append({"district": d["id"], "strategy": s["id"], "weights": weights, "target": d["target"]["pct"]})
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="canopy")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--data", default=None, help="store folder (default build/app-data)")
    s.add_argument("--app", default=None, help="also serve a built app (app/dist)")
    p = sub.add_parser("precompute")
    p.add_argument("--district", nargs="*")
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-train", action="store_true")
    t = sub.add_parser("train")
    t.add_argument("--district", nargs="*")
    r = sub.add_parser("run")
    r.add_argument("scenario", help='JSON, e.g. \'{"district":"202","strategy":"people-wait","target":30}\'')
    r.add_argument("--mode", default="interactive", choices=["interactive", "precompute"])
    r.add_argument("--force", action="store_true")
    i = sub.add_parser("ingest")
    i.add_argument("drop", help="store prefix, e.g. inbox/technion/2027-01-15/")
    k = sub.add_parser("technion-kit")
    k.add_argument("--district", nargs="*")
    a = ap.parse_args(argv)

    import os

    if getattr(a, "data", None):
        os.environ["CANOPY_DATA_DIR"] = a.data
    from .store import store_from_env

    cfg = load_config()
    store = store_from_env()

    if a.cmd == "serve":
        from .devserver import serve

        serve(str(store.root), a.port, a.app)
    elif a.cmd == "precompute":
        from .run import run_all

        for sc in presets(cfg, a.district):
            t0 = time.perf_counter()
            summ = run_all(store, cfg, sc, mode="precompute", force=a.force)
            c = summ["canopy"]
            print(
                f"{sc['district']} {sc['strategy']:<20} {summ['hash']}  trees {summ['trees']['new']:>6}  "
                f"canopy {c['todayPct']:.1f}% -> {c['afterPct']:.1f}% (target {c['targetPct']}%)  "
                f"{time.perf_counter() - t0:.1f}s"
            )
        if not a.no_train:
            a.cmd = "train"
    if a.cmd == "train":
        from .heat.surrogate import train

        for d in cfg["districts"]:
            if a.district and d["id"] not in a.district:
                continue
            m = train(store, cfg, d["id"])
            print(f"surrogate {d['id']}: r2 {m['r2']:.4f}  rmse {m['rmse']:.4f}  on {len(m['trainedOn'])} scenarios + baseline")
    elif a.cmd == "run":
        from .run import run_all

        summ = run_all(store, cfg, json.loads(a.scenario), mode=a.mode, force=a.force)
        print(json.dumps({k: summ[k] for k in ("hash", "trees", "canopy", "engines", "timings")}, indent=1))
    elif a.cmd == "ingest":
        from .shade.technion import ingest_drop

        print(json.dumps(ingest_drop(store, cfg, a.drop), indent=1))
    elif a.cmd == "technion-kit":
        from .shade.technion import write_kit

        for d in cfg["districts"]:
            if not a.district or d["id"] in a.district:
                print(json.dumps(write_kit(store, cfg, d["id"])))


if __name__ == "__main__":
    main()
