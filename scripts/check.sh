#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Lint, types and fast tests. One summary line per check; logs in /tmp/check-*.log.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
step() {  # name, directory, command...
  local name=$1 dir=$2; shift 2
  local log=/tmp/check-$name.log
  if (cd "$dir" && "$@") >"$log" 2>&1; then echo "$name: ok ($(grep -vE '^\s*$|UV_NATIVE_TLS' "$log" | tail -1 | cut -c1-80))"
  else echo "$name: FAIL ($log)"; grep -vE '^\s*$|UV_NATIVE_TLS' "$log" | head -20; fail=1; fi
}
run="uv run --frozen --no-sync"
step docs . python3 scripts/check_docs.py
step headers . python3 scripts/check_headers.py
step ruff backend $run ruff check --quiet . ../scripts ../sim
step format backend $run ruff format --check . ../scripts ../sim
step pyright backend $run pyright
step pytest backend $run pytest -q
if [ "$fail" = 0 ]; then echo "check: OK"; else echo "check: FAIL"; fi
exit "$fail"
