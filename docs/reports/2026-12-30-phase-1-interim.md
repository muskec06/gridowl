# gridowl progress report — 2026-12-30 — phase-1 interim

## Summary
Meter data now enters the system two ways: monthly Excel files with a preview,
and the Aril portal (simulator). Readings keep their quality and history.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 01 Master data | 45c6840 | sites, meters, plants, units, portfolio periods; standard table and forms |
| 02 Hourly readings store | 056b484 | versions, replace rules, totals by hour, day, month |
| 03 Meter Excel import | 49dae12 | drop files, preview, store; late hours recognized |
| 04 Aril connector | see STATUS | portal accounts, connection test, fetch readings |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 117 backend, 36 frontend, 12 page checks; green | 45, 36, 5 | green |
| Store one year of five meters | 0.9 s SQLite, 2.9 s PostgreSQL | – | – |
| Forecast hourly MAPE on demo data (direct model) | not started | – | see docs/forecasting.md |
| UI pages with screenshot check | all built pages | 3 of 3 | all |

## New decisions
- D-025 … D-030 (docs/DECISIONS.md).

## Risks and open points
- The Aril answer format is partly assumed → confirm with a recorded sample.
- A consumption meter really at 0 counts as late → per-meter setting if needed.

## Next
- Jobs, gap handling, meter status page (phase 1 gate), then forecasting.
- Needed from the user: Inter font license answer (D-020); not blocking.
