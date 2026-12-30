# 06 — Daily forecast run

**Goal:** Every morning tomorrow's forecast is there, with where it came from.

**To do**
- `ForecastRun` (settlement unit, issue time, model version, input hash, share of filled hours) and 24 values per delivery day.
- `forecast/service.py`: `issue(unit, T, days)`: features → ensemble → bias correction over the last 7 settled days (filled days left out); `latest(unit, day)`.
- Job kind `forecast-issue` (07:30 and 10:30; D+1 to D+3); "Re-issue" through the API; a run is never changed, a newer one follows it.
- Falls back to the 7-day same-hour mean when no model or no weather exists, and says so.

**Done when:** check clean; the same inputs give the same run; demo issues a forecast; pushed.

**Out of scope:** conversion to lots (phase 3).
