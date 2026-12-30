# Status

Each session does the first "pending" or "partial" step in the table below.
Rules: CLAUDE.md → "Session routine".

**Next step:** docs/steps/phase-6/01-tpys-gateway.md
**Report counter:** 0/4 finished steps (interim report at 4; phase report at phase end)
**Last report:** docs/reports/2026-12-30-phase-5-interim.md
**Finished phases:** 0 (docs/history/phase-0.md), 1 (docs/history/phase-1.md), 2 (docs/history/phase-2.md), 3 (docs/history/phase-3.md), 4 (docs/history/phase-4.md)

## Phase 6 — TPYS automation

| Step | File | State |
| --- | --- | --- |
| 01 TPYS gateway and simulator | docs/steps/phase-6/01-tpys-gateway.md | pending |
| 02 Send an approved schedule | docs/steps/phase-6/02-send-schedule.md | pending |
| 03 Availability that changes | docs/steps/phase-6/03-eak-during-the-day.md | pending |
| 04 Instructions and system state | docs/steps/phase-6/04-instructions.md | pending |
| 05 TPYS test system (gate) | docs/steps/phase-6/05-tpys-test-system-gate.md | pending |

**Open from phase 5:** docs/steps/phase-5/05-test-environment-gate.md is partial and waits for the
owner: EPİAŞ test account, permission to call the test hosts, a server IP. Table: docs/history/phase-5.md.

## Handoff notes (last 3)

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
