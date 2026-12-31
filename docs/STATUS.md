# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-10/03-live-page.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-31-phase-9-phase-end.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md), 7 on the simulator (docs/history/phase-7.md), 8 (docs/history/phase-8.md), 9 on the simulator (docs/history/phase-9.md)

## Phase 10 — Field readings

There is no device: every step works against `sim/field` (D-092).

| Step | File | State |
| --- | --- | --- |
| 01 Devices and intake | docs/steps/phase-10/01-devices-intake.md | done |
| 02 Counters to energy | docs/steps/phase-10/02-counters-to-energy.md | done |
| 03 Live page | docs/steps/phase-10/03-live-page.md | pending |
| 04 Profile InHand IG502 | docs/steps/phase-10/04-inhand-ig502.md | pending |
| 05 Profile Teltonika RUT956 / TRB246 | docs/steps/phase-10/05-teltonika.md | pending |
| 06 Forecast and plan with fresh data | docs/steps/phase-10/06-forecast-fresh-data.md | pending |
| 07 One gateway on a real site (gate) | docs/steps/phase-10/07-real-site-gate.md | pending |

**Waiting for the owner:** the gates docs/steps/phase-5/05-test-environment-gate.md and
docs/steps/phase-6/05-tpys-test-system-gate.md (partial): test accounts, permission to call the
test hosts, a server whose IP both accept. They go before any other step once these are there.

## Handoff notes (last 3)

### phase-9/07-shadow-run-gate — done (5b9e17f)
- What exists: `offers/given.py` (`given_lots`, `put`, `read_file`, `write_file`), table `given_offer`, `/api/given-offers`, `settlement/shadow.py` (`of_month`, `excel`), `imbalance.settle`, `/api/settlement/shadow`, page `/shadow` (`pages/ShadowPage.tsx`, `shadow/`)
- Next step will use: `core/secrets.py`, `core/records.py`, `sim/app.py`, docs/integrations/field-gateways.md
- Run: `cd backend; uv run pytest -q gridowl/settlement/tests/test_shadow.py`
- Decision: D-099
- Open/problem: only demo data so far; the figures mean something once own readings, weather and prices are there

### phase-10/01-devices-intake — done (d92d8b0)
- What exists: module `field` (`models.Gateway/Channel/RawValue/Quantity`, `intake.take`, `service.name_channel`), `/api/field/v1/readings` by key, `/api/gateways`, `/api/gateway-channels`, job `field-cleanup`, `sim/field/site.py` (`Analyser`, `Gateway` with its faults), `python -m sim.field`, `sim/demo/field.py`, Settings > Field devices
- Next step will use: `RawValue.timed`, `Channel.multiplier` (no first day yet), `metering/readings.py` `store`, `metering/gaps.py`
- Run: `cd backend; uv run pytest -q gridowl/field`
- Decision: D-100
- Open/problem: only the simulator so far; the limit of batches is counted in one process (D-005)

### phase-10/02-counters-to-energy — done (116c255)
- What exists: `field/counters.py` (`stretches`, `quarters`, pure), `field/energy.py` (`refresh` after each batch, `compare`, `apart`), tables `field_quarter`, `field_event`, `Quality.FIELD` with `rank` and `STAND_INS`, `readings.take_back`, `Channel.earlier_multipliers`, notification `field_differs`, `/api/gateways/comparison`, `field/DayPairs.tsx`
- Next step will use: `FieldQuarter` (also reactive), `RawValue` of power and voltage, `market/parameters.py`, `notify/events.py`
- Run: `cd backend; uv run pytest -q gridowl/field`
- Decision: D-101, D-102
- Open/problem: the forecast still uses field hours only where an OSOS hour is late (step 06); an estimated quarter on a steep slope can be off by the change of power in it

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner
- Make, model and protocol of the meters, analysers and inverters on site; the grid company's consent where the settlement meter's port is used (phase 10).
- The repository is public and docs/forecasting.md holds summary figures of the own portfolio: make it private?
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- Empty templates of the hourly-offer (GÖP) and KGÜP screens; the file layouts are assumed until then (D-043).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- EPİAŞ account and the word to call the real Transparency service; until then prices come from the simulator.
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- EPYS documentation or account; is the balance group shared with other participants?
- A server (cost), and a place outside it for the backup copies; a service outside that asks whether it is up.
- Years of own hourly consumption in `data/private/`, to measure the forecast on real data.
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
