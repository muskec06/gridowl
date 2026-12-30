# phase-4 — history

## Older handoff notes

### phase-4/01-plant-pages — done (ab3428e)
- What exists: `metering/plants.py` (`meters_of`, `status`, `generation` with hours above the installed power), `GET /api/plants/status`, `GET /api/plants/{id}/readings`; `GenerationPage`, `PlantPage`, `generation/PlantFigures`, `Readings` shared with the meter page; `TimeSeriesChart` has `limit` and flagged points.
- Next step will use: `PlantPage`, `limit` of the chart (one constant value so far; availability needs one per hour), `records` + audit for outage records.
- Run: `npx playwright test --trace off e2e/generation.spec.ts`
- Decision: D-047 (own meter instead of the unit's `portfolio`, what "normal" is).
- Open/problem: generation history of a plant comes only from its portal or workbooks; without a year of it the card says so.

