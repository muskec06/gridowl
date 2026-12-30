#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Replay the daily forecast over past days; arguments: see scripts/backtest.py
set -euo pipefail
cd "$(dirname "$0")/.."
export PYTHONPATH=$PWD
exec uv run --quiet --frozen --no-sync --project backend python scripts/backtest.py "$@"
