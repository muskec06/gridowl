# 06 — Workbooks of other portals

**Goal:** A workbook of any distribution company can be imported without programming.
Read: docs/integrations/meter-excel.md, `metering/imports.py`.

**To do**
- When the layout is unknown: choose sheet, columns for time, consumption, generation, unit (kWh, MWh), how the hour is written and which meter; preview; keep it as a named layout of the organization.
- 15-minute rows are added up to hours; an hour with a missing quarter is not stored as measured.
- The present layout is the first built-in one.

**Done when:** check clean; tests; screenshots in both themes; pushed.

**Out of scope:** PDF, reading mail boxes.
