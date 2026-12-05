"""Paper Trail: local web interface for the engine. Standard library only, bound to 127.0.0.1.

Upload a Screener.in export, watch each stage run, then read the research note in the page
and download the HTML report, the JSON data and the Power BI tables.
"""
from __future__ import annotations

import glob
import io
import json
import mimetypes
import os
import re
import threading
import time
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse, parse_qs

from . import valuation
from .pipeline import analyse
from . import powerbi
from .screener import load

ROOT = Path(__file__).resolve().parent.parent
WEB, DATA, REPORTS, PBI = ROOT / "eqf" / "web", ROOT / "data", ROOT / "reports", ROOT / "powerbi"
MAX_UPLOAD = 25 * 1024 * 1024
JOBS: dict[str, dict] = {}
CACHE: dict[str, tuple] = {}          # stem -> (company, valuation) for the Power BI export
LOCK = threading.Lock()
RUN_LOCK = threading.Lock()


def _safe(name: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9 ._&()-]", "", Path(name).stem).strip() or "upload"
    return stem[:80] + ".xlsx"


def _refresh_powerbi(params):
    from .pipeline import is_financial
    pairs = []
    for f in sorted(DATA.glob("*.xlsx")):
        try:
            if f.stem not in CACHE:
                c = load(f)
                if is_financial(c):
                    continue
                CACHE[f.stem] = (c, valuation.run(c, ke=params["ke"], terminal_g=params["tg"]))
            pairs.append(CACHE[f.stem])
        except Exception:                    # one bad file must never block the dashboard for the others
            _log(f.name, "skipped in Power BI refresh")
    if pairs:
        powerbi.export(pairs, PBI)


def _log(name, text):
    try:
        with open(ROOT / "papertrail.log", "a", encoding="utf-8") as log:
            log.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] {name}\n{text}\n")
    except OSError:
        pass


# how long a stage may run before the analysis is stopped (seconds since the last progress)
STAGE_LIMIT = {"explain": 300}
DEFAULT_LIMIT = 90


def _run(job_id, path, params):
    import multiprocessing as mp
    import queue as _q
    from . import worker
    job = JOBS[job_id]
    def stage(s):
        job["stage"] = s; job["done"].append(s) if s not in job["done"] else None; job["t"][s] = time.time() - job["t0"]
    def fail(msg, detail=""):
        _log(path.name, detail or msg)
        job.update(stage="error", error=msg)
    try:
        with RUN_LOCK:                       # one analysis at a time: uploads made in quick succession queue up
            job["t0"] = time.time()
            ctx = mp.get_context("spawn")
            q = ctx.Queue()
            p = ctx.Process(target=worker.run, args=(str(path), {**params, "reports": str(REPORTS)}, q), daemon=True)
            p.start()
            last, cur, r = time.time(), "parse", None
            while True:
                try:
                    kind, *rest = q.get(timeout=1)
                except _q.Empty:
                    if not p.is_alive():
                        return fail("The analysis stopped unexpectedly. Try again; if it repeats, the file may be damaged.")
                    if time.time() - last > STAGE_LIMIT.get(cur, DEFAULT_LIMIT):
                        p.terminate()
                        return fail(f"Stopped: the '{cur}' step took too long, so Paper Trail cancelled it. "
                                    "Banks, NBFCs and insurers are not supported; other companies normally finish in under a minute.")
                    continue
                if kind == "stage":
                    cur, last = rest[0], time.time(); stage(cur)
                elif kind == "done":
                    r = rest[0]; break
                else:
                    if path.exists() and "bank or NBFC" in rest[0]:
                        path.unlink(missing_ok=True)      # keep unsupported files out of the coverage and Power BI data
                    return fail(rest[0], rest[1])
            p.join(5)
            with LOCK:
                CACHE[r["stem"]] = (r.pop("_company"), r.pop("_val"))
                stage("powerbi"); _refresh_powerbi(params)
        job.update(stage="complete", result=r, elapsed=time.time() - job["t0"])
    except Exception as e:  # surface problems on the page and in the log instead of failing silently
        import traceback
        fail(f"{type(e).__name__}: {e}", traceback.format_exc())


