#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Start the image with a new database as a server would, and ask it. Leaves nothing behind.
# image_check.sh            build the image first
# image_check.sh --built    use the image that is there
set -euo pipefail
cd "$(dirname "$0")/.."
[ "${1:-}" = --built ] || docker build -q -t gridowl . >/dev/null
export GRIDOWL_PORT=8790 GRIDOWL_NETWORK=172.30.78
GRIDOWL_DB_PASSWORD=$(openssl rand -hex 24)
GRIDOWL_SECRET_KEY=$(docker run --rm gridowl python -m gridowl.core.secrets)
password=$(openssl rand -hex 12)
export GRIDOWL_DB_PASSWORD GRIDOWL_SECRET_KEY
compose() { docker compose -p gridowl-check -f deploy/compose.yaml "$@"; }
finish() {
  local code=$?
  [ "$code" = 0 ] || compose logs --tail 30
  compose down -v -t 20 >/dev/null 2>&1
  [ "$code" = 0 ] && echo "image: OK" || echo "image: FAIL"
}
trap finish EXIT

if docker run --rm gridowl >/tmp/image-refused.log 2>&1; then echo "started without settings"; exit 1; fi
grep -q GRIDOWL_SECRET_KEY /tmp/image-refused.log && echo "refused: ok"
compose up -d --no-build --wait --wait-timeout 90 >/tmp/image-up.log 2>&1 || { tail -5 /tmp/image-up.log; exit 1; }
app=http://127.0.0.1:$GRIDOWL_PORT
curl -sf "$app/api/health"; echo
curl -sf "$app/" | grep -q '<div id="root"' && echo "user interface: ok"
[ "$(compose exec -T app id -u)" = 10001 ] && echo "not root: ok"
compose exec -T -e GRIDOWL_ADMIN_EMAIL=admin@example.com -e GRIDOWL_ADMIN_PASSWORD="$password" \
  -e GRIDOWL_ORGANIZATION=Check app python -m gridowl.seed
curl -sf -i -H 'Content-Type: application/json' "$app/api/login" \
  -d "{\"email\":\"admin@example.com\",\"password\":\"$password\"}" | grep -qi 'set-cookie:.*; secure' \
  && echo "sign-in: ok"
curl -s -H 'X-Forwarded-For: 203.0.113.7' -H 'Content-Type: application/json' -o /dev/null \
  "$app/api/login" -d '{"email":"nobody@example.com","password":"wrong"}'
compose logs app | grep -q 'refused from 203.0.113.7'  && echo "client address from the web server in front: ok"
# a backup goes into a new database
compose exec -T app python -m gridowl.backup create >/dev/null
file=$(compose exec -T app sh -c 'ls /backups/*.backup | tail -1')
compose exec -T db createdb -U gridowl restored
restore() {
  compose exec -T -e GRIDOWL_DATABASE_URL="postgresql+pg8000://gridowl:$GRIDOWL_DB_PASSWORD@db/$1" \
    -e GRIDOWL_MODEL_DIR=/tmp/models app python -m gridowl.backup restore "$file" 2>&1
}
restore restored | tail -1
[ "$(compose exec -T db psql -U gridowl -d restored -Atc 'select email from user_account')" = admin@example.com ] \
  && echo "backup put back: ok"
if restore gridowl >/tmp/image-restore.log; then echo "overwrote a database"; exit 1; fi
grep -q "not empty" /tmp/image-restore.log && echo "full database left alone: ok"
# the database goes away and comes back
compose stop -t 5 db >/dev/null 2>&1
[ "$(curl -s -o /dev/null -w '%{http_code}' "$app/api/health")" = 503 ] && echo "database away: noticed"
compose start db >/dev/null 2>&1
curl -sf --retry 20 --retry-delay 1 --retry-all-errors -o /dev/null "$app/api/health" && echo "database back: ok"
