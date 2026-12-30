# Phase 5 — GÖP automation: older handoff notes

### phase-5/01-cas-sign-in — done (9dc7abe)
- What exists: `connectors/cas.py` (`CasClient.ticket/service_ticket/sign_in/forget`, `TicketStore`), account kind `gop`, `connectors.service.test_account`, setting `cas_url`, `sim/cas` (`CasSimulator.knows/use`, one instance for all simulators), docs/integrations/epias-cas.md.
- Next step will use: `CasClient.service_ticket(service)` per request, `connectors.service._using(account, settings)`, `CasSimulator.use(st, service)`.
- Run: `cd backend && uv run pytest -q gridowl/connectors`
- Decision: D-053.
- Open/problem: what `service` must be for GÖP is assumed. The HTTP library logged addresses, which hold the TGT: silenced in `connectors/http.py`, guarded by a test.
