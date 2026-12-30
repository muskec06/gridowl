# phase-2 — history

## Older handoff notes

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

