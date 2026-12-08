"""Command line: `uv run canopy <command>` (store = CANOPY_BUCKET or CANOPY_DATA_DIR).

    serve        local dev server (stand-in for CloudFront; --on-demand also builds missing settings)
    precompute   build the named configurations (strategy x preset x level) with the precompute
                 engines, whose heat counts as simulated, then train the heat estimate
    prebuild     build every other setting (all slider positions) with the estimate engines
    train        retrain the heat estimate from the simulated configurations
    run          build one setting and print its summary
    ingest       ingest a Technion shade drop folder already in the store
    technion-kit write what the Technion lab needs to compute shade for a district
"""

from __future__ import annotations

import argparse
import json
import time

from .config import load_config, preset_positions
from .scenario import all_priority_settings


def presets(cfg: dict, districts: list[str] | None = None) -> list[dict]:
    """The named configurations: every strategy x named priority setting x planting level (32 per
    district with 4 x 4 x 2). These are the ones a heat engine simulates; the browser's first
    view of each district is one of them."""
    out = []
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        for s in cfg["strategies"]:
            for pre in cfg["priorityPresets"]:
                for lv in cfg["plantingLevels"]:
                    out.append({"district": d["id"], "strategy": s["id"], "level": lv["id"],
                                "priorities": preset_positions(cfg, pre["id"])})
    return out


def all_settings(cfg: dict, districts: list[str] | None = None) -> list[dict]:
    """Every setting a board can reach: 4 x 2 x 3^3 = 216 per district."""
    out = []
    for d in cfg["districts"]:
        if districts and d["id"] not in districts:
            continue
        for s in cfg["strategies"]:
            for pr in all_priority_settings(cfg):
                for lv in cfg["plantingLevels"]:
                    out.append({"district": d["id"], "strategy": s["id"], "level": lv["id"], "priorities": pr})
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="canopy")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8787)
    s.add_argument("--data", default=None, help="store folder (default build/app-data)")
    s.add_argument("--app", default=None, help="also serve a built app (app/dist)")
    s.add_argument("--on-demand", action="store_true",
                   help="development only: build a setting that is not stored yet when the app asks for it")
    p = sub.add_parser("precompute")
    p.add_argument("--district", nargs="*")
    p.add_argument("--force", action="store_true")
    p.add_argument("--no-train", action="store_true")
    b = sub.add_parser("prebuild")
    b.add_argument("--district", nargs="*")
    b.add_argument("--limit", type=int, default=None, help="stop after this many new settings")
    t = sub.add_parser("train")
    t.add_argument("--district", nargs="*")
    r = sub.add_parser("run")
    r.add_argument("scenario", help='JSON, e.g. \'{"district":"202","strategy":"people-wait","level":"goal"}\' '
                                    "(priorities default to the Balanced preset)")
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

        serve(str(store.root), a.port, a.app, on_demand=a.on_demand)
    elif a.cmd == "precompute":
        from .run import run_all

        for sc in presets(cfg, a.district):
            t0 = time.perf_counter()
            summ = run_all(store, cfg, sc, mode="precompute", force=a.force)
            c = summ["canopy"]
            print(
                f"{sc['district']} {sc['strategy']:<20} {summ['preset'] or '':<16} {sc['level']:<5} {summ['hash']}  "
                f"trees {summ['trees']['new']:>6}  canopy {c['todayPct']:.1f}% -> {c['afterPct']:.1f}%  "
                f"{time.perf_counter() - t0:.1f}s"
            )
        if not a.no_train:
            a.cmd = "train"
    elif a.cmd == "prebuild":
        from .run import is_ready, prepare, run_all

        todo = all_settings(cfg, a.district)
        built = 0
        failed: list[str] = []
        t0 = time.perf_counter()
        for sc in todo:
            h = None
            try:  # one bad setting must not end the batch
                h, _sc, _job = prepare(store, cfg, sc, mode="interactive")
                if is_ready(store, h):
                    continue
                run_all(store, cfg, sc, mode="interactive")
            except Exception as e:  # noqa: BLE001 - reported below, and in the exit status
                failed.append(h or json.dumps(sc, sort_keys=True))
                print(f"prebuild: {failed[-1]} failed: {type(e).__name__}: {e}"[:300], flush=True)
                continue
            built += 1
            if built % 50 == 0:
                print(f"{built} settings built, {time.perf_counter() - t0:.0f}s", flush=True)
            if a.limit and built >= a.limit:
                break
        print(f"prebuild: {built} new settings of {len(todo)} reachable, {len(failed)} failed")
        if failed:
            print("failed: " + " ".join(failed[:20]) + (f" ... (+{len(failed) - 20})" if len(failed) > 20 else ""))
            raise SystemExit(1)
    if a.cmd == "train":
        from .heat.surrogate import train

        for d in cfg["districts"]:
            if a.district and d["id"] not in a.district:
                continue
            m = train(store, cfg, d["id"])
            print(f"surrogate {d['id']}: r2 {m['r2']:.4f}  rmse {m['rmse']:.4f}  on {len(m['trainedOn'])} scenarios + baseline")
    elif a.cmd == "run":
        from .run import run_all

        raw = json.loads(a.scenario)
        raw.setdefault("priorities", preset_positions(cfg))
        summ = run_all(store, cfg, raw, mode=a.mode, force=a.force)
        print(json.dumps({k: summ[k] for k in ("hash", "level", "trees", "canopy", "engines", "timings")}, indent=1))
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
