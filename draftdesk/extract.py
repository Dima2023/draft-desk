"""Build the local draft index from the GRID data starter (League of Legends).

Reads every lol/events_*_grid.jsonl.zst once, keeps only draft events
(team-picked-character, team-banned-character), and joins them with meta/games.csv
so only games that were actually played in a valid session are kept.

The index is written to cache/drafts.json. It is derived from licensed data:
never commit it (cache/ is in .gitignore).

Usage: python -m draftdesk.extract [--data ../stl-hackathon-2026-grid-starter]
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import zstandard

DRAFT_TYPES = ("team-picked-character", "team-banned-character")
CACHE = Path(__file__).resolve().parent.parent / "cache"


def data_dir(arg: str | None) -> Path:
    path = Path(arg or os.environ.get("STL_DATA_DIR", "../stl-hackathon-2026-grid-starter")).expanduser().resolve()
    if not (path / "lol" / "series.csv").exists():
        sys.exit(f"GRID data not found at {path}. Clone github.com/cloud9esports/stl-hackathon-2026-grid-starter next to this project, or pass --data / set STL_DATA_DIR.")
    return path


def read_feed(path: str) -> list[dict]:
    """Return the draft actions of one series feed, in feed order."""
    actions = []
    with zstandard.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if '-character"' not in line:  # cheap filter: skip json parsing of non-draft lines
                continue
            env = json.loads(line)
            for ev in env.get("events", []):
                if ev.get("type") not in DRAFT_TYPES:
                    continue
                games = (ev.get("seriesStateDelta") or {}).get("games") or []
                game_id = games[0]["id"] if games else None
                seq = None
                for g in games:
                    for da in g.get("draftActions") or []:
                        seq = da.get("sequenceNumber", seq)
                target = ev.get("target") or {}
                actor = ev.get("actor") or {}
                name = (target.get("stateDelta") or {}).get("name") or (target.get("state") or {}).get("name")
                actions.append({
                    "game_id": game_id,
                    "seq": seq,
                    "kind": "ban" if ev["type"].endswith("banned-character") else "pick",
                    "team_id": str(actor.get("id")),
                    "side": (actor.get("state") or {}).get("side"),
                    "champion_id": target.get("id"),
                    "champion": name,
                    "at": env.get("occurredAt"),
                })
    return actions


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data")
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    args = ap.parse_args(argv)
    root = data_dir(args.data)

    series = {r["series_id"]: r for r in csv.DictReader(open(root / "lol" / "series.csv", encoding="utf-8"))}
    games = {}
    for r in csv.DictReader(open(root / "meta" / "games.csv", encoding="utf-8")):
        if r["title"] != "lol" or r["session_valid"] != "True" or r["finished"] != "True":
            continue
        games[r["game_id"]] = r
    rosters = {}
    for r in csv.DictReader(open(root / "meta" / "rosters.csv", encoding="utf-8")):
        if r["title"] != "lol":
            continue
        rosters.setdefault(r["game_id"], []).append({"team_id": r["team_id"], "player_id": r["player_id"], "player": r["player_name"], "champion": r["character_name"]})

    t0 = time.time()
    files = [(sid, str(root / s["file"])) for sid, s in series.items()]
    out_games = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        for (sid, _), actions in zip(files, pool.map(read_feed, [f for _, f in files], chunksize=4)):
            by_game: dict[str, list] = {}
            for a in actions:
                by_game.setdefault(a["game_id"], []).append(a)
            for gid, acts in by_game.items():
                g = games.get(gid)
                if not g:  # rolled back, invalid or unfinished
                    continue
                # Keep one action per draft slot, in slot order (a slot may be re-sent).
                slots = {}
                for a in acts:
                    if a["seq"] is not None:
                        slots[a["seq"]] = a
                ordered = [slots[k] for k in sorted(slots)]
                out_games.append({
                    "series_id": sid,
                    "event": series[sid]["event"],
                    "stage": series[sid]["stage"],
                    "date": g["started_at"][:10],
                    "game_id": gid,
                    "game_number": int(g["game_number"]),
                    "patch": g["patch"],
                    "teams": {
                        g["team1_id"]: {"name": g["team1_name"], "side": g["team1_side"]},
                        g["team2_id"]: {"name": g["team2_name"], "side": g["team2_side"]},
                    },
                    "winner_team_id": g["winner_team_id"],
                    "draft": [{k: a[k] for k in ("seq", "kind", "team_id", "champion")} for a in ordered],
                    "roster": rosters.get(gid, []),
                })
    out_games.sort(key=lambda x: (x["date"], x["series_id"], x["game_number"]))
    CACHE.mkdir(exist_ok=True)
    (CACHE / "drafts.json").write_text(json.dumps({"built_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "games": out_games}))
    full = sum(1 for g in out_games if len(g["draft"]) == 20)
    print(f"{len(out_games)} games from {len(files)} series in {time.time()-t0:.0f}s; {full} with all 20 draft actions -> {CACHE/'drafts.json'}")


if __name__ == "__main__":
    main()
