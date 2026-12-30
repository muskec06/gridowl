# gridowl progress report — 2026-12-30 — phase 2 phase end

## Summary
Every morning there is a forecast for the next three days with its model, its inputs' hash and its
error history. On generated data it makes 65 % less error than the simple method. The owner's own
data has not been tested yet; that decides whether the gate of docs/forecasting.md is met.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 05-backtest | 8db902f | Replay with what was known at each issue time; CI gate |
| 06-daily-run | 312578a | Runs at 07:30 and 10:30, fallback with its reason, API |
| 07-forecast-page-gate | see STATUS | Forecast page, errors by day and hour, models, backtest |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 193 backend, 43 frontend, 18 page checks / green | 185 / 16 pages | green |
| Hourly MAPE on demo data (15 Mar–31 May 2026, D+1) | 2.57 % | 2.3 % (one window) | – |
| Same hour, last known day | 7.30 % | 8.2 % | – |
| Improvement over the last known day | 65 % | – | >= 35 % |
| Bias | −0.6 % (without correction −1.2 %) | −2.1 % | ±0.5 % on the owner's data |
| First day of a religious holiday | 21 % | – | – |
| UI pages with screenshot check | all built pages | all | all |

## New decisions
- D-038 backtest and bias correction, D-039 daily runs and fallback, D-040 errors on the page

## Risks and open points
- Little history gives little gain: with 3 months 20 %, with 5 months 8 % on two weeks → train the
  owner's model on all years that exist
- First holiday days stay weak: few examples → look at them by hand in the offer (phase 3)
- Open-Meteo's free service is not for commercial use → the owner decides before real weather

## Next
- Phase 3: 01 offer model, 02 offer grid, 03 export files
- Needed from the user: years of consumption in data/private for the real backtest; empty templates
  of the hourly offer and KGÜP upload before 03
