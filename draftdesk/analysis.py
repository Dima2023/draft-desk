"""Draft analysis on the local index (cache/drafts.json). Pure functions, no I/O.

Every number comes with its sample size, so a coach can see how strong a pattern is.
Rates use the Wilson score interval (95%) so small samples are not over-read.
"""
from __future__ import annotations

import math
from collections import Counter, defaultdict
from dataclasses import dataclass

# Standard pro draft order: B1 R1 B2 R2 B3 R3 bans, B R R B B R picks,
# R B R B bans, R B B R picks. Slots 1-6 are phase-1 bans, 7-12 phase-1 picks,
# 13-16 phase-2 bans, 17-20 phase-2 picks.
PHASE = {**{i: "ban1" for i in range(1, 7)}, **{i: "pick1" for i in range(7, 13)},
         **{i: "ban2" for i in range(13, 17)}, **{i: "pick2" for i in range(17, 21)}}
FIRST_PICK_SLOT = 7


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """95% Wilson score interval for k successes out of n."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (max(0.0, (c - m) / d), min(1.0, (c + m) / d))


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "pct": round(100 * k / n, 1) if n else 0.0, "lo": round(100 * lo, 1), "hi": round(100 * hi, 1)}


@dataclass
class Filters:
    team_id: str
    side: str | None = None           # "blue" | "red" | None
    patches: tuple[str, ...] = ()     # empty = all
    since: str | None = None          # "YYYY-MM-DD"
    until: str | None = None
    events: tuple[str, ...] = ()
    last_n: int | None = None         # only the team's most recent N games


def team_games(games: list[dict], f: Filters) -> list[dict]:
    out = []
    for g in games:
        t = g["teams"].get(f.team_id)
        if not t:
            continue
        if f.side and t["side"] != f.side:
            continue
        if f.patches and g["patch"] not in f.patches:
            continue
        if f.since and g["date"] < f.since:
            continue
        if f.until and g["date"] > f.until:
            continue
        if f.events and g["event"] not in f.events:
            continue
        out.append(g)
    if f.last_n:
        out = sorted(out, key=lambda g: (g["date"], g["series_id"], g["game_number"]))[-f.last_n:]
    return out


def current_roster(games: list[dict], team_id: str) -> set[str]:
    """Player ids in the team's most recent game."""
    gs = [g for g in games if team_id in g["teams"]]
    if not gs:
        return set()
    last = max(gs, key=lambda g: (g["date"], g["series_id"], g["game_number"]))
    return {r["player_id"] for r in last["roster"] if r["team_id"] == team_id}


def opponent_of(g: dict, team_id: str) -> str:
    return next(t for t in g["teams"] if t != team_id)


def scouting_report(games: list[dict], f: Filters, top: int = 10) -> dict:
    """What a team bans, picks first, and saves for later games of a Fearless series."""
    gs = team_games(games, f)
    n = len(gs)
    tid = f.team_id
    bans1, bans_all, banned_against, picks1, first_picks, picks_all = Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    wins_with = Counter()
    blue_games = sum(1 for g in gs if g["teams"][tid]["side"] == "blue")
    early, late = Counter(), Counter()  # picks in games 1-2 vs 3+
    n_early = n_late = 0
    by_game_number = {
        bucket: {"games": 0, "phase1_bans": Counter(), "phase1_picks": Counter()}
        for bucket in ("G1", "G2", "G3+")
    }
    for g in gs:
        won = g["winner_team_id"] == tid
        late_game = g["game_number"] >= 3
        bucket = "G3+" if late_game else f"G{g['game_number']}"
        by_game_number[bucket]["games"] += 1
        if late_game:
            n_late += 1
        else:
            n_early += 1
        for a in g["draft"]:
            champion = a.get("champion")
            if not champion:
                continue
            ours = a["team_id"] == tid
            if a["kind"] == "ban":
                if ours:
                    bans_all[champion] += 1
                    if PHASE.get(a["seq"]) == "ban1":
                        bans1[champion] += 1
                        by_game_number[bucket]["phase1_bans"][champion] += 1
                else:
                    banned_against[champion] += 1
            elif ours:
                picks_all[champion] += 1
                if won:
                    wins_with[champion] += 1
                if PHASE.get(a["seq"]) == "pick1":
                    picks1[champion] += 1
                    by_game_number[bucket]["phase1_picks"][champion] += 1
                if a["seq"] == FIRST_PICK_SLOT:
                    first_picks[champion] += 1
                (late if late_game else early)[champion] += 1

    def table(counter: Counter, denom: int, extra=None, limit: int | None = None) -> list[dict]:
        rows = []
        for champ, k in counter.most_common(top if limit is None else limit):
            row = {"champion": champ, **rate(k, denom)}
            if extra:
                row.update(extra(champ))
            rows.append(row)
        return rows

    saved = []
    for champ, k_late in late.items():
        k_early = early.get(champ, 0)
        if k_late >= 2:
            saved.append({
                "champion": champ,
                "late_games": rate(k_late, n_late),
                "early_games": rate(k_early, n_early),
                "late_share": round(100 * k_late / (k_late + k_early), 1),
            })
    saved.sort(key=lambda r: (-r["late_share"], -r["late_games"]["k"]))

    for data in by_game_number.values():
        data["phase1_bans"] = table(data["phase1_bans"], data["games"], limit=5)
        data["phase1_picks"] = table(data["phase1_picks"], data["games"], limit=5)

    return {
        "games": n,
        "blue_games": blue_games,
        "wins": sum(1 for g in gs if g["winner_team_id"] == tid),
        "phase1_bans": table(bans1, n),
        "by_game_number": by_game_number,
        "all_bans": table(bans_all, n),
        "banned_against": table(banned_against, n),
        "phase1_picks": table(picks1, n, lambda c: {"won": wins_with[c], "picked": picks_all[c]}),
        "first_picks_on_blue": table(first_picks, blue_games),
        "most_picked": table(picks_all, n, lambda c: {"win": rate(wins_with[c], picks_all[c])}),
        "saved_for_late_games": saved[:top],
        "late_game_count": n_late,
        "early_game_count": n_early,
    }


