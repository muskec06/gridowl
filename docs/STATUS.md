# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-2/05-backtest.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-1-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md)

## Phase 2 — Consumption forecasting

| Step | File | State |
| --- | --- | --- |
| 01 Weather | docs/steps/phase-2/01-weather.md | done |
| 02 Holiday calendar | docs/steps/phase-2/02-holidays.md | done |
| 03 Feature builder | docs/steps/phase-2/03-features.md | done |
| 04 Training and model registry | docs/steps/phase-2/04-training.md | done |
| 05 Backtest | docs/steps/phase-2/05-backtest.md | pending |
| 06 Daily forecast run | docs/steps/phase-2/06-daily-run.md | pending |
| 07 Forecast page (gate) | docs/steps/phase-2/07-forecast-page-gate.md | pending |

## Handoff notes (last 3)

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

### phase-2/04-training — done (527ee01)
- What exists: forecast/ensemble.py (`fit`, `Ensemble.predict`), forecast/training.py (`training_set`, `train_unit`, `active_model`, `load_ensemble`, `activate`), forecast/metrics.py (`error`), `ForecastModel`, job `forecast-train`, GET /api/forecast/models, POST …/{id}/activate.
- Measured: three years 12.5 s; demo hold-out MAPE 2.3 % against 8.2 % (lag 48).
- Next step will use: `collect` per issue moment, `training_set` + `fit` per month, `error`.
- Run: cd backend && uv run pytest -q gridowl/forecast/tests/test_training.py
- Decision: D-036 (SciPy), D-037 (activation, files by hash; `GRIDOWL_MODEL_DIR` belongs in the backup).
- Open/problem: past weather in training is the archive, not old forecasts; bias correction is not built yet (05/06).

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (not blocking phase 0–3)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
