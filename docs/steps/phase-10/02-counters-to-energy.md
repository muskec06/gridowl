# 02 — Counters to energy

**Goal:** Counters become hours that can stand where OSOS is late.
Read: docs/integrations/field-gateways.md, `metering/readings.py`, `metering/filling*`, handoff of 01.

**To do**
- Quarter hours and hours from counter differences; the counter at the border is interpolated only between readings close to it; a longer gap keeps its sum and marks its hours estimated.
- Reset, overflow and change of meter: no negative and no huge hour; the event is recorded.
- Multipliers of current and voltage transformers with their first day.
- Quality `field`: before the previous-day rule, replaced by any OSOS reading, history kept.
- Per day and meter the difference to OSOS, with a limit that is told.

**Done when:** check clean; faults of `sim/field` end in right sums; pushed.

**Out of scope:** the live page; forecast.
