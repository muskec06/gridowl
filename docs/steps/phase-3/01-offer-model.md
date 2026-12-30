# 01 — Offer model

**Goal:** A delivery day's offer exists in versions, is checked, and always says where its numbers come from.
Read: docs/integrations/epias-gop.md, D-012, D-026.

**To do**
- `offers/`: `Offer` (settlement unit, delivery day, version, state draft/approved/cancelled, source forecast run or manual, minimum and maximum price, note) with 24 hours in lots; a version is never changed after approval, a newer one follows it.
- One rounding function MWh → lots (0.1 MWh) in one place; the rounding rest of the day is shown, not hidden.
- Creation from the newest forecast (`forecast.service.latest`); refuses when there is none.
- Validation: 24 hours, whole lots, not negative, price levels min < max, warning far from the forecast or from last week; errors block approval, warnings do not.
- Price levels and warning thresholds as settings of the organization; API; audit rows for every change.

**Done when:** check clean; tests for rounding, versions, roles and validation; pushed.

**Out of scope:** page, export, sending, block and flexible offers.
