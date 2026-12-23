# JetBrains tools used

**Junie CLI** (JetBrains' coding agent, v26.11.4, Junie Lite on the JetBrains AI free tier), run in the project folder on macOS. Each Junie commit carries a `Co-authored-by: Junie` trailer.

| Commit | What Junie did |
| --- | --- |
| `8feaf84` | Wrote `tests/test_extract.py`. It tests the GRID feed reader on a synthetic `.jsonl.zst` file created in the test, so no licensed data is touched. Junie also built the **"Draft by game in the series"** feature end to end: `by_game_number` in `analysis.py` (phase-1 bans and picks for G1, G2 and G3+, each with k/n and a 95% range), unit tests for it, and the new card in the web app. |
| `327968c` | Ran a project-wide **Junie code review** and fixed what it confirmed: draft actions with a missing champion name were counted as a champion called "None", and a negative `last_n` was accepted by the server. Junie added a unit test for each fix (`tests/test_server.py` is new). |

Junie ran the test suite after every change (13 tests pass at `327968c`) and checked the staged diff before each commit.

**Other tools.** The first version (data pipeline, analysis, server and UI) was written with another AI coding assistant, Claude. Every number was then checked against the full dataset. The methodology is in [METHODOLOGY.md](METHODOLOGY.md).
