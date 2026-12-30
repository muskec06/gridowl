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
