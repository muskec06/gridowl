# Phase 5 — GÖP automation: older handoff notes

## Phase 5 — GÖP automation

| Step | File | State |
| --- | --- | --- |
| 01 CAS sign-in | docs/steps/phase-5/01-cas-sign-in.md | done |
| 02 GÖP gateway and simulator | docs/steps/phase-5/02-gop-gateway.md | done |
| 03 Send an approved offer | docs/steps/phase-5/03-send-offer.md | done |
| 04 Matching results | docs/steps/phase-5/04-results.md | done |
| 05 EPİAŞ test environment (gate) | docs/steps/phase-5/05-test-environment-gate.md | partial |

Left in 05: contract tests and one day on the test environment, phase-end report.

### phase-5/01-cas-sign-in — done (9dc7abe)
- What exists: `connectors/cas.py` (`CasClient.ticket/service_ticket/sign_in/forget`, `TicketStore`), account kind `gop`, `connectors.service.test_account`, setting `cas_url`, `sim/cas` (`CasSimulator.knows/use`, one instance for all simulators), docs/integrations/epias-cas.md.
- Next step will use: `CasClient.service_ticket(service)` per request, `connectors.service._using(account, settings)`, `CasSimulator.use(st, service)`.
- Run: `cd backend && uv run pytest -q gridowl/connectors`
- Decision: D-053.
- Open/problem: what `service` must be for GÖP is assumed. The HTTP library logged addresses, which hold the TGT: silenced in `connectors/http.py`, guarded by a test.
### phase-5/02-gop-gateway — done (97e01fe)
- What exists: `OfferGateway` in connectors/base.py (`is_open`, `price_limits`, `trading_limit`, `offer`, `history`, `send_offer(day, periods, transaction)`), `connectors/gop.py`, `connectors.service.offer_gateway(account, settings, mode)`, `http.send_once`, `sim/gop` (`GopSimulator.lose_next_answer`, in tests `sim_http.app.state.gop`).
- Next step will use: `offer_gateway(account, settings, WriteMode.APPROVE)`, `OfferPeriod(period, (OfferPoint(price, lots), …))`, error `connector_unknown`.
- Run: `cd backend && uv run pytest -q gridowl/connectors/tests/test_offer_gateway.py`
- Decision: D-054 (never sent twice).
- Open/problem: an offer belongs to the participant, not to a unit: step 03 must net the units. Opening hours, limits and the 401 are assumed (epias-gop.md).

### phase-5/03-send-offer — done (7eb4df6)
- What exists: `offers/sending.py` (`plan`, `preview`, `send`, `check`, `latest`, `at_market`, `trouble`), table `offer_sending`, `offers/sending_api.py` (`/api/market-offer`, `/preview`, `/send`, `/check`), `ConnectorAccount.party_id` and `.mode`, notification `send_trouble`, frontend `offers/MarketOffer`, `offers/SendDialog`, simulator switches `drop_next_offer`, `refuse_next_offer`.
- Next step will use: `connectors.service.market_account(session, party_id)`, `offer_gateway`, `sending.latest(session, party_id, day)`, `metering.service.acting_party_id`.
- Run: `cd backend && uv run pytest -q gridowl/offers/tests/test_sending.py`
- Decision: D-055, D-056.
- Open/problem: only the simulator was used; whether the real market nets units the same way is assumed (epias-gop.md).

### phase-5/04-results — done (19e658f)
- What exists: `offers/results.py` (`fetch`, `store`, `of_day`), table `offer_result`, job `offer-results`, `/api/market-offer/result`, `OfferGateway.results(day)`, frontend `offers/ResultCard`, `offers/result.ts`, simulator switches `matched_share`, `price_slip`.
- Next step will use: `connectors.service.market_accounts(session, organization_id)`, contract tests in connectors/tests/test_offer_gateway.py, `sim/gop`.
- Run: `cd backend && uv run pytest -q gridowl/offers/tests/market`
- Decision: D-057, D-058 (migrations on SQLite with data; test in core/tests/test_db.py).
- Open/problem: step 05 needs the owner: test account, permission for the test hosts, a server IP.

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

