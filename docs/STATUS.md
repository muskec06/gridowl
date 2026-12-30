# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-2/04-training.md — waits for the owner's license answer below
**Report counter:** 3/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-1-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md)

## Phase 2 — Consumption forecasting

| Step | File | State |
| --- | --- | --- |
| 01 Weather | docs/steps/phase-2/01-weather.md | done |
| 02 Holiday calendar | docs/steps/phase-2/02-holidays.md | done |
| 03 Feature builder | docs/steps/phase-2/03-features.md | done |
| 04 Training and model registry | docs/steps/phase-2/04-training.md | pending |
| 05 Backtest | docs/steps/phase-2/05-backtest.md | pending |
| 06 Daily forecast run | docs/steps/phase-2/06-daily-run.md | pending |
| 07 Forecast page (gate) | docs/steps/phase-2/07-forecast-page-gate.md | pending |

## Handoff notes (last 3)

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

### phase-2/03-features — done (d6c36a2)
- What exists: metering/portfolio.py (`portfolio(session, unit, start, end, moment)` → hours with `mwh`, `filled`), forecast/features.py (`make_inputs`, `build(inputs, targets, anchors, hours)`, `anchor_of`, `digest`, `FEATURES`, `VERSION`), forecast/data.py (`collect`, `issue_features(session, unit, moment, targets)`).
- Measured: three years of features 0.2 s.
- Next step will use: `collect` once for the whole history, `build` with anchor = target − 1…3; `filled` > 0 or NaN hours are no training targets.
- Run: cd backend && uv run pytest -q gridowl/forecast
- Decision: D-035 (anchor day).
- Open/problem: one meter with a long arrival time moves the anchor of the whole unit back.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner
- **Blocks phase 2 step 04:** LightGBM (MIT) needs SciPy (BSD-3), whose Linux package ships libquadmath (LGPL-2.1+) and libgfortran (GPL-3 with the GCC runtime exception); D-002 excludes LGPL. Either accept SciPy unmodified as a dependency, or call LightGBM's library through an own thin layer without SciPy (more code to maintain). Nothing was added to the project.

Not blocking phase 0–3:
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
