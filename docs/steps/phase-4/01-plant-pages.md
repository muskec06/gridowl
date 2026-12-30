# 01 — Plant pages

**Goal:** The owner sees what each plant produced today and this month, and whether that is normal.
Read: docs/ui.md (Generation).

**To do**
- Generation page: one card per plant (last reading, today, month, capacity factor), for hydro and solar.
- Plant page: hourly and daily generation chart for a range; energy above the installed power is marked.
- Generation figures come from `metering.service` (`portfolio` of the plant's unit); no second sum.

**Done when:** check clean; a test compares the card with the readings; screenshots in both themes; pushed.

**Out of scope:** generation forecast, prices.