def _history():
    out = []
    for f in sorted(REPORTS.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        hi = sum(x["severity"] == "high" for x in d.get("flags", []))
        mc, v = d.get("mc", {}), d.get("valuation", {})
        out.append({"stem": f.stem, "company": d.get("company"), "flags": len(d.get("flags", [])), "high_flags": hi,
                    "rating": "High risk" if hi >= 2 else "Elevated risk" if hi == 1 or len(d.get("flags", [])) >= 3 else "Low risk",
                    "beneish": d.get("beneish"), "piotroski": d.get("piotroski"), "altman": d.get("altman"),
                    "median": mc.get("p50"), "p10": mc.get("p10"), "p90": mc.get("p90"), "prob_above_price": mc.get("prob_above_price"),
                    "price": v.get("inputs", {}).get("price"), "implied_growth": v.get("implied_growth"), "wacc": v.get("inputs", {}).get("wacc"),
                    "html": f.stem + ".html", "json": f.name, "updated": f.stat().st_mtime})
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "PaperTrail/1.0"

    def log_message(self, *a):
        pass

    def _send(self, code, body: bytes, ctype="application/json", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, default=float).encode())

    def _file(self, path: Path, download=False):
        if not path.is_file():
            return self._json({"error": "not found"}, 404)
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype == "application/json":
            ctype += "; charset=utf-8"
        extra = {"Content-Disposition": f'attachment; filename="{path.name}"'} if download else None
        self._send(200, path.read_bytes(), ctype, extra)

    def do_GET(self):
        u = urlparse(self.path); q = parse_qs(u.query); p = unquote(u.path)
        if p in ("/", "/index.html"):
            return self._file(WEB / "index.html")
        if p in ("/favicon.ico", "/icon.png"):
            return self._file(WEB / "icon" / "icon-64.png")
        if p == "/api/ping":
            global LAST_PING
            LAST_PING = time.time()
            return self._json({"ok": True})
        if p == "/api/config":
            return self._json({"claude": bool(os.environ.get("ANTHROPIC_API_KEY")), "data_dir": str(DATA)})
        if p == "/api/history":
            return self._json(_history())
        if p.startswith("/api/job/"):
            j = JOBS.get(p.rsplit("/", 1)[-1])
            if not j:
                return self._json({"error": "unknown job"}, 404)
            return self._json({k: v for k, v in j.items() if k != "t0"})
        if p.startswith("/reports/"):
            name = Path(p[len("/reports/"):]).name           # no directory traversal
            return self._file(REPORTS / name, download="dl" in q)
        if p == "/powerbi.zip":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
                for f in sorted(PBI.glob("*.csv")):
                    z.write(f, f"powerbi/{f.name}")
            return self._send(200, buf.getvalue(), "application/zip", {"Content-Disposition": 'attachment; filename="papertrail_powerbi.zip"'})
        self._json({"error": "not found"}, 404)

    def do_POST(self):
        if urlparse(self.path).path != "/api/analyse":
            return self._json({"error": "not found"}, 404)
        n = int(self.headers.get("Content-Length") or 0)
        if not 0 < n <= MAX_UPLOAD:
            return self._json({"error": "File is empty or larger than 25 MB."}, 400)
        name = _safe(unquote(self.headers.get("X-Filename", "upload.xlsx")))
        body = self.rfile.read(n)
        if body[:2] != b"PK":
            return self._json({"error": "That is not an Excel (.xlsx) file. Use Screener.in's Export to Excel."}, 400)
        DATA.mkdir(exist_ok=True)
        path = DATA / name
        path.write_bytes(body)
        CACHE.pop(path.stem, None)
        params = {"ke": float(self.headers.get("X-Ke", 0.12)), "tg": float(self.headers.get("X-Tg", 0.05)),
                  "narrative": self.headers.get("X-Narrative") == "1" and bool(os.environ.get("ANTHROPIC_API_KEY"))}
        job_id = uuid.uuid4().hex[:10]
        JOBS[job_id] = {"stage": "queued", "done": [], "t": {}, "t0": time.time(), "file": name, "narrative": params["narrative"]}
        threading.Thread(target=_run, args=(job_id, path, params), daemon=True).start()
        self._json({"job": job_id})


LAST_PING = 0.0
PORT = 8765
EDGE = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe"]


def _open_window(url):
    """Open the app in its own window (Edge or Chrome app mode), falling back to the default browser."""
    import subprocess
    for exe in EDGE:
        if Path(exe).exists():
            subprocess.Popen([exe, f"--app={url}", "--window-size=1440,920", "--new-window"])
            return
    webbrowser.open(url)


def load_local_key():
    """Use ANTHROPIC_API_KEY if set; otherwise read settings.local.json (git-ignored), which may hold
    {"anthropic_api_key": "..."} or {"key_file": "path/to/a/json/with/anthropic_api_key"}."""
    if os.environ.get("ANTHROPIC_API_KEY"):
        return
    local = ROOT / "settings.local.json"
    if not local.exists():
        return
    try:
        cfg = json.loads(local.read_text(encoding="utf-8"))
        key = cfg.get("anthropic_api_key")
        if not key and cfg.get("key_file"):
            key = json.loads(Path(cfg["key_file"]).read_text(encoding="utf-8")).get("anthropic_api_key")
        if key:
            os.environ["ANTHROPIC_API_KEY"] = key
    except Exception:
        pass


def desktop():
    """Desktop mode: no console, own window, stops itself about 20 seconds after the window closes."""
    import socket
    load_local_key()
    url = f"http://127.0.0.1:{PORT}/"
    with socket.socket() as s:                       # already running: just open another window
        if s.connect_ex(("127.0.0.1", PORT)) == 0:
            _open_window(url)
            return
    REPORTS.mkdir(exist_ok=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    _open_window(url)
    start = time.time()
    while True:
        time.sleep(2)
        busy = any(j["stage"] not in ("complete", "error") for j in JOBS.values())
        idle = time.time() - (LAST_PING or start)
        if not busy and ((LAST_PING and idle > 20) or (not LAST_PING and idle > 90)):
            httpd.shutdown()
            return


def serve(port=8765, open_browser=True):
    REPORTS.mkdir(exist_ok=True)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"Paper Trail is running at {url}  (press Ctrl+C to stop)")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
