# Draft Desk — Fearless draft prep for League of Legends coaches

**Category 2 (LoL): Macro Scouting & Draft Management System** — Cloud9 x JetBrains: Sky's The Limit Hackathon 2026.

Before a series, a coaching staff wants three answers fast:
1. **What does this opponent ban and pick first, and how sure are we?**
2. **What do they hold back for Game 3–5, once Fearless rules have burned their best picks?**
3. **During the series: what does each opponent player still have, and which ban hurts them most now?**

Draft Desk answers all three from official GRID data. It runs on your machine, and every number shows its sample size and a 95% range, so nobody over-reads 3/3.

## Views

- **Scout opponent.** Shows phase-1 bans, first pick on blue (slot B1), phase-1 picks with their results, bans opponents use against the team, champions saved for late games, and player pools with win rates. You can filter by side, date, patch or the last N games.
- **Fearless series.** Enter picks as the series goes. Draft Desk locks used champions for both teams and shows each opponent player's remaining pool. It also shows a "comfort locked" meter: the share of their recent games on champions that are now gone. Ban suggestions rank still-available champions by the share of a player's recent games, weighted by the lower end of the win-rate range. The series is saved in the browser and can be exported to CSV.
- **Self-scout.** The same report for Cloud9 Kia, to find what opponents can predict about us.

## Run it

You need Python 3.10+ and the GRID data starter cloned **next to** this project. The data is licensed for the hackathon and is never copied into this repository.

```sh
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter.git
git clone <this repo> draft-desk && cd draft-desk
pip install -r requirements.txt
python -m draftdesk.extract --data ../stl-hackathon-2026-grid-starter   # about 10 s, writes cache/drafts.json
python -m draftdesk.server                                              # http://127.0.0.1:8765/
python -m unittest discover -s tests -t .                               # tests on synthetic data
```

## Data and checks

- The index has **1,697** games from **745** series (LCK, LEC, LCS, LTA, 2025–2026). Only games that were played to the end in a valid session (`meta/games.csv`) are kept, so rolled-back maps are dropped.
- 1,680 games have all 20 draft actions. 17 have 18–19, where a team did not ban, and those are kept as they are.
- Picks from the feed match the rosters in `meta/rosters.csv` for 1,682 of the 1,697 games.
- Fearless rules show in the data itself: no series in the index repeats a pick between games. The board uses hard Fearless, so used champions are locked for both teams.

See [METHODOLOGY.md](METHODOLOGY.md).

## License

Code: MIT. Data: GRID / Riot Games / Cloud9, used under the hackathon data license; not included here. Not endorsed by Riot Games.
