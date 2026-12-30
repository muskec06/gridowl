# 02 — GÖP gateway and simulator

**Goal:** gridowl can write and read an hourly offer in the simulator exactly as the service describes it.
Read: docs/integrations/epias-gop.md.

**To do**
- `connectors/gop.py` implements `OfferGateway`: send an hourly offer, list the current one with its history, price limits and trading limits, is the delivery day open.
- Simulator `sim/gop` with versions, the closing of the day, limits and refusals; the same contract tests for both.
- An answer that does not come is its own error: nobody knows then whether the offer was taken.

**Done when:** check clean; contract tests; pushed.

**Out of scope:** the button in the app, block and flexible offers, the real service.
