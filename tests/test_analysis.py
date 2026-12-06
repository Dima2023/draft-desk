"""Tests on a small synthetic series (invented teams, players and picks; no GRID data)."""
import unittest

from draftdesk import analysis as A

ORDER = ["ban"] * 6 + ["pick"] * 6 + ["ban"] * 4 + ["pick"] * 4
# Slot owner in the standard pro order (B = blue, R = red).
OWNER = "BRBRBR" "BRRBBR" "RBRB" "RBBR"


def game(series, n, date, blue, red, winner, picks_blue, picks_red, bans_blue, bans_red):
    pb, pr, bb, br = iter(picks_blue), iter(picks_red), iter(bans_blue), iter(bans_red)
    draft = []
    for i, (kind, side) in enumerate(zip(ORDER, OWNER), start=1):
        team = blue if side == "B" else red
        src = {("pick", "B"): pb, ("pick", "R"): pr, ("ban", "B"): bb, ("ban", "R"): br}[(kind, side)]
        draft.append({"seq": i, "kind": kind, "team_id": team, "champion": next(src)})
    roster = [{"team_id": blue, "player_id": f"{blue}-{k}", "player": f"P{blue}{k}", "champion": c} for k, c in enumerate(picks_blue)]
    roster += [{"team_id": red, "player_id": f"{red}-{k}", "player": f"P{red}{k}", "champion": c} for k, c in enumerate(picks_red)]
    return {"series_id": series, "event": "Test League", "stage": "S", "date": date, "game_id": f"{series}-{n}", "game_number": n,
            "patch": "1.1", "teams": {blue: {"name": "Alpha", "side": "blue"}, red: {"name": "Beta", "side": "red"}},
            "winner_team_id": winner, "draft": draft, "roster": roster}


G = [
    game("s1", 1, "2026-01-01", "A", "B", "A", list("abcde"), list("fghij"), ["X1", "X2", "X3", "X4", "X5"], ["Y1", "Y2", "Y3", "Y4", "Y5"]),
    game("s1", 2, "2026-01-01", "A", "B", "B", list("klmno"), list("pqrst"), ["X1", "Z2", "Z3", "Z4", "Z5"], ["Y1", "W2", "W3", "W4", "W5"]),
    game("s1", 3, "2026-01-01", "A", "B", "A", ["L", "u", "v", "w", "x"], list("yzABC"), ["X1", "V2", "V3", "V4", "V5"], ["Y1", "U2", "U3", "U4", "U5"]),
    game("s2", 1, "2026-02-01", "A", "B", "A", ["a", "D", "E", "F", "G"], list("HIJKM"), ["X9", "T2", "T3", "T4", "T5"], ["Y1", "S2", "S3", "S4", "S5"]),
    game("s2", 2, "2026-02-01", "A", "B", "A", ["N", "O", "Q", "R", "S"], list("TUVWX"), ["X9", "Q2", "Q3", "Q4", "Q5"], ["Y1", "R2", "R3", "R4", "R5"]),
    game("s2", 3, "2026-02-01", "A", "B", "B", ["L", "c1", "c2", "c3", "c4"], list("dfghk"), ["X1", "P2", "P3", "P4", "P5"], ["Y1", "O2", "O3", "O4", "O5"]),
]


