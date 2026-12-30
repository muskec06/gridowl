# 01 — Master data

**Goal:** Organizations' sites, meters, plants and settlement units can be entered, listed and edited.

**To do**
- `metering/models.py`: Party (license owner: name, code), Site (name, latitude, longitude), SettlementUnit (UEVÇB: name, code, direction), Meter (kind: consumption | generation, portal id, serial, multiplier, site, settlement unit, source: excel | aril, active), Plant (meter, technology: hydro | solar, license type, installed MW, `schedule_notification` off by default for unlicensed plants, D-015), PortfolioMembership (party/unit → organization, valid from/to; the aggregator case).
- `service.py` + `api.py`: list, detail, create, update; organization scoping; operators write, viewers read; every write in the audit log with before/after.
- DataTable component (sort, text filter, column picker, CSV/Excel export, sticky header, keyboard) and Drawer; Meters list and detail page, create/edit form.
- Command palette (Ctrl+K): pages and "go to day".
- Demo seed: the five demo meters and the two plants (names from `sim/demo`).

**Done when:** check clean; page checks for list, detail and form in both themes; pushed.

**Out of scope:** readings, imports, charts.