def player_pools(games: list[dict], f: Filters, min_games: int = 1) -> list[dict]:
    """Champion pool per player of the team, from rosters, with win rate."""
    gs = team_games(games, f)
    pools: dict[str, dict] = defaultdict(lambda: {"name": "", "games": 0, "champs": Counter(), "wins": Counter()})
    for g in gs:
        won = g["winner_team_id"] == f.team_id
        for r in g["roster"]:
            if r["team_id"] != f.team_id or not r["champion"]:
                continue
            p = pools[r["player_id"]]
            p["name"] = r["player"].strip()
            p["games"] += 1
            p["champs"][r["champion"]] += 1
            if won:
                p["wins"][r["champion"]] += 1
    out = []
    for pid, p in pools.items():
        if p["games"] < min_games:
            continue
        out.append({
            "player_id": pid,
            "player": p["name"],
            "games": p["games"],
            "champions": [{"champion": c, "games": k, "win": rate(p["wins"][c], k)} for c, k in p["champs"].most_common()],
        })
    out.sort(key=lambda x: -x["games"])
    return out


def fearless_board(games: list[dict], f: Filters, used: list[str], top: int = 5, recent: int = 40) -> dict:
    """For a live Fearless series: what each opponent player still has, and which bans hurt most.

    used: champions already picked in earlier games of this series (by either team);
    under Fearless rules nobody can pick them again in this series.
    """
    locked = set(used)
    roster = current_roster(games, f.team_id)
    recent_f = Filters(**{**f.__dict__, "last_n": f.last_n or recent})
    pools = [p for p in player_pools(games, recent_f) if p["player_id"] in roster]
    players = []
    threats = []
    for p in pools:
        total = p["games"]
        available = [c for c in p["champions"] if c["champion"] not in locked]
        lost = [c for c in p["champions"] if c["champion"] in locked]
        lost_games = sum(c["games"] for c in lost)
        players.append({
            "player": p["player"],
            "games": total,
            "pool_left": available[:top],
            "locked": [c["champion"] for c in lost],
            "comfort_lost_pct": round(100 * lost_games / total, 1) if total else 0.0,
        })
        for c in available[:3]:
            # Threat: how much of this player's play this champion represents, weighted
            # by a cautious (lower-bound) win rate so one lucky game does not dominate.
            share = c["games"] / total if total else 0
            threats.append({"champion": c["champion"], "player": p["player"], "player_games": total, "player_games_share": round(100 * share, 1),
                            "games": c["games"], "win": c["win"], "score": round(share * (0.5 + c["win"]["lo"] / 200), 4)})
    best = {}
    for t in sorted(threats, key=lambda t: -t["score"]):
        best.setdefault(t["champion"], t)
    return {"locked": sorted(locked), "players": players, "ban_suggestions": list(best.values())[:top],
            "window_games": len(team_games(games, recent_f))}


def teams_index(games: list[dict]) -> list[dict]:
    seen: dict[str, dict] = {}
    for g in games:
        for tid, t in g["teams"].items():
            s = seen.setdefault(tid, {"team_id": tid, "name": t["name"], "games": 0, "last": ""})
            s["games"] += 1
            s["name"] = t["name"]
            s["last"] = max(s["last"], g["date"])
    return sorted(seen.values(), key=lambda x: x["name"].lower())


def head_to_head(games: list[dict], a: str, b: str) -> dict:
    gs = [g for g in games if a in g["teams"] and b in g["teams"]]
    return {"games": len(gs), "a_wins": sum(1 for g in gs if g["winner_team_id"] == a),
            "series": sorted({g["series_id"] for g in gs}), "last": max((g["date"] for g in gs), default="")}
