# 03 — Meter Excel import

**Goal:** Monthly workbooks of any number of meters are imported from the Meters page.

Read docs/integrations/meter-excel.md.

**To do**
- `connectors/meter_excel.py`: parser (file name → month and meter id, Turkish and English headers and month names, kWh → MWh); clear error per file.
- "Not arrived yet" rule: trailing zeros of a meter, and zeros where the other meters of the import have data, are not stored.
- API: multipart upload of several files → preview (per file: meter, month, hours new / changed / not arrived, problems) → confirm; unknown meter ids are reported, not created.
- FileDrop component; import drawer on the Meters page with the preview table.
- Tests with files from `sim/demo/excel.py`; importing twice changes nothing.

**Done when:** check clean; page check: drop files → preview → confirm; pushed.

**Out of scope:** portal web service, automatic folders.
