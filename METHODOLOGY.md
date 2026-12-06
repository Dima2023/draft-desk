# Methodology

## Problem
League draft prep lives in spreadsheets. Fearless Draft makes this worse. Every game of a series removes ten champions for both teams, so the most useful question moves from "what does the opponent like?" to "what do they have **left**, and what do they fall back on?"

## Data pipeline
1. `draftdesk/extract.py` streams every `lol/events_*_grid.jsonl.zst` once. It reads only lines that contain draft events (`team-picked-character`, `team-banned-character`) and takes the game id and draft slot from `seriesStateDelta.games[].draftActions[].sequenceNumber`.
2. Games are joined with `meta/games.csv`. Only games with `finished = True` and `session_valid = True` are kept (GRID's `valid` flag), which drops abandoned or rolled-back maps.
3. Rosters come from `meta/rosters.csv` and give player-to-champion links and win/loss.
4. The index is written to `cache/drafts.json`, which git ignores. Nothing derived from the data is committed.

## Analysis
- The draft slots follow the standard pro order: 6 phase-1 bans, 6 phase-1 picks, 4 phase-2 bans, 4 phase-2 picks. Slot 7 is the blue side's first pick.
- **Rates** are counts over the team's filtered games, shown as k/n with a 95% Wilson interval. Wilson stays sensible for small n, where a plain ± error does not.
- **Saved for late games** is, for each champion, the share of the team's picks of it that came in Game 3 or later. It only counts champions picked at least twice late. It shows the fallback pool that Fearless forces out.
- The **Fearless board** looks at the team's last 40 games, or the window you set, and at the players in the team's latest game. For each player, the "comfort locked" figure is the share of their games on champions already used in this series.
- A **ban suggestion** is ranked by the player's share of games on that champion × (0.5 + lower win-rate bound / 2). A champion someone plays often and wins with reliably ranks first. A 2/2 fluke does not.

## Limits, stated in the app
- Roles are not labelled in the data, so pools are per player.
- Win rates are associations, not causes. The app does not claim that a ban changes the result.
- Patches change the meta. The patch and date filters let a coach restrict the window.
