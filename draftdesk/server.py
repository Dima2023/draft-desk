"""Draft Desk local server: serves the web app and a small JSON API over cache/drafts.json.

Usage: python -m draftdesk.server [--port 8765]
Runs only on 127.0.0.1: the data is licensed for the hackathon and must stay on this machine.
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import analysis as A

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
CACHE = ROOT / "cache" / "drafts.json"


class Store:
    def __init__(self, path: Path):
        if not path.exists():
            sys.exit("No index yet. Run: python -m draftdesk.extract --data <path to stl-hackathon-2026-grid-starter>")
        data = json.loads(path.read_text())
        self.built_at = data["built_at"]
        self.games = data["games"]
        self.teams = A.teams_index(self.games)
        self.patches = sorted({g["patch"] for g in self.games}, key=lambda p: [int(x) for x in p.split(".") if x.isdigit()])
        self.events = sorted({g["event"] for g in self.games})
        self.champions = sorted({a["champion"] for g in self.games for a in g["draft"] if a.get("champion")})


def filters_from(q: dict) -> A.Filters:
    one = lambda k: (q.get(k) or [None])[0] or None
    last_n = int(one("last_n")) if one("last_n") else None
    if last_n is not None and last_n < 0:
        raise ValueError("last_n must be non-negative")
    return A.Filters(
        team_id=one("team") or "",
        side=one("side"),
        patches=tuple(p for p in (one("patches") or "").split(",") if p),
        since=one("since"),
        until=one("until"),
        events=tuple(e for e in (one("events") or "").split("|") if e),
        last_n=last_n,
    )


class Handler(SimpleHTTPRequestHandler):
    store: Store = None  # set in main

    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(WEB), **kw)

    def log_message(self, fmt, *args):  # quiet
        pass

    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        s = self.store
        try:
            if u.path == "/api/meta":
                return self.send_json({"built_at": s.built_at, "games": len(s.games), "teams": s.teams, "patches": s.patches, "events": s.events, "champions": s.champions})
            if u.path == "/api/report":
                f = filters_from(q)
                return self.send_json({"report": A.scouting_report(s.games, f), "pools": A.player_pools(s.games, f)})
            if u.path == "/api/h2h":
                return self.send_json(A.head_to_head(s.games, q["a"][0], q["b"][0]))
            if u.path == "/api/fearless":
                f = filters_from(q)
                used = [c for c in (q.get("used") or [""])[0].split("|") if c]
                return self.send_json(A.fearless_board(s.games, f, used))
        except (KeyError, ValueError) as e:
            return self.send_json({"error": f"bad request: {e}"}, 400)
        return super().do_GET()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args(argv)
    Handler.store = Store(CACHE)
    srv = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Draft Desk: http://127.0.0.1:{args.port}/  ({len(Handler.store.games)} games indexed {Handler.store.built_at})")
    srv.serve_forever()


if __name__ == "__main__":
    main()
