# 03 — Schedules and the KGÜP step

**Goal:** Plants have a daily plan, and the daily loop ends with the KGÜP file.
Read: docs/integrations/tpys-dgp.md, D-015, D-043, D-044.

**To do**
- Plan of a plant for a delivery day: versions as in `offers`, started by hand, from yesterday or from availability; never above the available power.
- KGÜP file from an approved plan; the supplier's file from the approved offer exists already.
- Today: step "KGÜP file made" with its own target time, for consumption units and for plants with `schedule_notification`.

**Done when:** check clean; tests for the limit and for both kinds of unit; page check; pushed.

**Out of scope:** sending, EAK, generation forecast.
Needed from the owner: an empty template of the KGÜP screen (the layout is assumed until then).
