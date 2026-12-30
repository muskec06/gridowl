# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-6/05-tpys-test-system-gate.md
**Report counter:** 1/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-6-interim.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md)

## Phase 6 — TPYS automation

| Step | File | State |
| --- | --- | --- |
| 01 TPYS gateway and simulator | docs/steps/phase-6/01-tpys-gateway.md | done |
| 02a Send a schedule: backend | docs/steps/phase-6/02a-send-schedule.md | done |
| 02b Send a schedule: page | docs/steps/phase-6/02b-send-schedule-page.md | done |
| 03 Availability that changes | docs/steps/phase-6/03-eak-during-the-day.md | done |
| 04 Instructions and system state | docs/steps/phase-6/04-instructions.md | done |
| 05 TPYS test system (gate) | docs/steps/phase-6/05-tpys-test-system-gate.md | pending |

**Open from phase 5:** docs/steps/phase-5/05-test-environment-gate.md is partial and waits for the
owner: EPİAŞ test account, permission to call the test hosts, a server IP. Table: docs/history/phase-5.md.

## Handoff notes (last 3)

### phase-6/02b-send-schedule-page — done (d3dbd0c)
- What exists: `notices/SystemNotices` (on the plan page and, for a consumption unit, the offers page), `notices/NoticeDialog`, `components/SendConfirm` (`Obstacles`, `TypeToSend`; the offer dialog uses it too), `api/systemNotice.ts`, step `notified` in offers/today.py, notification `notice_trouble`.
- Next step will use: `schedules.service.latest/at_tpys/wanted/trouble`, `NoticeKind.AVAILABILITY`, `generation.service.unit_availability`, `Shortfall`.
- Run: `cd frontend && npx playwright test notices --trace off`
- Decision: none.
- Open/problem: the page check uses made answers, because the simulated TPYS keeps its windows of the day; the way through the API is covered by gridowl/schedules/tests.

### phase-6/03-eak-during-the-day — done (d7ce1e6)
- What exists: `send_availability(…, explanation)` (setGerekceliEak), in schedules/service.py `_justified`, `_keeping`, `_covers`, `outdated`, columns `reason`, `explanation`; notification `eak_outdated`; frontend `notices/OutdatedAvailability` on the plant page.
- Next step will use: `ScheduleGateway`, `connectors/tpys_xml.py`, `connectors.service.schedule_gateway`, `market_accounts` (GÖP only so far), job pattern in offers/jobs.py, `PlanEditor`.
- Run: `cd backend && uv run pytest -q gridowl/schedules`
- Decision: D-062, D-063.
- Open/problem: when setGerekceliEak is open, and whether hours that have begun may change, is assumed.

### phase-6/04-instructions — done (6ecd9a8)
- What exists: `ScheduleGateway.instructions/system_hours`, `schedules/instructions.py` (`store`, `of_day`, `mean_change`), table `unit_instruction`, job `operator-data` (hourly), `/api/system-notice/instructions`, `market.service.store_operator`, `MarketHour.operator_differs`, frontend `notices/InstructionsCard`; the demo's parties and units have codes, roles and TPYS numbers.
- Next step will use: contract tests in connectors/tests/test_schedule_gateway.py, `sim/tpys` (`capacity`, `instructions`, `smf_slip`).
- Run: `cd backend && uv run pytest -q gridowl/schedules`
- Decision: D-064, D-065.
- Open/problem: step 05 needs the owner (web-service user, permission for the test host, registered IP). Fixed on the way: the weather archive failed between 00:00 and 03:00 local time.

## Tried and rejected
- TanStack Table with columns rebuilt per render and automatic resets: endless rendering → `autoResetAll: false` in DataTable.

## Needed from the owner (blocks only phase 5 step 05)
- Font license: may the Inter font file (OFL-1.1) be shipped? Until then the system font is the fallback (D-020).
- Empty templates of the hourly-offer (GÖP) and KGÜP screens; the file layouts are assumed until then (D-043).
- TPYS web-service user request and server IP; EPİAŞ test environment access (phase 5–6).
- EPİAŞ account and the word to call the real Transparency service; until then prices come from the simulator.
- Aril portal users for the two generation portals, or one recorded answer (real-sample check of phase 1 step 4).
- Open-Meteo: the free service is for non-commercial use; a paid plan or another source before real weather is switched on (phase 2 works on the simulator).
- Mail server for notifications (docs/integrations/mail.md); until then the simulator keeps the messages.
