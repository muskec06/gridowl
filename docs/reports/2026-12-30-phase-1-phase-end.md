# gridowl progress report — 2026-12-30 — phase-1 phase end

## Summary
Meter data is complete end to end on the simulators: import or portal fetch on
a schedule, late hours filled and marked, replaced when the reading arrives,
and one page that shows what is missing. Forecasting starts next.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 05 Jobs | 6b3a12a | schedule, run history with log, run now, backfill |
| 06 Gap handling | 8095334 | fills from the last real day, late meters, readings chart and table |
| 07 Meter status page (gate) | see STATUS | portfolio totals with a badge, map of arrived readings, demo with three months |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 146 backend, 41 frontend, 14 page checks; green | 117, 36, 12 | green |
| Demo start data | 15,208 meter hours imported or fetched | – | – |
| Forecast hourly MAPE on demo data (direct model) | not started | – | see docs/forecasting.md |
| UI pages with screenshot check | all built pages | all | all |

## New decisions
- D-031 (schedules and run queue), D-032 (when a meter is late, what stands in).

## Risks and open points
- The Aril answer format is partly assumed → confirm with a recorded sample.
- Open-Meteo's free service excludes commercial use → owner decides on a plan
  or another source before real weather is switched on.
- Meters fed by monthly files count as late between imports → arrival time per meter.

## Next
- Phase 2: weather, holiday calendar, features, training, backtest.
- Needed from the user: Open-Meteo plan, Inter font license answer (D-020); not blocking.
