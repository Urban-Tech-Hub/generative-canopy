"""Local stand-in for CloudFront, for development.

Serves the store folder (build/app-data) at /data/ and /results/ like CloudFront. The public
tool only displays stored results, so by default a setting that has not been built is simply
missing. With --on-demand (development only) the server tells the app it may ask for a missing
setting and builds it in a background thread, so every combination of switches can be tried without
building all 16 settings per district first. The Vite dev server proxies to it
(app/vite.config.ts).

    uv run canopy serve --port 8787 [--on-demand]
"""

from __future__ import annotations

import json
import mimetypes
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from . import api
from .config import load_config
from .run import set_status, step_heat, step_select, step_shade, step_summarize
from .store import LocalStore

_POOL = ThreadPoolExecutor(max_workers=2)


def _job(store, cfg, job):
    h = job["hash"]
    try:
        t = {}
        t["select"] = step_select(store, cfg, h, engine=job["engines"]["placement"])
        t["shade"] = step_shade(store, cfg, h, engine=job["engines"]["shade"])
        t["heat"] = step_heat(store, cfg, h, engine=job["engines"]["heat"], allowPaid=job["allowPaid"])
        step_summarize(store, cfg, h, timings=t)
    except Exception as e:
        set_status(store, h, "failed", error=f"{type(e).__name__}: {e}")
        raise


def make_handler(store: LocalStore, cfg: dict, app_dir: Path | None, on_demand: bool = False):
    config_path = f"/data/{cfg['dataVersion']}/config.json"

    class Handler(SimpleHTTPRequestHandler):
        def log_message(self, fmt, *args):  # quieter
            if "/api/" in (self.path or ""):
                super().log_message(fmt, *args)

        def _json(self, code: int, obj: dict):
            body = json.dumps(obj).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _file(self, path: Path):
            if not path.is_file():
                self._json(404, {"error": "not found"})
                return
            data = path.read_bytes()
            ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            if path.suffix in (".u8", ".u32", ".f32"):
                ctype = "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store" if path.name == "status.json" else "max-age=60")
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            p = urlparse(self.path).path
            if p == "/api/health":
                return self._json(*api.health(cfg))
            if p.startswith("/api/scenarios/"):
                if not on_demand:
                    return self._json(404, {"error": "not found"})
                return self._json(*api.get_scenario(store, p.rsplit("/", 1)[-1]))
            if on_demand and p == config_path:
                served = json.loads(store._p(p.lstrip("/")).read_text())
                served["delivery"] = {**served.get("delivery", {}), "onDemand": True}
                return self._json(200, served)
            if p.startswith(("/data/", "/results/")):
                try:
                    return self._file(store._p(p.lstrip("/")))
                except ValueError:
                    return self._json(400, {"error": "bad path"})
            if app_dir is not None:
                f = app_dir / (p.lstrip("/") or "index.html")
                return self._file(f if f.is_file() else app_dir / "index.html")
            return self._json(404, {"error": "not found"})

        def do_POST(self):
            p = urlparse(self.path).path
            if p != "/api/scenarios" or not on_demand:
                return self._json(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(min(n, api.MAX_BODY + 1))
            code, obj = api.post_scenario(store, cfg, body, lambda job: _POOL.submit(_job, store, cfg, job))
            return self._json(code, obj)

    return Handler


def serve(data_dir: str, port: int = 8787, app_dir: str | None = None, on_demand: bool = False) -> None:
    store = LocalStore(data_dir)
    cfg = load_config()
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store, cfg, Path(app_dir) if app_dir else None, on_demand))
    mode = "builds missing settings on request (development only)" if on_demand else "stored results only"
    print(f"canopy dev server on http://127.0.0.1:{port}  (data: {data_dir}; {mode})")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        t.join()
    except KeyboardInterrupt:
        srv.shutdown()
