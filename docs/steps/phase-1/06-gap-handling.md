# 06 — Gap handling

**Goal:** A late meter never breaks the portfolio total, and nobody mistakes a filled hour for a reading.

**To do**
- `fill_gaps(day range, now)`: an hour that should have arrived is filled with the previous day's same hour, flagged `filled` (D-010); chained fills use the last real day; after 7 days without data → `missing`, no value.
- Expected arrival per meter (setting, default 3 h); late-meter list with "since".
- Job kind `fill-gaps`, after `meter-sync`; the Excel import calls it for the imported range.
- UI: filled hours are visibly different in the detail chart and table; late meters listed on the Meters page.
- Tests: fill, replace on arrival, chain, missing, first day without history.

**Done when:** check clean; demo with a late meter shows fill and replacement; pushed.

**Out of scope:** statistical filling, use of the flags in training (phase 2).
