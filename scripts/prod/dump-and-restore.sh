#!/bin/bash
set -euo pipefail

ROOT="${DIVEMAP_ROOT:-/opt/divemap}"
SRC="$ROOT/src"
COMPOSE=(docker compose --project-directory "$SRC" -f "$SRC/compose.prod.yml" --env-file "$ROOT/.env")
STAMP=$(date -u +%F)
WORKDIR=$(mktemp -d)
DUMP="$WORKDIR/divemap-$STAMP.sql"
GZ="$DUMP.gz"
STATUS=fail
PROXY_PID=""

set -a
# shellcheck disable=SC1091
source "$ROOT/.env"
set +a
MAILTO_ADDR="${MAILTO:-root}"
FLY_DB_APP="${FLY_DB_APP:-divemap-db}"

cleanup() {
  if [ -n "$PROXY_PID" ]; then
    kill "$PROXY_PID" >/dev/null 2>&1 || true
  fi
  rm -rf "$WORKDIR"
  if [ "$STATUS" = ok ]; then
    printf 'divemap dump %s succeeded\n' "$STAMP" | mail -s "divemap dump ok $STAMP" "$MAILTO_ADDR" || true
  else
    printf 'divemap dump %s failed\n' "$STAMP" | mail -s "divemap dump FAILED $STAMP" "$MAILTO_ADDR" || true
  fi
}
trap cleanup EXIT

"${COMPOSE[@]}" exec -T db mysqldump \
  -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" \
  --single-transaction --routines --triggers --databases "${MYSQL_DATABASE:-divemap}" > "$DUMP"
gzip -c "$DUMP" > "$GZ"

"$ROOT/venv/bin/python" - "$GZ" "$STAMP" <<'PY'
import os, sys, datetime
import boto3

path, stamp = sys.argv[1], sys.argv[2]
bucket = os.environ["R2_BUCKET_NAME"]
key = f"db-backups/daily/divemap-{stamp}.sql.gz"
client = boto3.client(
    "s3",
    endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
    aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
    region_name="auto",
)
client.upload_file(path, bucket, key)
cutoff = datetime.date.fromisoformat(stamp) - datetime.timedelta(days=14)
prefix = "db-backups/daily/"
paginator = client.get_paginator("list_objects_v2")
for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
    for obj in page.get("Contents", []):
        name = obj["Key"].rsplit("/", 1)[-1]
        if not name.startswith("divemap-") or not name.endswith(".sql.gz"):
            continue
        day = name[len("divemap-"):-len(".sql.gz")]
        try:
            dump_day = datetime.date.fromisoformat(day)
        except ValueError:
            continue
        if dump_day < cutoff:
            client.delete_object(Bucket=bucket, Key=obj["Key"])
PY

if [ ! -x /usr/local/bin/flyctl ] && ! command -v flyctl >/dev/null 2>&1; then
  echo "flyctl is required on the primary host to restore the Fly standby" >&2
  exit 1
fi
if [ ! -f "$ROOT/fly.token" ]; then
  echo "missing $ROOT/fly.token" >&2
  exit 1
fi
export FLY_API_TOKEN
FLY_API_TOKEN=$(cat "$ROOT/fly.token")
FLY_HOST=127.0.0.1
FLY_PORT=13306
flyctl proxy "$FLY_PORT:3306" -a "$FLY_DB_APP" --bind-addr 127.0.0.1 >/tmp/divemap-fly-proxy.log 2>&1 &
PROXY_PID=$!
for i in $(seq 1 20); do
  if mysqladmin ping -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD" --silent; then
    break
  fi
  sleep 1
done
mysql -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD" \
  -e "SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;"
gunzip -c "$GZ" | mysql -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD"
mysql -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD" \
  -e "SET GLOBAL read_only=ON; SET GLOBAL super_read_only=ON;"

STATUS=ok
