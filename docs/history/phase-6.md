# Phase 6 — TPYS automation: table and older handoff notes

## Phase 6 — TPYS automation

| Step | File | State |
| --- | --- | --- |
| 01 TPYS gateway and simulator | docs/steps/phase-6/01-tpys-gateway.md | done |
| 02a Send a schedule: backend | docs/steps/phase-6/02a-send-schedule.md | done |
| 02b Send a schedule: page | docs/steps/phase-6/02b-send-schedule-page.md | done |
| 03 Availability that changes | docs/steps/phase-6/03-eak-during-the-day.md | done |
| 04 Instructions and system state | docs/steps/phase-6/04-instructions.md | done |
| 05 TPYS test system (gate) | docs/steps/phase-6/05-tpys-test-system-gate.md | partial |

Left in 05: contract tests and one schedule on the test system, error codes.

### phase-6/01-tpys-gateway — done (f4e821c)
- What exists: `ScheduleGateway` in connectors/base.py, `connectors/tpys.py` (`TpysClient`, `rest_url`), `connectors/tpys_xml.py`, `sim/tpys` (`TpysSimulator`, `lose_next_answer`, `drop_next_message`), account kind `tpys`, `Party.role`, `SettlementUnit.tpys_number`.
- Next step will use: `connectors.service.schedule_gateway(account, settings, mode)`, `market_account(session, party_id, ConnectorKind.TPYS)`, `send_schedules(day, Participant(code, role), {eic: 24 MW})`, `send_availability(day, tpys_number, [AvailableHour])`.
- Run: `cd backend && uv run pytest -q gridowl/connectors/tests/test_schedule_gateway.py`
- Decision: D-059.
- Open/problem: element names, namespace and answers of TPYS are assumed; the guide or the WSDL is needed from the owner.

### phase-6/02a-send-schedule — done (5023aa7)
- What exists: `connectors/outbox.py` (`SendState`, `SendingRecord`, `claim`, `transmit`, `settle`; offers use it too), module `schedules` (`service.preview/send/check/latest/at_tpys/kinds`, table `schedule_sending`), `generation.service.unit_plans/total_mw/unit_availability`.
- Next step will use: `/api/system-notice` (status with `notices[{kind, current, last}]`), `/preview?kind=schedule|availability`, `/send` (`seen` from the preview, `total_mwh`, `reason`), `/check`; `service.at_tpys` for Today; error strings are there.
- Run: `cd backend && uv run pytest -q gridowl/schedules`
- Decision: D-060, D-061.
- Open/problem: an EAK below a KGÜP that TPYS already holds is not stopped; whether TPYS accepts it is unknown (step 03).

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

### phase-7/01-epys-gateway — done (e2d71c4)
- What exists: `connectors/epys.py` (`EpysClient`: `versions`, `approved_meters`), `connectors.service.settlement_source`, `sim/epys` (one unread meter, one 2 % higher, one with a gap), module `settlement/` (tables `settlement`, `settled_meter`, `settled_reading`; `service.latest`, `fetch`), job `settlement-data` (daily, 13 months back), `Meter.code` (EIC).
- Next step will use: `settlement.service.latest(session, party_id, period)`, `SettledMeter.code` = `Meter.code`.
- Run: `cd backend && uv run pytest -q gridowl/settlement gridowl/connectors`
- Decision: D-066, D-067.
- Open/problem: the EPYS documentation page answers 404; paths and fields are assumed. The demo has no EPYS connection yet (step 02).

