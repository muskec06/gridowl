# 02 — Holiday calendar

**Goal:** Each day has a day type the model can use, and the owner can correct it.
Grep "Holiday" in docs/forecasting.md.

**To do**
- `forecast/calendar.py`: fixed public holidays from rules; the two religious holidays as dated periods, built in for the published years (2020–2027).
- Day types: normal, eve, first day, other holiday day, fixed holiday; plus bridge day (working day between a holiday and a weekend).
- `Holiday` table per organization (day, type, name) with the seeded calendar as default; API and a Settings tab to add, change and restore.
- Service: `day_types(session, organization, first, last)`.

**Done when:** check clean; tests against known years; screenshot of the tab; pushed.

**Out of scope:** school holidays, regional days.
