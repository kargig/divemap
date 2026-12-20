#!/bin/bash
set -euo pipefail

ROOT="${DIVEMAP_ROOT:-/opt/divemap}"
SRC="$ROOT/src"
BACKUP_ENV="$ROOT/.divemap_backups"
COMPOSE=(docker compose --project-directory "$SRC" -f "$SRC/compose.prod.yml" --env-file "$ROOT/.env")
STAMP=$(date -u +%F)
WORKDIR=$(mktemp -d)
DUMP="$WORKDIR/divemap-$STAMP.sql"
GZ="$DUMP.gz"
STATUS=fail
PROXY_PID=""
FLYCTL=""
MACHINE_ID=""
AUTOSTOP_DISABLED=0

set -a
# shellcheck disable=SC1091
source "$ROOT/.env"
set +a
MAILTO_ADDR="${MAILTO:-root}"
FLY_DB_APP="${FLY_DB_APP:-divemap-db}"

notify_dump() {
  local subject="$1"
  local body="$2"
  if [ -n "${AWS_ACCESS_KEY_ID:-}" ] && [ -n "${AWS_SECRET_ACCESS_KEY:-}" ] && [ -n "${AWS_SES_FROM_EMAIL:-}" ] && [ -x "$ROOT/venv/bin/python" ]; then
    if "$ROOT/venv/bin/python" - "$MAILTO_ADDR" "$subject" "$body" <<'PY'
import os, sys, boto3

to_addr, subject, body = sys.argv[1], sys.argv[2], sys.argv[3]
client = boto3.client(
    "ses",
    region_name=os.environ.get("AWS_REGION") or "eu-central-1",
    aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"],
    aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"],
)
client.send_email(
    Source=os.environ["AWS_SES_FROM_EMAIL"],
    Destination={"ToAddresses": [to_addr]},
    Message={
        "Subject": {"Data": subject, "Charset": "UTF-8"},
        "Body": {"Text": {"Data": body, "Charset": "UTF-8"}},
    },
)
PY
    then
      return 0
    fi
  fi
  printf '%s\n' "$body" | mail -s "$subject" "$MAILTO_ADDR" || true
}

cleanup() {
  if [ -n "$PROXY_PID" ]; then
    kill "$PROXY_PID" >/dev/null 2>&1 || true
  fi
  if [ "$AUTOSTOP_DISABLED" = 1 ] && [ -n "$FLYCTL" ] && [ -n "$MACHINE_ID" ]; then
    "$FLYCTL" machine update "$MACHINE_ID" -a "$FLY_DB_APP" --autostop=stop --yes >/dev/null || true
  fi
  rm -rf "$WORKDIR"
  if [ "$STATUS" = ok ]; then
    notify_dump "divemap dump ok $STAMP" "divemap dump $STAMP succeeded"
  else
    notify_dump "divemap dump FAILED $STAMP" "divemap dump $STAMP failed"
  fi
}
trap cleanup EXIT

if [ ! -f "$BACKUP_ENV" ]; then
  echo "missing $BACKUP_ENV" >&2
  exit 1
fi
set -a
# shellcheck disable=SC1090
source "$BACKUP_ENV"
set +a

"${COMPOSE[@]}" exec -T db mysqldump \
  -u"$MYSQL_USER" -p"$MYSQL_PASSWORD" \
  --single-transaction --routines --triggers --databases "${MYSQL_DATABASE:-divemap}" > "$DUMP"
gzip -c "$DUMP" > "$GZ"

"$ROOT/venv/bin/python" - "$GZ" "$STAMP" <<'PY'
import os, sys, datetime
import boto3

path, stamp = sys.argv[1], sys.argv[2]
for required in ("URL", "ACCESS_KEY", "SECRET_ACCESS_KEY"):
    if not os.environ.get(required):
        raise SystemExit(f"missing {required} in backup credentials")
bucket = os.environ.get("BACKUP_BUCKET_NAME") or "divemap-backups"
key = f"db-backups/daily/divemap-{stamp}.sql.gz"
client = boto3.client(
    "s3",
    endpoint_url=os.environ["URL"].rstrip("/"),
    aws_access_key_id=os.environ["ACCESS_KEY"],
    aws_secret_access_key=os.environ["SECRET_ACCESS_KEY"],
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

if [ -x /usr/local/bin/flyctl ]; then
  FLYCTL=/usr/local/bin/flyctl
elif command -v flyctl >/dev/null 2>&1; then
  FLYCTL=$(command -v flyctl)
else
  echo "flyctl is required on the primary host to restore the Fly standby" >&2
  exit 1
fi
if [ ! -f "$ROOT/fly.token" ]; then
  echo "missing $ROOT/fly.token" >&2
  exit 1
fi
export FLY_API_TOKEN
FLY_API_TOKEN=$(cat "$ROOT/fly.token")
MACHINE_ID=$("$FLYCTL" machines list -a "$FLY_DB_APP" --json | "$ROOT/venv/bin/python" -c 'import json,sys; machines=json.load(sys.stdin); assert machines, "no Fly DB machine"; print(machines[0]["id"])')
"$FLYCTL" machine start "$MACHINE_ID" -a "$FLY_DB_APP" >/dev/null || true
# flyctl proxy traffic does not count as Fly Proxy activity, so autostop can
# shut MySQL down mid-restore unless autostop is paused for the dump window.
"$FLYCTL" machine update "$MACHINE_ID" -a "$FLY_DB_APP" --autostop=off --yes >/dev/null
AUTOSTOP_DISABLED=1
FLY_HOST=127.0.0.1
FLY_PORT=13306
"$FLYCTL" proxy "$FLY_PORT:3306" -a "$FLY_DB_APP" --bind-addr 127.0.0.1 >/tmp/divemap-fly-proxy.log 2>&1 &
PROXY_PID=$!
FLY_MYSQL_READY=0
for i in $(seq 1 40); do
  if mysqladmin ping -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD" --silent; then
    FLY_MYSQL_READY=1
    break
  fi
  sleep 1
done
if [ "$FLY_MYSQL_READY" != 1 ]; then
  echo "Fly MySQL did not become ready for restore" >&2
  exit 1
fi
mysql -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD" \
  -e "SET GLOBAL super_read_only=OFF; SET GLOBAL read_only=OFF;"
gunzip -c "$GZ" | mysql -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD"
mysql -h "$FLY_HOST" -P "$FLY_PORT" -u root -p"$FLY_MYSQL_ROOT_PASSWORD" \
  -e "SET GLOBAL read_only=ON; SET GLOBAL super_read_only=ON;"

STATUS=ok
