# Forecast research scripts

Exploratory scripts behind the numbers in docs/forecasting.md (2026-12-30).
They are a reference for phase 2, not part of the product and not covered by
check.sh. They expect private data that is not in the repo:

- `data/private/consumption_weather.csv` — hourly portfolio consumption with
  the weather columns of the owner's old workflow (`;` separator, `,`
  decimal, columns time, consumption, temperature, relative_humidity,
  wind_speed, apparent_temperature, is_holiday, data_type).
- `arch.pkl`, `hf.pkl` — Open-Meteo archive and historical-forecast frames
  for the same period (docs/integrations/open-meteo.md), `tum.pkl` — the CSV
  as a frame; `verify_weather.py` writes `tum.pkl`.

`verify_weather.py` compares stored weather with the archive and checks the
consumption series. `backtest.py <start> <end> rec|dir` runs the issue-time
backtest: `rec` re-creates the old recursive approach (rows A–C), `dir` the
direct models (rows D–I).
