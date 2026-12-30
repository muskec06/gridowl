#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Demo on localhost: database, demo admin, demo files, simulators (8100, mail 8125) and the app (8000).
# demo.sh          start and keep running until Ctrl+C
# demo.sh --check  start, make one call to the app and the simulator, stop
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
demo=$root/out/demo
mkdir -p "$demo"
export PYTHONPATH=$root
export GRIDOWL_DATABASE_URL=sqlite:///$demo/gridowl.db
export GRIDOWL_MODEL_DIR=$demo/models
# the password is made here, on first use, and is never in the repository
[ -f "$demo/password" ] || (umask 077; python3 -c 'import secrets; print(secrets.token_urlsafe(12))' >"$demo/password")
export GRIDOWL_ADMIN_EMAIL=demo@example.com GRIDOWL_ORGANIZATION="Demo Enerji"
GRIDOWL_ADMIN_PASSWORD=$(cat "$demo/password")
export GRIDOWL_ADMIN_PASSWORD
run="uv run --quiet --frozen --no-sync --project backend"

[ -f "$demo/secret_key" ] || (umask 077; $run python -m gridowl.core.secrets >"$demo/secret_key")
GRIDOWL_SECRET_KEY=$(cat "$demo/secret_key")
export GRIDOWL_SECRET_KEY
$run python -m gridowl.migrate
$run python -m gridowl.seed
$run python -m sim.demo.seed
$run python -m sim.demo "$demo/meters" 14
(cd frontend && npm run -s build >"$demo/build.log" 2>&1) || { tail "$demo/build.log"; exit 1; }

pids=()
trap 'kill "${pids[@]}" 2>/dev/null || true' EXIT
backend/.venv/bin/uvicorn --factory sim.app:create_app --port 8100 --log-level warning & pids+=($!)
curl -sf --retry 30 --retry-delay 1 --retry-connrefused -o /dev/null http://127.0.0.1:8100/docs
$run python -m sim.demo.load "$demo/meters"
backend/.venv/bin/uvicorn --factory gridowl.app:create_app --port 8000 --log-level warning & pids+=($!)
curl -sf --retry 30 --retry-delay 1 --retry-connrefused -o /dev/null http://127.0.0.1:8000/api/health
echo "app:        http://127.0.0.1:8000  ($GRIDOWL_ADMIN_EMAIL, password in out/demo/password)"
echo "simulators: http://127.0.0.1:8100/portal-a and /portal-b, sent mail at /mail/messages"
if [ "${1:-}" = --check ]; then $run python scripts/demo_check.py; else wait; fi
