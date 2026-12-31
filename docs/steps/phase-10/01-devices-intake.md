# 01 — Devices and intake

**Goal:** A gateway on site delivers readings to gridowl, and nothing it does wrong spoils what is stored.
Read: docs/integrations/field-gateways.md (Path), `core/secrets.py`, `core/ratelimit*`, `sim/app.py`.

**To do**
- Module `field`: gateway (organization, site, name, last seen), its key shown once, stored only as a hash, renewed and withdrawn by an admin; channels (gateway, name sent by the device, quantity, unit, multiplier) tied to a meter or plant.
- `POST /api/field/v1/readings`: batches with a version, UTC times, several channels; the same reading twice is one; late ones are taken; every reading gets an answer (stored, known, refused and why). Unknown channels are kept aside and offered for naming.
- A clock off by more than a minute is shown and its batch is not a source of hours; limits on batch size, age and rate.
- Raw values with a retention time (default 90 days), removed by a job.
- `sim/field`: a site with analysers and a gateway that can lose its line, repeat, send late, have a wrong clock, reset a counter, get a new meter.
- Settings > Gateways: list, key, channels, last contact.

**Done when:** check clean; every fault of the simulator has a test; screenshots in both themes; pushed.

**Out of scope:** hours from counters; a real device; writing to a device.
