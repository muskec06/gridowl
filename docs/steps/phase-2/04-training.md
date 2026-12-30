# 04 — Training and model registry

**Goal:** A model is trained on request or monthly and can be traced to its data.

**To do**
- Dependency LightGBM (MIT; record it and what its wheel ships in docs/licenses.md).
- `forecast/training.py`: three members (docs/forecasting.md), expanding window, filled and missing hours excluded from the targets, fixed seed, one thread setting.
- `ForecastModel` table: portfolio (settlement unit), version, trained at, data range, feature list version, metrics, native text models in a file store under a configured folder with their hash.
- Job kind `forecast-train` (first of the month, 04:10); the newest good model is active, an older one can be made active (audit row).

**Done when:** check clean; the same data gives the same model hash; a small training run in tests under 5 s; pushed.

**Out of scope:** hyperparameter search, per-meter models.
