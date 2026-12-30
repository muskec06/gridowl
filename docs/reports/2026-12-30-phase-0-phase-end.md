# gridowl progress report — 2026-12-30 — phase-0 phase end

## Summary
The foundation stands: a signed-in user sees the app shell, the database and
its migrations work on SQLite and PostgreSQL, and simulators with generated
data replace every real system. The next phase stores and shows meter data.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 05 Simulators and demo data | see STATUS | weather, five meters, two plants, Aril portal, Excel files, demo.sh |

Steps 01–04: docs/reports/2026-12-30-phase-0-interim.md.

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 45 backend, 36 frontend, 5 page checks; green | 26, 36, 5 | green |
| Forecast hourly MAPE on demo data (direct model) | not started | – | see docs/forecasting.md |
| Improvement over naive lag-48 | not started | – | >= 35 % |
| UI pages with screenshot check | 3 of 3 | 3 of 3 | all |

## New decisions
- D-024: demo series depend only on seed and hour; simulator clocks are injected.

## Risks and open points
- The Aril guide leaves the row format open (time format, `St` values, units);
  the simulator assumes them → confirm with a recorded sample from the owner.

## Next
- Phase 1: master data, readings store, Excel import, Aril connector.
- Needed from the user: Inter font license answer (D-020); not blocking.
