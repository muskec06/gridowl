# 04 — Aril connector

**Goal:** Plant readings come from the Aril portal (simulator) through `MeterSource`.

Read docs/integrations/aril-osos.md.

**To do**
- `connectors/aril.py`: client with token reuse and one renewal on 401, paging, retry with back-off on 5xx and time-outs, `St`/`Addcn`/`Addgn` → `estimated`; ranges split by month.
- `ConnectorAccount` (organization, kind, base URL, user, encrypted secret, enabled, last ok, last error); secret encrypted with a key from the environment, never returned by the API; simulator hosts only (allow list in settings, D-003).
- Contract tests for `MeterSource`, run against the simulator.
- Settings → Connections page: add, test connection, enable; connector health dots in the top bar.
- `sync_meter(meter, from, to)` in metering/service.py stores the readings.

**Done when:** check clean; page check: add the demo portal, test, sync; pushed.

**Out of scope:** schedules (step 05), real hosts, current indexes.