class AnalysisTest(unittest.TestCase):
    def test_wilson(self):
        lo, hi = A.wilson(0, 0)
        self.assertEqual((lo, hi), (0.0, 0.0))
        lo, hi = A.wilson(5, 10)
        self.assertAlmostEqual(lo, 0.2366, places=3)
        self.assertAlmostEqual(hi, 0.7634, places=3)

    def test_phase1_bans_count_only_first_six_slots(self):
        r = A.scouting_report(G, A.Filters("A"))
        top = r["phase1_bans"][0]
        # Team A bans X1 in slot 1 in games s1g1, s1g2, s1g3, s2g3 = 4 of 6.
        self.assertEqual((top["champion"], top["k"], top["n"]), ("X1", 4, 6))
        # Slot 13+ bans (phase 2) must not count as phase-1.
        self.assertNotIn("X4", [x["champion"] for x in r["phase1_bans"]])

    def test_missing_champion_names_are_not_reported(self):
        g = {**G[0], "draft": [
            {"seq": 1, "kind": "ban", "team_id": "A", "champion": None},
            {"seq": 2, "kind": "ban", "team_id": "B", "champion": ""},
            {"seq": 7, "kind": "pick", "team_id": "A"},
        ]}
        r = A.scouting_report([g], A.Filters("A"))

        for key in ("phase1_bans", "all_bans", "banned_against", "phase1_picks", "first_picks_on_blue", "most_picked", "saved_for_late_games"):
            self.assertEqual(r[key], [])
        self.assertEqual(r["games"], 1)
        self.assertEqual(r["by_game_number"]["G1"]["games"], 1)
        self.assertEqual(r["by_game_number"]["G1"]["phase1_bans"], [])
        self.assertEqual(r["by_game_number"]["G1"]["phase1_picks"], [])

    def test_draft_by_game_number(self):
        r = A.scouting_report(G, A.Filters("A"))
        by_game = r["by_game_number"]

        self.assertEqual(list(by_game), ["G1", "G2", "G3+"])
        self.assertEqual([by_game[bucket]["games"] for bucket in by_game], [2, 2, 2])
        for bucket in by_game.values():
            for key in ("phase1_bans", "phase1_picks"):
                self.assertLessEqual(len(bucket[key]), 5)
                for row in bucket[key]:
                    self.assertEqual(set(row) - {"champion"}, {"k", "n", "pct", "lo", "hi"})

        g1_bans = {row["champion"]: row for row in by_game["G1"]["phase1_bans"]}
        self.assertEqual((g1_bans["X1"]["k"], g1_bans["X1"]["n"], g1_bans["X1"]["pct"]), (1, 2, 50.0))
        g1_picks = {row["champion"]: row for row in by_game["G1"]["phase1_picks"]}
        self.assertEqual((g1_picks["a"]["k"], g1_picks["a"]["n"]), (2, 2))
        g3_picks = {row["champion"]: row for row in by_game["G3+"]["phase1_picks"]}
        self.assertEqual((g3_picks["L"]["k"], g3_picks["L"]["n"]), (2, 2))

    def test_first_pick_on_blue_is_slot_7(self):
        r = A.scouting_report(G, A.Filters("A"))
        fp = {x["champion"]: x["k"] for x in r["first_picks_on_blue"]}
        self.assertEqual(fp["a"], 2)  # s1g1 and s2g1
        self.assertEqual(r["first_picks_on_blue"][0]["n"], 6)

    def test_saved_for_late_games(self):
        r = A.scouting_report(G, A.Filters("A"))
        saved = {x["champion"]: x for x in r["saved_for_late_games"]}
        self.assertIn("L", saved)  # only ever picked in game 3
        self.assertEqual(saved["L"]["late_share"], 100.0)
        self.assertEqual((r["late_game_count"], r["early_game_count"]), (2, 4))

    def test_banned_against(self):
        r = A.scouting_report(G, A.Filters("A"))
        self.assertEqual(r["banned_against"][0]["champion"], "Y1")
        self.assertEqual(r["banned_against"][0]["k"], 6)

    def test_filters(self):
        self.assertEqual(len(A.team_games(G, A.Filters("A", since="2026-02-01"))), 3)
        self.assertEqual(len(A.team_games(G, A.Filters("B", side="blue"))), 0)
        self.assertEqual(len(A.team_games(G, A.Filters("A", last_n=2))), 2)
        self.assertEqual([g["game_number"] for g in A.team_games(G, A.Filters("A", last_n=2))], [2, 3])

    def test_fearless_board_locks_used_champions(self):
        b = A.fearless_board(G, A.Filters("A"), used=["a"])
        self.assertIn("a", b["locked"])
        for p in b["players"]:
            self.assertNotIn("a", [c["champion"] for c in p["pool_left"]])
        p0 = next(p for p in b["players"] if p["player"] == "PA0")
        self.assertIn("a", p0["locked"])
        self.assertAlmostEqual(p0["comfort_lost_pct"], round(100 * 2 / 6, 1))
        self.assertNotIn("a", [s["champion"] for s in b["ban_suggestions"]])

    def test_fearless_board_only_current_roster(self):
        b = A.fearless_board(G, A.Filters("A"), used=[])
        self.assertEqual({p["player"] for p in b["players"]}, {f"PA{k}" for k in range(5)})

    def test_win_rates_use_roster_and_winner(self):
        pools = {p["player"]: p for p in A.player_pools(G, A.Filters("A"))}
        a = next(c for c in pools["PA0"]["champions"] if c["champion"] == "a")
        self.assertEqual((a["games"], a["win"]["k"]), (2, 2))


if __name__ == "__main__":
    unittest.main()
