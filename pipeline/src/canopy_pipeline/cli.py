"""Command line: `uv run canopy <command>` (store = CANOPY_BUCKET or CANOPY_DATA_DIR).

    serve        local dev server (stand-in for CloudFront; --on-demand also builds missing settings)
    precompute   build every setting a board can reach (16 per district: every combination of the
                 four switches, none included) with the precompute engines; all are fully
                 simulated. Skips settings already stored unless --force.
    prebuild     the same list, as a quick fill-in: builds only what is missing, keeps going past
                 a failed setting and exits 1 if any failed
    run          build one setting and print its summary
    place        run placement engines on a district and compare what they deliver; stores
                 nothing (docs/app/placement-api.md)
    growth       the growth and survival model: crowns by size class, survival by site type, and
                 canopy with every switch on under the fixed rule and under the model; stores
                 nothing (docs/app/growth-model.md)
    baseline     today's trees in 2040: canopy gained and lost 2017 to 2021 by kind of land, and
                 canopy with every switch on with today's canopy held and carried forward;
                 stores nothing (docs/app/todays-trees-model.md)
    ingest       ingest a Technion shade drop folder already in the store
    technion-kit write what the Technion lab needs to compute shade for a district
"""

from __future__ import annotations

import argparse
import json
import time

from .config import load_config
from .scenario import all_settings

__all__ = ["all_settings", "main"]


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
    b = sub.add_parser("prebuild")
    b.add_argument("--district", nargs="*")
    b.add_argument("--limit", type=int, default=None, help="stop after this many new settings")
    r = sub.add_parser("run")
    r.add_argument("scenario", help='JSON, e.g. \'{"district":"202","strategies":{"street":1,"public":1}}\' '
                                    "(switches left out are off)")
    r.add_argument("--mode", default="precompute", choices=["interactive", "precompute"])
    r.add_argument("--force", action="store_true")
    pl = sub.add_parser("place")
    pl.add_argument("--district", nargs="*")
    pl.add_argument("--engine", nargs="*", help="engines to run (default: every registered engine)")
    pl.add_argument("--geojson", default=None, metavar="DIR",
                    help="also write each layout to DIR/<district>_<engine>.geojson (longitude, latitude)")
    gr = sub.add_parser("growth")
    gr.add_argument("--district", nargs="*")
    gr.add_argument("--markdown", action="store_true", help="print the tables as Markdown, for the docs")
    bl = sub.add_parser("baseline")
    bl.add_argument("--district", nargs="*")
    bl.add_argument("--markdown", action="store_true", help="print the tables as Markdown, for the docs")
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

        for sc in all_settings(cfg, a.district):
            t0 = time.perf_counter()
            summ = run_all(store, cfg, sc, mode="precompute", force=a.force)
            c, n = summ["canopy"], summ["trees"]["byTier"]
            on = "+".join(summ["strategies"]["on"]) or "none"
            print(
                f"{sc['district']} {on:<22} {summ['hash']}  trees {summ['trees']['new']:>6} "
                f"({n['street']}/{n['public']}/{n['private']}/{n['paved']})  canopy {c['todayPct']:.1f}% -> {c['afterPct']:.1f}%  "
                f"{time.perf_counter() - t0:.1f}s", flush=True,
            )
    elif a.cmd == "prebuild":
        from .run import is_ready, prepare, run_all

        todo = all_settings(cfg, a.district)
        built = 0
        failed: list[str] = []
        t0 = time.perf_counter()
        for sc in todo:
            h = None
            try:  # one bad setting must not end the batch
                h, _sc, _job = prepare(store, cfg, sc, mode="precompute")
                if is_ready(store, h):
                    continue
                run_all(store, cfg, sc, mode="precompute")
            except Exception as e:  # noqa: BLE001 - reported below, and in the exit status
                failed.append(h or json.dumps(sc, sort_keys=True))
                print(f"prebuild: {failed[-1]} failed: {type(e).__name__}: {e}"[:300], flush=True)
                continue
            built += 1
            if built % 25 == 0:
                print(f"{built} settings built, {time.perf_counter() - t0:.0f}s", flush=True)
            if a.limit and built >= a.limit:
                break
        print(f"prebuild: {built} new settings of {len(todo)} reachable, {len(failed)} failed")
        if failed:
            print("failed: " + " ".join(failed[:20]) + (f" ... (+{len(failed) - 20})" if len(failed) > 20 else ""))
            raise SystemExit(1)
    elif a.cmd == "run":
        from .run import run_all

        summ = run_all(store, cfg, json.loads(a.scenario), mode=a.mode, force=a.force)
        print(json.dumps({k: summ[k] for k in ("hash", "strategies", "trees", "canopy", "goal", "engines", "timings")}, indent=1))
    elif a.cmd == "place":
        from .placement.report import compare

        raise SystemExit(compare(store, cfg, a.district, a.engine, a.geojson))
    elif a.cmd == "growth":
        from .growth_report import report

        report(store, cfg, a.district, markdown=a.markdown)
    elif a.cmd == "baseline":
        from .baseline_report import report as baseline_report

        baseline_report(store, cfg, a.district, markdown=a.markdown)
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
