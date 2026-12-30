# phase-1 — history

## Older handoff notes

### 01-master-data — done (45c6840)
- What exists: core/records.py (`OwnedRecord`, `get_own`, `list_own`, `create`, `update` with audit), core/errors.py (`Problem(code)`), core/export.py, metering/{models,schemas,service,api}.py, sim/demo/seed.py (`seed_master_data`); frontend DataTable, Drawer, RecordForm, Tabs, CommandPalette, masterData/ (field lists drive forms and tables), Meters list and detail, Settings tabs.
- Next step will use: `Meter`, `get_own(session, Meter, id, user)`; `Problem` codes become `error.<code>` strings in i18n.
- Run: bash scripts/demo.sh
- Decision: D-025 (floats), D-026 (aggregator relation), D-027 (no delete, server-side Excel export).

### 02-readings-store — done (056b484)
- What exists: metering/readings.py (`HourValue`, `compare`, `store(session, meter, values, source)` → `StoreResult`, `total(...)` → `Bucket`, `values(...)`), `MeterReading`, GET /api/meters/{id}/readings and /api/readings/total (`from`, `to`, `step`).
- Measured, five meters × one year (43 800 rows): store 0.9 s SQLite / 2.9 s PostgreSQL; totals by hour, day or month under 0.2 s on both.
- Next step will use: `compare` for the import preview, `store` for the confirm; the caller commits and writes one audit row per import.
- Run: cd backend && uv run pytest -q gridowl/metering
- Decision: D-028 (versions, newest real reading wins).

### 03-excel-import — done (49dae12)
- What exists: connectors/meter_excel.py (`parse_name`, `parse`, `arrived`), metering/imports.py (`import_workbooks(..., confirm)`), POST /api/imports/meter-excel, FileDrop, meters/ImportDrawer.tsx.
- Next step will use: the pattern "values → `readings.store` → one audit row"; `FileProblem`/`Problem` codes → `error.<code>` strings.
- Run: bash scripts/demo.sh, then import the files of out/demo/meters on the Meters page.
- Decision: D-029 (stateless import, which zeros count as not arrived).
- Open/problem: a consumption meter that is really at 0 while others run is treated as late; if the owner has such a meter it needs a per-meter setting.

