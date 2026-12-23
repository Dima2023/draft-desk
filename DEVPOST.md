# Devpost submission draft — Draft Desk

**Category:** 2 (LoL): Macro Scouting & Draft Management System
**Code:** https://github.com/Dima2023/draft-desk (MIT). It runs locally against the official GRID starter repository, because the data license does not allow hosting the data.

## Inspiration
Fearless Draft changed draft prep. Every game of a series takes ten champions away from both teams. So the useful question is no longer "what does the opponent like?" but "what do they have **left**, and what do they fall back on in Game 3, 4 and 5?" Coaches still answer that in spreadsheets during the break between games.

## What it does
- **Scout opponent.** Shows phase-1 bans, the first pick on blue, phase-1 picks with their results, what opponents ban against them, the champions they **save for late games**, and player pools with win rates. You can filter by side, date, patch or the last N games.
- **Draft by game in the series.** Shows how the same team drafts in G1, G2 and G3+. Cloud9 Kia's own data shows the shift: Varus is a phase-1 ban in 23 of 53 Game 1s. In Game 3+, their top five phase-1 picks share no champion with Game 1, and only Pantheon stays among the top five bans.
- **Fearless series board.** You enter picks as the series goes. Used champions lock for both teams. Each opponent player gets a "comfort locked" meter: the share of their recent games on champions that are now gone. Ban suggestions rank the still-available champions that make up the most of a player's recent games, weighted by a cautious win rate. The series is saved in the browser and exports to CSV.
- **Self-scout.** The same report for Cloud9 Kia, to see what opponents can predict about us.
- **Evidence everywhere.** Every rate is shown as k/n with a 95% Wilson range, so nobody over-reads a 3/3.

## How we built it
- A Python pipeline streams all 745 LoL series feeds. It keeps only `team-picked-character` and `team-banned-character` events and places each one by its draft slot. Games are joined with `meta/games.csv` (finished and valid only, so rolled-back maps drop out) and with `meta/rosters.csv` for players and results.
- The index covers 1,697 games. 1,680 have all 20 draft actions. For 1,682, the picks match the rosters exactly.
- The data itself confirms Fearless Draft: no series in the index repeats a pick across games.
- The app is a small standard-library Python server plus a vanilla JS front end. It runs on 127.0.0.1 and uploads nothing.

## JetBrains tools
**Junie CLI** worked in the repository and made two commits with a `Co-authored-by: Junie` trailer:
- tests for the feed reader on a synthetic `.jsonl.zst` file;
- the whole "Draft by game in the series" feature;
- a project-wide Junie code review with two confirmed fixes, each with a test.

Details are in `JETBRAINS.md`.

## Challenges
- **Draft order.** Pick and ban order comes from `draftActions[].sequenceNumber` in partial state deltas. We checked it against the standard pro order: 1,679 of the 1,680 complete drafts follow it exactly.
- **Small samples.** A champion picked twice and won twice looks like a 100% pick. The Wilson lower bound keeps such cases from topping the ban list.
- **The data license.** The derived index lives in an ignored `cache/` folder. The repository has only code, and its tests use synthetic data.

## What's next
- Infer roles from champion and position, to show pools per role.
- Add a patch-weighted window.
- Show a live draft overlay during the series.
