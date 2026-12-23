# AI-powered workflow story: building Draft Desk with Junie

Draft Desk was built by one person with two AI coding agents. This page is the honest account of what each did, so judges can check it against the git history.

## The split
1. **First version (Claude).** The GRID data pipeline, the analysis, the local server and the web UI were written with Claude, another AI coding assistant. Every number on screen was then checked against the full dataset (1,697 games; see `METHODOLOGY.md`).
2. **Junie CLI on the developer's Mac.** Junie (JetBrains' coding agent, v26.11.4, Junie Lite on the free JetBrains AI tier) then worked in the same repository on real tasks. Both of its commits carry a `Co-authored-by: Junie <junie@jetbrains.com>` trailer.

## What Junie did
| Commit | Task (summary) | Result |
| --- | --- | --- |
| `8feaf84` | Tests for the feed reader without licensed data; a view of how a team drafts in Game 1, Game 2 and Game 3+. | Wrote `tests/test_extract.py` on a synthetic `.jsonl.zst` file created inside the test. Built the **Draft by game in the series** feature end to end: `by_game_number` in `analysis.py`, its unit tests and the new card in the web app. |
| `327968c` | A whole-project review; fix only confirmed problems. | Found and fixed two real bugs: draft actions with a missing champion were counted as a champion named "None", and the server accepted a negative `last_n`. Added a test for each (`tests/test_server.py` is new). |

Junie ran the test suite after every change and checked the staged diff before committing. The suite has 13 tests and all pass.

## What worked
- **Tests first.** Asking Junie for tests on synthetic data let it work on the GRID reader without ever needing the licensed files, which never enter the repository.
- **Feature from one sentence.** The game-number view is the clearest Fearless insight in the app (for example, Cloud9 Kia's Game 3+ phase-1 picks share no champion with their Game 1 top five), and Junie delivered it with tests in one session.
- **Review as a separate pass.** A whole-project review by a second agent caught bugs the first agent had written.

## What we would do differently
- Give Junie the data-license rule in a project guideline file from the start instead of in each task.
- Keep the `.junie` folder in the repository as a record of its guidelines.
