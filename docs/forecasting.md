# Consumption forecasting plan

Grep the section you need.

## Task

Forecast the supplier portfolio's hourly consumption for delivery day D,
issued on the morning of D-1 with meter data up to about D-1 06:00
(horizon 18–41 hours). The forecast becomes the day-ahead purchase offer in
lots (0.1 MWh) and the consumption schedule (KGÜP). Earlier versions for D
may be issued on D-2, D-3 with the same code and a longer horizon.

## Measured baseline (owner's private data, 2026-12-30)

Data: hourly portfolio consumption 2023-01-01 … 2026-12-28 (about 35 000
hours, mean 6–7 MWh/h, daily mean 161 MWh) and Open-Meteo weather for the
district. Test: all of 2026, one forecast per day issued as described above.
The data is not in the repo; scripts are in research/forecast/.

| Method | Hourly MAPE | Daily energy error | Bias |
| --- | --- | --- | --- |
| Same hour two days before (naive lag-48) | 8.5 % | 7.4 % | 0.0 % |
| A. Existing approach re-created: model trained to mid-2025, recursive, weather as stored | 5.5 % | 4.6 % | −1.6 % |
| B. A + weather forecast refreshed daily | 5.0 % | 3.8 % | −1.5 % |
| C. B + monthly retraining + complete holiday calendar | 4.5 % | 3.2 % | −0.8 % |
| D. Direct model, same four weather variables | 4.6 % | 3.4 % | −1.7 % |
| E. Direct model + radiation, cloud, dew point, temperature aggregates | 4.4 % | 3.2 % | −1.7 % |
| H. Mean of three direct models (L1, ratio target, L2) | 4.2 % | 3.1 % | −1.7 % |
| H + correction by the last 7 days' actual/forecast ratio | 4.0 % | — | 0.0 % |
| E with actual weather (perfect weather forecast) | 4.3 % | 3.0 % | −1.3 % |

Mean absolute deviation falls from 9.0 to 6.6 MWh/day. Days with mean
hourly error under 5 %: 55 % → 78 %.

Caveats: row A re-creates the approach, it is not the owner's scripts run
as they are. The weather "forecast" in the test is Open-Meteo's historical
forecast archive, which is somewhat better than a real day-ahead forecast.

## Findings that shape the design

1. Weather storage was the largest single error source. The old script
   wrote new weather only into empty rows, so each hour kept the first
   forecast ever fetched for it (5–6 days ahead) and was never replaced by a
   newer forecast or by the actual value: 1.3 °C mean temperature error.
   → Store forecast and archive as separate series; always use the latest
   forecast for the future and the archive for the past.
2. No time shift in the weather data (daily maximum at 14–15 local).
3. Weather forecast quality is not the limit: perfect weather gains 0.1 pt.
4. The model was stale (trained once, consumption grew 4.5 % in a year) and
   under-forecast by 1.5–2 %. → Monthly retraining, bias correction.
5. Recursive forecasting carries each hour's error forward. → Direct model
   that uses only data known at issue time.
6. Consumption depends on temperature in a U shape (heating and cooling):
   about 7.8 MWh/h below 5 °C, 5.3 at 15–20 °C, 8.0 above 30 °C.
7. Worst days are of two kinds: first day of a religious holiday and New
   Year (17–24 % error) and days with data problems (20–33 %).
   → Holiday day types; quality flags on meter data.
8. One or two of the five meters sometimes report late. The owner's rule:
   fill the missing hours from the previous day's same hour so the forecast
   is not disturbed, and replace when the real data arrives.

## Design

- **Inputs at issue time T:** readings up to T (with quality flags), latest
  weather forecast for the target hours, weather archive for the past,
  calendar and holiday type.
- **Features (direct):** hour, day of week, day-of-year sin/cos; holiday
  flag, previous/next day holiday, holiday type; temperature, apparent
  temperature, humidity, wind, shortwave radiation, cloud cover, dew point;
  temperature 24 h and 72 h rolling means, day max/min, heating and cooling
  degrees, temperature change vs 48 h and 168 h before; consumption lags
  48, 72, 168, 336 h; mean/max/min of the same hour over the last 7 known
  days; daily means of D-2, D-3 and the last week; night level (00–06) of
  D-1 and D-2 and their ratio.
- **Models:** LightGBM, three members — L1 on MWh, L1 on the ratio to the
  7-day same-hour mean, L2 on MWh — averaged. Then multiply by the mean
  actual/forecast daily ratio of the last 7 settled days (half strength).
- **Training:** expanding window, retrain on the first of each month, keep
  the native LightGBM text model with feature list, data range and metrics.
  One pinned environment (no per-machine model files).
- **Filled hours:** hours flagged `filled` or `missing` are excluded from
  training targets and from the bias-correction window.
- **Output:** 24 values in MWh with issue time and model version; the offer
  module converts to lots.

## Gates

- CI (demo data, phase 2 step 5): direct ensemble improves hourly MAPE over
  naive lag-48 by at least 35 %; no feature uses data after issue time
  (leak test); a run is reproducible from stored inputs.
- Owner's data (run by the owner or in a session with `data/private/`):
  hourly MAPE for the last 12 months ≤ 4.5 %, bias within ±0.5 %.

## Later ideas (not scheduled)

- Holiday day types learned from past years (eve, first day, bridge days).
- Per-meter models summed, when meters behave differently.
- Quantile forecast to choose the offer level by imbalance price asymmetry.
- Generation forecasting for solar and hydro (phase 4+).
