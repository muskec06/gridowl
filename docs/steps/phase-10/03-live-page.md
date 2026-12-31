# 03 — Live page

**Goal:** What happens on site is seen in minutes.
Read: docs/ui.md, handoffs of 01–02, `notify/events.py`.

**To do**
- Page: power, voltage, power factor of every measured point, its last hours, state and last contact of the gateways.
- Reactive share of the month, inductive and capacitive, against limits with a source and a first day (`market/parameters.py`).
- Notifications: gateway silent, plant stands still in daylight, reactive limit near.

Note: one search did not find an official text for the reactive limits. Look for the EPDK decision on
tariff procedures; without it the limits are marked `assumed`, never given a source.

**Done when:** check clean; tests; screenshots in both themes and on a phone; pushed.

**Out of scope:** general monitoring; switching anything.
