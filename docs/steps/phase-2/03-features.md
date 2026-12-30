# 03 — Feature builder

**Goal:** One function turns "issue time T, delivery days" into the model's inputs, using only what was known at T.
Read the "Design" section of docs/forecasting.md.

**To do**
- `metering/service.py`: portfolio series as known at T (versions by `received_at`), with the share of filled hours. Imported history has no real arrival time: use hour + arrival time of the meter for it.
- `forecast/features.py`: the feature list of docs/forecasting.md as one table of 24 rows per delivery day; the same code for training and issue.
- Hash of the inputs; feature list as a versioned constant.
- Leak test: changing any reading, weather issue or archive hour after T changes no feature.

**Done when:** check clean; leak test; three years of features for the demo portfolio in under 30 s; pushed.

**Out of scope:** training.
