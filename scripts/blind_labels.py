#!/usr/bin/env python3
"""Blind goal labels: the labelling page for data/expert/blind/, with nothing but the Python that ships on a Mac.

    python3 scripts/blind_labels.py           # start the page on http://127.0.0.1:8766 and open it in the browser
    python3 scripts/blind_labels.py status    # how many of the 200 goals are labelled
    python3 scripts/blind_labels.py push      # push data/expert/blind/labels.csv to the expert-labels-blind branch

The page shows one goal at a time (the goal text only: no theorem name, no statement, no tactic, no judge
label). Every answer is written at once to data/expert/blind/labels.csv, so you can stop with Ctrl-C at any
time and start again later: the page opens at the first goal without a label. Nothing leaves this machine
until you run `push`; the page makes no network calls and uses no API key.

No packages are needed: only the Python 3 standard library. See docs/blind_labels_guide.md for every step.
"""
from __future__ import annotations

import csv
import errno
import http.server
import importlib.util
import json
import os
import socketserver
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "expert" / "blind"
ITEMS = DIR / "items.json"
LABELS = DIR / "labels.csv"
PAGE = ROOT / "src" / "markov_lean" / "assets" / "expert_labeller.html"
BRANCH = "expert-labels-blind"
FIELDS = ["item", "proof_id", "step", "msc", "unsure", "skip", "note", "seconds", "labelled_at"]
FIRST_PORT = 8766


def _msc():
    """src/markov_lean/msc.py loaded by path (it needs only the standard library)."""
    spec = importlib.util.spec_from_file_location("msc", ROOT / "src" / "markov_lean" / "msc.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def read_labels(path: Path = LABELS) -> dict[str, dict]:
    if not path.exists():
        return {}
    with open(path, newline="") as f:
        return {r["item"]: r for r in csv.DictReader(f)}


def write_labels(rows: dict[str, dict], order: list[str], path: Path = LABELS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".labels-", suffix=".csv")
    with os.fdopen(fd, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for it in order:
            if it in rows:
                w.writerow(rows[it])
    os.replace(tmp, path)


def clean_row(d: dict, items: dict[str, dict], msc) -> dict:
    it = str(d.get("item", ""))
    if it not in items:
        raise ValueError(f"unknown item {it!r}")
    skip = bool(d.get("skip"))
    code = None if skip else msc.normalize(d.get("msc"))
    if not skip and code is None:
        raise ValueError(f"not an MSC 2020 top-level code: {d.get('msc')!r}")
    return {"item": it, "proof_id": items[it]["proof_id"], "step": items[it]["step"], "msc": code or "",
            "unsure": int(bool(d.get("unsure"))), "skip": int(skip), "note": str(d.get("note", ""))[:500],
            "seconds": round(float(d.get("seconds") or 0), 1), "labelled_at": time.strftime("%Y-%m-%dT%H:%M:%S")}


def make_handler(data: dict, msc):
    items = {it["item"]: it for it in data["items"]}
    order = [it["item"] for it in data["items"]]
    lock = threading.Lock()
    codes = [{"code": c, "title": t, "short": msc.MSC2020_SHORT[c], "common": c in msc.LEAN_COMMON}
             for c, t in msc.MSC2020_TOP.items()]
    page = PAGE.read_bytes()

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, page, "text/html; charset=utf-8")
            elif self.path == "/api/items":
                self._json({"items": data["items"], "codes": codes, "mode": data.get("mode", "blind"),
                            "labels_file": "data/expert/blind/labels.csv"})
            elif self.path == "/api/labels":
                with lock:
                    self._json(read_labels())
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/label":
                return self._send(404, b"not found", "text/plain")
            if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
                return self._send(403, b"other origin", "text/plain")
            try:
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                with lock:
                    rows = read_labels()
                    if d.get("clear"):
                        rows.pop(str(d.get("item")), None)
                    else:
                        row = clean_row(d, items, msc)
                        rows[row["item"]] = row
                    write_labels(rows, order)
                    n = len(rows)
                self._json({"ok": True, "labelled": n, "total": len(order)})
            except (ValueError, json.JSONDecodeError) as e:
                self._json({"ok": False, "error": str(e)}, 400)

    return Handler


def status() -> str:
    total = len(json.loads(ITEMS.read_text())["items"])
    rows = read_labels()
    sk = sum(int(r.get("skip") or 0) for r in rows.values())
    un = sum(int(r.get("unsure") or 0) for r in rows.values())
    done = "  All done: run `python3 scripts/blind_labels.py push`." if len(rows) >= total else ""
    return f"{len(rows)} of {total} goals labelled ({sk} can't tell, {un} unsure).{done}"


def serve(port: int | None = None, open_browser: bool = True) -> None:
    if not ITEMS.exists():
        sys.exit(f"Cannot find {ITEMS.relative_to(ROOT)}. Are you in the folder you cloned (see the guide, step 2)?")
    data = json.loads(ITEMS.read_text())
    handler = make_handler(data, _msc())
    socketserver.TCPServer.allow_reuse_address = True
    ports = [port] if port else list(range(FIRST_PORT, FIRST_PORT + 10))
    httpd = None
    for p in ports:
        try:
            httpd = socketserver.ThreadingTCPServer(("127.0.0.1", p), handler)
            port = p
            break
        except OSError as e:
            if e.errno != errno.EADDRINUSE:
                raise
            print(f"Port {p} is busy, trying the next one.")
    if httpd is None:
        sys.exit("No free port between 8766 and 8775. Close other labelling windows and try again.")
    url = f"http://127.0.0.1:{port}/"
    print(f"Labelling page: {url}")
    print(status())
    print("Leave this Terminal window open while you label. Press Ctrl-C here to stop; every answer is already saved.")
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        with httpd:
            httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. " + status())


def push() -> int:
    print(status())
    if not LABELS.exists():
        print("No labels yet, so nothing to push.")
        return 1
    return subprocess.call(["bash", str(ROOT / "scripts" / "push_branch.sh"), BRANCH, "data/expert/blind/labels.csv"],
                           cwd=ROOT)


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "label"
    if cmd in ("label", "serve"):
        port = int(argv[1]) if len(argv) > 1 else None
        serve(port)
    elif cmd == "status":
        print(status())
    elif cmd == "push":
        return push()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
