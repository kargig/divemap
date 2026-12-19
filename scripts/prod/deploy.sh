#!/bin/bash
set -euo pipefail

ROOT="${DIVEMAP_ROOT:-/opt/divemap}"
SRC="$ROOT/src"
LOCK="$ROOT/deploy.lock"
SHA_FILE="$ROOT/DEPLOYED_SHA"
COMPOSE=(docker compose --project-directory "$SRC" -f "$SRC/compose.prod.yml" --env-file "$ROOT/.env")
TARGET_REF="${1:-origin/main}"

if [ "$(id -u)" -ne 0 ]; then
  echo "deploy.sh must run as root" >&2
  exit 1
fi

exec 9>"$LOCK"
if ! flock -n 9; then
  echo "another deploy is already in progress" >&2
  exit 1
fi

if [ ! -d "$SRC/.git" ]; then
  echo "missing git checkout at $SRC" >&2
  exit 1
fi

if [ ! -f "$ROOT/.env" ] || [ ! -f "$ROOT/frontend.env" ]; then
  echo "missing $ROOT/.env or $ROOT/frontend.env" >&2
  exit 1
fi

PREV_SHA=""
if [ -f "$SHA_FILE" ]; then
  PREV_SHA=$(cat "$SHA_FILE")
fi

cd "$SRC"
git fetch --prune origin
if [ "$TARGET_REF" = "origin/main" ]; then
  git checkout --force origin/main
else
  git checkout --force "$TARGET_REF"
fi
NEW_SHA=$(git rev-parse HEAD)

docker run --rm \
  -v "$SRC":/src \
  -v "$ROOT/frontend.env":/src/frontend/.env.production:ro \
  -w /src \
  node:22-bookworm \
  bash -lc 'cd frontend && npm ci && npm run build:with-compression && cd /src && rm -rf nginx/frontend-build && mkdir -p nginx/frontend-build && cp -a frontend/dist/. nginx/frontend-build/'

"${COMPOSE[@]}" build backend nginx
"${COMPOSE[@]}" up -d db
"${COMPOSE[@]}" up -d --no-deps backend nginx

ok=0
for i in $(seq 1 30); do
  if "${COMPOSE[@]}" exec -T nginx curl -fsS http://127.0.0.1:8000/nginx-health >/dev/null \
    && "${COMPOSE[@]}" exec -T backend python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"; then
    ok=1
    break
  fi
  sleep 2
done

if [ "$ok" -ne 1 ]; then
  echo "health checks failed for $NEW_SHA" >&2
  if [ -n "$PREV_SHA" ]; then
    echo "rolling back to $PREV_SHA" >&2
    git checkout --force "$PREV_SHA"
    docker run --rm \
      -v "$SRC":/src \
      -v "$ROOT/frontend.env":/src/frontend/.env.production:ro \
      -w /src \
      node:22-bookworm \
      bash -lc 'cd frontend && npm ci && npm run build:with-compression && cd /src && rm -rf nginx/frontend-build && mkdir -p nginx/frontend-build && cp -a frontend/dist/. nginx/frontend-build/'
    "${COMPOSE[@]}" build backend nginx
    "${COMPOSE[@]}" up -d --no-deps backend nginx
  fi
  exit 1
fi

printf '%s\n' "$NEW_SHA" > "$SHA_FILE"
docker image prune -f
echo "deployed $NEW_SHA"
