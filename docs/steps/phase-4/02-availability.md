# 02 — Availability and maintenance

**Goal:** Everybody knows how many MW a plant can give in each hour of the next days, and why.

**To do**
- Outage records per plant: from, until, available MW, reason (maintenance, fault, water, other), note; audit log.
- `availability(session, plant, day)` → 24 values in MW; overlapping records: the lowest counts.
- Shown on the plant page and in its chart; entry in a drawer; list of coming and past records.

**Done when:** check clean; tests for part hours, overlap and an open end; pushed.

**Out of scope:** EAK sending (phase 6), forced shutdown from the market.
