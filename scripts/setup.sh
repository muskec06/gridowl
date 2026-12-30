#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Install dependencies. Idempotent; run at the start of every session. Detail in /tmp/setup.log.
set -uo pipefail
cd "$(dirname "$0")/.."
log=/tmp/setup.log
: >"$log"
fail=0
step() {  # name, directory, command...
  local name=$1 dir=$2; shift 2
  if (cd "$dir" && "$@") >>"$log" 2>&1; then echo "$name: ok"
  else echo "$name: FAIL ($log)"; tail -5 "$log"; fail=1; fi
}
command -v uv >/dev/null || step uv . python3 -m pip install --user uv
step backend backend uv sync --frozen
if [ -f frontend/package-lock.json ]; then step frontend frontend npm ci --no-audit --no-fund; fi
exit "$fail"
