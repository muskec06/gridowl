# 01 — Market parameters and price limits

**Goal:** An offer cannot miss the market because its highest price is below the market's limit.
Read: `settlement/imbalance_price.py`, `offers/service.py` (`check`), docs/integrations/epys.md (imbalance rule).

**To do**
- One table of the regulator's numbers with the day from which each holds: price limits (day-ahead, balancing), V, B, k, l; the values now in code become its first rows, each with its source.
- Offer check: prices that are not the market's limits of the delivery day are an error in every mode, not only when sending; a new offer starts with the limits of its day.
- Page for the admins of the installation: see the values, add one that holds from a day on; every change in the audit log. A value that is in use for a past day is not changed.
- The imbalance rule reads the same table; its tests keep their results.

**Done when:** check clean; tests; screenshots in both themes; pushed.

**Out of scope:** fetching the numbers from anywhere by itself.
