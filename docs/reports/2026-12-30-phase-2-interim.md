# gridowl progress report — 2026-12-30 — phase 2 interim

## Summary
The inputs of the forecast (weather, holidays, features) and the training of its models are in
place. On generated data the model beats the same hour two days earlier by a wide margin; the
backtest over many issue days (step 05) still has to confirm it.

## Finished steps (this period)
| Step | Commit | One sentence |
| --- | --- | --- |
| 01-weather | 6ed78e4 | Forecast issues and archive are kept per site; "known at T" query |
| 02-holidays | 8511909 | Day types with a built-in calendar and changes per organization |
| 03-features | d6c36a2 | One feature function for training, backtest and issue, with leak tests |
| 04-training | 527ee01 | Three LightGBM members, model registry, monthly job |

## Measurements
| Metric | Value | Previous | Target |
| --- | --- | --- | --- |
| Test count / state | 185 backend, 16 page checks / green | 146 / 14 | green |
| Hourly MAPE on demo data, last 28 days unseen (May 2026) | 2.3 % | – | step 05 |
| Same hour two days earlier, same days | 8.2 % | – | – |
| Bias, same days | −2.1 % | – | step 05 (bias correction) |
| Training time, three years of hours | 12.5 s | – | – |

One window with archive weather instead of forecasts: not comparable with docs/forecasting.md.

## New decisions
- D-034 calendar in code, changes per organization; D-035 anchor day of the features
- D-036 SciPy accepted with the LGPL library in its wheel (owner); D-037 when a model is activated

## Risks and open points
- Training uses archive weather for the past, the forecast uses forecasts → step 05 measures it
- Religious holidays after 2027 are not built in → the owner adds them when published
- Open-Meteo's free service is not for commercial use → the owner decides before real weather

## Next
- 05 backtest, 06 daily run, 07 forecast page and gate
- Needed from the user: nothing for phase 2
