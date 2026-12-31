# 04 — Charge for leaving the schedule (KÜPST)

**Goal:** The cost of the difference between KGÜP and metering is known the day after.
Read: docs/integrations/epys.md, `settlement/imbalance.py`, `schedules/`.

**To do**
- Read the text of decision 14907 and article of the regulation first; tolerances and coefficients go into the table of step 01 with their source. Known so far only from a glossary of a third party: suppliers' consumption units from 2027-01-01, tolerance 30 %.
- Per unit and hour: approved schedule, measured, tolerance, charge; in imbalance, monthly report and comparison with the invoice.
- Told when yesterday had hours outside the tolerance.

**Done when:** check clean; tests; screenshots in both themes; pushed. Without the official text the step stays partial and shows no amount.

**Out of scope:** changing a schedule after the deadline.
