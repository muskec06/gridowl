#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Lint, types and fast tests. One summary line per check; logs in /tmp/check-*.log.
set -uo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
names=()
step() {  # name, directory, command...   (steps run at the same time)
  local name=$1 dir=$2; shift 2
  names+=("$name")
  ( (cd "$dir" && "$@") >"/tmp/check-$name.log" 2>&1; echo $? >"$tmp/$name" ) &
}
run="uv run --frozen --no-sync"
step docs . python3 scripts/check_docs.py
step headers . python3 scripts/check_headers.py
step ruff backend $run ruff check --quiet . ../scripts ../sim
step format backend $run ruff format --check . ../scripts ../sim
step pyright backend $run pyright
step pytest backend $run pytest -q -n 3 --dist loadfile
step oxlint frontend npm run -s lint
step tsc frontend npm run -s types
step vitest frontend npm run -s test
step build frontend npm run -s build -- --outDir ../out/check-build --emptyOutDir
wait

fail=0
for name in "${names[@]}"; do
  log=/tmp/check-$name.log
  lines=$(sed 's/\x1b\[[0-9;]*m//g' "$log" | grep -vE '^\s*$|UV_NATIVE_TLS')
  if [ "$(cat "$tmp/$name")" = 0 ]; then echo "$name: ok ($(tail -1 <<<"$lines" | sed 's/^ *//' | cut -c1-80))"
  else echo "$name: FAIL ($log)"; head -20 <<<"$lines"; fail=1; fi
done
if [ "$fail" = 0 ]; then echo "check: OK"; else echo "check: FAIL"; fi
exit "$fail"
