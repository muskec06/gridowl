# 05 — Simulators and demo data (gate)

**Goal:** Everything later phases need to develop without real systems.

**To do**
- `sim/demo/`: deterministic generators (seeded) for
  - five consumption meters of a commercial site portfolio: daily profile with an open/close step, temperature U-shape (heating and cooling), yearly growth, holidays, noise, occasional late meters;
  - one run-of-river hydro plant (seasonal flow, outages);
  - one solar plant (clear-sky shape × cloud factor);
  - matching hourly weather (temperature, humidity, wind, radiation, cloud) as "archive" and a noisier "forecast".
- `sim/aril/`: FastAPI app that implements the Aril endpoints in docs/integrations/aril-osos.md over the demo data (token expiry, 401, paging).
- Writers for the monthly meter Excel format in docs/integrations/meter-excel.md.
- `connectors/base.py`: the interfaces named in docs/PROJECT.md section 4 (signatures only).
- `scripts/demo.sh`: create database, seed organization + admin, write demo files to `out/demo/`, start simulator and app.
- Gate: run the demo once, record what works in the handoff note; write the step files of phase 1 from docs/PROJECT.md section 7 and its table in STATUS; move the phase 0 table to docs/history/phase-0.md; phase-end report.

**Done when:** check clean; `bash scripts/demo.sh` serves the shell with a logged-in admin and the simulator answers a token + subscriptions call; pushed.

**Out of scope:** real connectors, storing readings (phase 1), GÖP/TPYS simulators (their phases).
