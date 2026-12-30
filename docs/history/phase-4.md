# Phase 4 — history

## Steps

| Step | File | State |
| --- | --- | --- |
| 01 Plant pages | docs/steps/phase-4/01-plant-pages.md | done |
| 02 Availability and maintenance | docs/steps/phase-4/02-availability.md | done |
| 03 Schedules and the KGÜP step | docs/steps/phase-4/03-schedules.md | done |
| 04 Market data | docs/steps/phase-4/04-market-data.md | done |
| 05 Market page (gate) | docs/steps/phase-4/05-market-page-gate.md | done |

## Older handoff notes

### phase-4/01-plant-pages — done (ab3428e)
- What exists: `metering/plants.py` (`meters_of`, `status`, `generation` with hours above the installed power), `GET /api/plants/status`, `GET /api/plants/{id}/readings`; `GenerationPage`, `PlantPage`, `generation/PlantFigures`, `Readings` shared with the meter page; `TimeSeriesChart` has `limit` and flagged points.
- Next step will use: `PlantPage`, `limit` of the chart (one constant value so far; availability needs one per hour), `records` + audit for outage records.
- Run: `npx playwright test --trace off e2e/generation.spec.ts`
- Decision: D-047 (own meter instead of the unit's `portfolio`, what "normal" is).
- Open/problem: generation history of a plant comes only from its portal or workbooks; without a year of it the card says so.

### phase-4/02-availability — done (caeadd6)
- What exists: module `generation` (`Outage`, `save_outage`, `available`, `availability(session, plant, day)` → 24 MW), migration 0017, `/api/outages`, `/api/plants/{id}/availability`; frontend `generation/{Outages.tsx,outages.ts}`, `api/generation.ts`; form field type `datetime` (Türkiye clock, `lib/day` `toClock`/`fromClock`); chart `limit` takes one value per point.
- Next step will use: `generation.service.availability` as the upper limit of a schedule, offer versions as the pattern.
- Run: `npx playwright test --trace off e2e/generation.spec.ts`
- Decision: D-048.
- Open/problem: outages of a plant are not told to anybody yet (EAK is phase 6).

### phase-4/03-schedules — done (d704e7a)
- What exists: `generation/plans.py` (`create`, `change`, `check`, `approve`, `export`, `schedules`), tables `plan`/`plan_hour`, `/api/plans…`; `connectors/tpys_files.schedule` (KGÜP layout for plans and offers); `offers.today` step `scheduled` and `plant_steps`; `PlanPage`, `generation/PlanEditor`; `HourGrid` with `format={TENTHS}`; `lib/unsaved` for any draft; `LinkButton`.
- Next step will use: `connectors/base.py` interface + `sim/` pattern for a market data source.
- Run: `npx playwright test --trace off e2e/plan.spec.ts`
- Decision: D-049, D-050.
- Open/problem: KGÜP layout assumed (owner's template needed), 0.1 MW steps are coarse below 1 MW; nobody is notified yet when a plan is missing. Fixed: in-memory simulators shared mail port 8125, so parallel tests could collide.

### phase-4/04-market-data — done (8980cd8)
- What exists: `market/` (`MarketValue` with versions, `service.store/hours/fetch_day_ahead/fetch_balancing`, jobs `market-day-ahead`, `market-balancing`), `connectors/transparency.py` (`TransparencyClient`), `connectors/service.market_data`, `sim/transparency`, `sim/demo/market.py`.
- Next step will use: `market.service.hours(session, day_hours(day))` → `MarketHour(hour, ptf, ptf_final, smf, direction)`.
- Run: `cd backend && uv run pytest -q gridowl/market gridowl/connectors/tests/test_market_data.py`
- Decision: D-051 (market-wide table, provisional price first).
- Open/problem: words of the direction, publication times and paging are assumed (docs/integrations/epias-transparency.md); the real service needs an account and the owner's word.

### phase-4/05-market-page-gate — done (dedec4b)
- What exists: `GET /api/market?day=`, `GET /api/plants/{id}/income?day=` (`generation/income.py`), `market.service.market_day/month_mean`, `metering.service.plant_generation`; frontend `MarketPage`, `market/DirectionStrip`, `generation/PlantIncome`, `useDayLink`; `PlaceholderPage` is gone, every menu page exists.
- Next step will use: `connectors/transparency.py` (its ticket handling moves to `connectors/cas.py`), `ConnectorAccount`.
- Run: `cd frontend && npx playwright test --trace off e2e/market.spec.ts`
- Decision: D-052 (income estimate).
- Open/problem: found by the walk and fixed: plant links lost the chosen day, stepped charts did not draw the last hour. Phase 5 writes to a market system, only in the simulator until the owner allows more.

