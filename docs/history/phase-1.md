# phase-1 — history

## Older handoff notes

### 01-master-data — done (45c6840)
- What exists: core/records.py (`OwnedRecord`, `get_own`, `list_own`, `create`, `update` with audit), core/errors.py (`Problem(code)`), core/export.py, metering/{models,schemas,service,api}.py, sim/demo/seed.py (`seed_master_data`); frontend DataTable, Drawer, RecordForm, Tabs, CommandPalette, masterData/ (field lists drive forms and tables), Meters list and detail, Settings tabs.
- Next step will use: `Meter`, `get_own(session, Meter, id, user)`; `Problem` codes become `error.<code>` strings in i18n.
- Run: bash scripts/demo.sh
- Decision: D-025 (floats), D-026 (aggregator relation), D-027 (no delete, server-side Excel export).

