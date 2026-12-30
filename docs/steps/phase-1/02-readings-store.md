# 02 — Hourly readings store

**Goal:** Readings are stored once per meter, hour and version, and queried fast.

**To do**
- `MeterReading` (meter, hour UTC, version, current flag, consumption MWh, generation MWh, quality: measured | estimated | filled | missing, source, received at). Exactly one current row per meter and hour.
- `store_readings(meter, rows, source)`: idempotent; same value → no new version; a measured or estimated value replaces a filled one; a filled value never replaces a real one; history is kept.
- Query service: range for one or many meters, aggregate by hour | day | month in local time, total with completeness (hours present / expected, count of filled).
- API: `GET /api/meters/{id}/readings`, `GET /api/readings/total`.
- Tests: replace rules, idempotency, organization scoping, local day edges.

**Done when:** check clean; storing and reading one year for five meters is measured and noted in the handoff; pushed.

**Out of scope:** import formats, gap filling job, pages.
