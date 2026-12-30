#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Docs check for now; phase-0/01 adds ruff, pyright and tests. Logs in /tmp/check-*.log.
set -uo pipefail
cd "$(dirname "$0")/.."
fail=0
step() {  # name, command...
  local name=$1; shift
  local log=/tmp/check-$name.log
  if "$@" >"$log" 2>&1; then echo "$name: ok ($(tail -1 "$log" | cut -c1-80))"
  else echo "$name: FAIL ($log)"; grep -v '^\s*$' "$log" | head -20; fail=1; fi
}
step docs python3 scripts/check_docs.py
if [ "$fail" = 0 ]; then echo "check: OK"; else echo "check: FAIL"; fi
exit "$fail"
