#!/usr/bin/env bash
# SPDX-License-Identifier: LicenseRef-gridowl-Proprietary
# Copyright (C) 2026 Mustafa Keceli
# Walk through docs/install.md on a fresh copy of the last commit, with the guide's own commands.
# Needs Docker and an unused compose project "gridowl". Leaves nothing behind.
# guide_check.sh              build the image as the guide says
# guide_check.sh --built      use the image that is there
# guide_check.sh --browser    also HTTPS and the way to the first offer, in a browser
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
built= browser=
for option in "$@"; do
  case $option in --built) built=1 ;; --browser) browser=1 ;; *) exit 2 ;; esac
done
if [ -n "$(docker volume ls -q -f name=^gridowl_)$(docker ps -aq -f name=^gridowl-)" ]; then
  echo "guide: a gridowl is installed here; not touched"
  exit 1
fi
place=$(mktemp -d)
log=$place/log
finish() {
  local code=$?
  [ "$code" = 0 ] || { tail -20 "$log"; docker compose logs --tail 20 app 2>/dev/null || true; }
  docker rm -f gridowl-guide-caddy >/dev/null 2>&1 || true
  docker compose down -v -t 20 >/dev/null 2>&1 || true
  docker run --rm --user 0 -v "$place:/place" gridowl rm -rf /place/backups 2>/dev/null || true
  cd / && rm -rf "$place"
  [ "$code" = 0 ] && echo "guide: OK" || echo "guide: FAIL"
}
trap finish EXIT

git clone -q "$root" "$place/gridowl"
cp "$root/docs/install.md" "$place/guide.md"
cd "$place/gridowl/deploy"

# the block of that name, with this place for the folders of the guide
step() {
  local text
  text=$(awk -v name="$1" '$0 == "```bash " name {on=1; next} /^```/ {on=0} on' "$place/guide.md")
  [ -n "$text" ] || { echo "guide: no block $1"; exit 1; }
  text=${text//\/srv\/gridowl-backups/$place\/backups}
  text=${text//FILE/${2:-FILE}}
  if [ -n "$built" ]; then
    text=${text// --build/ --no-build}
    text=$(grep -v 'docker build' <<<"$text")
  fi
  echo "== $1" >>"$log"
  bash -euo pipefail -c "$text" 2>&1 </dev/null | tee -a "$log" >"$place/said"
  echo "$1: ok"
}

step secrets
step backups
step start
grep -q '"status":"ok"' "$place/said"
step organization
token=$(sed -n 's/.*welcome#//p' "$place/said")
[ -n "$token" ]

if [ -n "$browser" ]; then
  # the guide's own file; the certificate is home-made here, for a name that is not on the network
  awk '$0 == "```caddy" {on=1; next} /^```/ {on=0} on' "$place/guide.md" |
    sed 's/^}/    tls internal\n}/' >"$place/Caddyfile"
  docker run -d --name gridowl-guide-caddy --network host \
    -v "$place/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2 >>"$log" 2>&1
  (cd "$root/backend" && PYTHONPATH=.. uv run --no-sync python -m sim.demo "$place/books" 2 >>"$log" 2>&1)
  (cd "$root/frontend" && NO_PROXY="${NO_PROXY:-},gridowl.example" no_proxy="${NO_PROXY:-},gridowl.example" GUIDE_TOKEN=$token GUIDE_BOOKS=$place/books \
    npx playwright test --config playwright.guide.ts --trace off) >>"$log" 2>&1
  echo "first offer in the browser: ok"
fi

count() { docker compose exec -T db psql -U gridowl -d gridowl -Atc "select count(*) from $1"; }
people=$(count user_account) offers=$(count offer)
step backup
file=$(grep -m1 -o '/backups/[^ ]*' "$place/said") # the one just made
docker compose exec -T db psql -q -U gridowl -d gridowl -c "update organization set name = 'Changed'"
step restore "$file"
[ "$(count "organization where name = 'My Company'")" = 1 ]
[ "$(count user_account) $(count offer)" = "$people $offers" ]
step drop
step update
grep -q 'up.to.date' "$place/said"
