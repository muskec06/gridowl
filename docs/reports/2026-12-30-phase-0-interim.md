# gridowl progress report — 2026-12-30 — phase-0 interim

## Summary
Backend, database, app shell and sign-in work together: the backend serves the
built interface and only signed-in users see it. Everything runs against
SQLite here and the migrations are also checked on PostgreSQL in CI.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 01 Backend skeleton | 1015ed2 | FastAPI app, setup and check scripts, CI |
| 02 Database layer | acc17ef | organizations, users, audit log, migrations |
| 03 Frontend skeleton | 1f3a8c2 | shell, tokens, TR/EN, basic components |
| 04 Auth and roles | (this push) | sign-in, roles, organization scoping, audit rows |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 26 backend, 36 frontend, 5 page checks; green | – | green |
| Forecast hourly MAPE on demo data (direct model) | not started | – | see docs/forecasting.md |
| Improvement over naive lag-48 | not started | – | >= 35 % |
| UI pages with screenshot check | 3 of 3 (shell, login, users) | – | all |

## New decisions
- D-016 … D-023 (docs/DECISIONS.md); most follow from the license rule.

## Risks and open points
- The interface falls back to the system font until the owner allows Inter (OFL-1.1).

## Next
- Phase 0 gate: simulators and demo data, then phase 1 step files.
- Needed from the user: the font license answer; not blocking.
