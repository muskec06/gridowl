# Open-Meteo

Public, no key; the free service is for non-commercial use only (below
10,000 calls a day, attribution under CC BY 4.0), commercial use needs a paid
plan. The owner decides before it is switched on (GRIDOWL_WEATHER_FORECAST_URL,
GRIDOWL_WEATHER_ARCHIVE_URL). The only real service allowed outside the simulators, and
never in tests (recorded fixtures instead).

- Forecast: `https://api.open-meteo.com/v1/forecast?latitude=..&longitude=..&hourly=<vars>&forecast_days=7&timezone=Europe/Istanbul`
- Archive (actual): `https://archive-api.open-meteo.com/v1/archive?...&start_date=..&end_date=..&hourly=<vars>`
- Historical forecast (for backtests): `https://historical-forecast-api.open-meteo.com/v1/forecast?...`
- Variables used: temperature_2m, apparent_temperature, relative_humidity_2m,
  wind_speed_10m, shortwave_radiation, cloud_cover, dew_point_2m,
  precipitation.
- Times come back in the requested time zone without offset; the client asks
  for GMT, so they are UTC.

Rules: forecast and archive are separate series. Every fetch is a new
issue and older issues stay (D-033). Archive rows are written for past
days (the archive lags a few days) and are never overwritten by forecast.
Each location belongs to a site or a portfolio.
