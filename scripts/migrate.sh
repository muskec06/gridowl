#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# migrate.sh            upgrade the database in GRIDOWL_DATABASE_URL to the newest revision
# migrate.sh new "msg"  write the next numbered revision from the model changes
set -euo pipefail
cd "$(dirname "$0")/../backend"
if [ "${1:-}" = new ]; then
  db=$(mktemp -d)/new.db
  export GRIDOWL_DATABASE_URL="sqlite:///$db"
  uv run --no-sync python -m gridowl.migrate
  next=$(printf '%04d' $(($(find gridowl/migrations/versions -name '0*.py' | wc -l) + 1)))
  uv run --no-sync alembic revision --autogenerate --rev-id "$next" -m "$2"
  uv run --no-sync ruff format --quiet gridowl/migrations
  uv run --no-sync ruff check --quiet --fix gridowl/migrations
else
  uv run --no-sync python -m gridowl.migrate
fi
