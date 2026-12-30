# 04 — Matching results

**Goal:** After the market closes the matched quantities stand beside the offer and the forecast.
Read: docs/integrations/epias-gop.md (offerresult, finalresults).

**To do**
- Job that fetches the results of a day, with versions as the market prices have them.
- Offers page: matched quantity and amount in TRY per hour and day, difference to the offer marked.
- PTF from the result and from Transparency are held against each other; a difference is a warning.

**Done when:** check clean; tests for a partly matched and a corrected result; screenshots in both themes; pushed.

**Out of scope:** invoices, collateral, imbalance (phase 7).
