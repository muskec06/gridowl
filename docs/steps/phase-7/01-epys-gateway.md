# 01 — EPYS gateway and approved meter data

**Goal:** gridowl reads the approved meter data of a month from a simulated EPYS.
Read: docs/integrations/epys.md, epias-cas.md, D-053.

**To do**
- `connectors/epys.py` implements `SettlementSource`: approved readings per meter and hour with invoice period, version period and the retroactive (GDDK) mark; sign-in with the CAS client; read only.
- Simulator `sim/epys` over the demo consumption and generation, with small differences to OSOS, an unread meter and a later version.
- Every version is stored; job after the settlement calendar and on request.

**Done when:** check clean; contract tests; pushed.

**Out of scope:** comparison page, money, the real service.
