# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-2/03-features.md
**Report counter:** 2/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-1-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md)

## Phase 2 — Consumption forecasting

| Step | File | State |
| --- | --- | --- |
| 01 Weather | docs/steps/phase-2/01-weather.md | done |
| 02 Holiday calendar | docs/steps/phase-2/02-holidays.md | done |
| 03 Feature builder | docs/steps/phase-2/03-features.md | pending |
| 04 Training and model registry | docs/steps/phase-2/04-training.md | pending |
| 05 Backtest | docs/steps/phase-2/05-backtest.md | pending |
| 06 Daily forecast run | docs/steps/phase-2/06-daily-run.md | pending |
| 07 Forecast page (gate) | docs/steps/phase-2/07-forecast-page-gate.md | pending |

## Handoff notes (last 3)

### phase-1/07-meter-status-gate — done (789d32b)
- What exists: metering/gaps.py `reading_rate`, GET /api/readings/rate, HeatStrip, meters/Portfolio.tsx, last reading per meter; sim/demo/load.py: demo.sh starts with three imported months and the portals fetched.
- Walkthrough on demo data: import → sync → late day → fill → replacement works (`test_late_day_of_the_demo_portal`, e2e import and gaps, `demo.sh --check`).
- Next step will use: `ConnectorAccount`-style clients in connectors/, `JobKind`, `Site.latitude/longitude`; sim/demo/weather.py has `archive` and `forecast(issued_at, …)`.
- Run: bash scripts/demo.sh → Meters
- Open/problem: Open-Meteo's free service is for non-commercial use; the owner decides before it is switched on.

### phase-2/01-weather — done (6ed78e4)
- What exists: connectors/openmeteo.py (`OpenMeteoClient`), connectors/http.py `send` (retries), sim/openmeteo, sim/app.py (all simulators in one process), weather/service.py (`fetch_forecast`, `fetch_archive`, `actual(session, site_id, start, end)`, `known_at(…, moment)`), jobs `weather-forecast` and `weather-archive`, Settings → Sites.
- Next step will use: nothing of it; step 03 uses `known_at` for the issue and `actual` for training.
- Run: bash scripts/demo.sh → Settings → Sites
- Decision: D-033 (issues are kept, known at T, one weather service per installation).
- Fixed on the way: DataTable kept old values when names or states arrived after the rows (now tested).
- Open/problem: the first archive run fetches three years per site; the real service is off until the owner decides.

### phase-2/02-holidays — done (8511909)
- What exists: forecast/models.py (`DayType`, `HolidayChange`), forecast/calendar.py (`special_days`, `day_types(session, organization_id, first, last)`), GET/PUT/DELETE /api/holidays, Settings → Holidays.
- Next step will use: `day_types` as features.
- Run: cd backend && uv run pytest -q gridowl/forecast
- Decision: D-034 (calendar in code, changes per organization).
- Open/problem: religious holidays of 2028 and later must be added when they are published; the page says so.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
