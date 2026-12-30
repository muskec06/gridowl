# 04 — Market data

**Goal:** PTF, SMF and the system direction of every hour are in the database.
Read: docs/integrations/epias-gop.md (sign-in).

**To do**
- Integration note `docs/integrations/epias-transparency.md` from the public documentation.
- Client and simulator (`sim/transparency`) of `MarketData` in connectors/base.py with the same contract tests; the simulator is the default (D-003).
- `market/`: prices per hour with the time they were received; later corrections make a new version; job kinds for the day-ahead price and for SMF.

**Done when:** check clean; tests for a late and a corrected price; pushed.

**Out of scope:** the real service. It needs an account and the owner's word.
