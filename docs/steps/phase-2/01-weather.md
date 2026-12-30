# 01 — Weather

**Goal:** Every site has the actual weather of the past and the newest forecast, never mixed.
Read: docs/integrations/open-meteo.md, D-008.

**To do**
- `connectors/base.py`: `WeatherSource` (forecast, archive for a place and days); `OpenMeteoClient`; simulator `sim/openmeteo` over sim/demo/weather.py with the same answers; same contract tests.
- Setting for the base addresses; default is the simulator. The real service is switched on by the owner only.
- `weather/`: two tables — archive (site, hour) and forecast (site, hour, issued at); a newer fetch adds an issue, so "what was known at T" can be asked; service: `actual(...)`, `known_at(site, hours, T)`.
- Job kinds: `weather-forecast` (four times a day), `weather-archive` (daily, last 10 days, backfill for history).
- Weather appears on the Settings → sites table (newest forecast, newest archive day).

**Done when:** check clean; a test proves that an archive hour is never changed by a forecast; demo loads the archive of its months; pushed.

**Out of scope:** weather charts, other providers.
