# 05 — Backtest

**Goal:** Know the error before trusting the forecast.

**To do**
- `forecast/backtest.py`: walk through issue days, monthly retraining, features as known at each issue time; ensemble with bias correction.
- Baselines: lag 48 h, lag 168 h, 7-day mean of the same hour.
- Metrics: hourly MAPE, daily MAPE, bias, by hour of day, by day type; stored per run, printed as a table by `scripts/backtest.py`.
- CI job on demo data with a short window (under 3 minutes): at least 35 % better than lag 48.

**Done when:** check clean; CI gate green; the numbers in the handoff note; pushed.

**Out of scope:** the owner's data (needs `data/private/`), pages.
