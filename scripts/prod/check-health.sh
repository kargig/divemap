#!/bin/bash
set -euo pipefail

ROOT="${DIVEMAP_ROOT:-/opt/divemap}"
SRC="$ROOT/src"
COMPOSE=(docker compose --project-directory "$SRC" -f "$SRC/compose.prod.yml" --env-file "$ROOT/.env")
STAMP_FILE="$ROOT/last-health-ok"

"${COMPOSE[@]}" exec -T db bash -lc 'mysqladmin ping -h 127.0.0.1 -uroot -p"$MYSQL_ROOT_PASSWORD" --silent'
"${COMPOSE[@]}" exec -T backend python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
"${COMPOSE[@]}" exec -T nginx curl -fsS http://127.0.0.1:8000/nginx-health >/dev/null
"${COMPOSE[@]}" ps --status running --services | grep -qx cloudflared
date -u +%FT%TZ > "$STAMP_FILE"
