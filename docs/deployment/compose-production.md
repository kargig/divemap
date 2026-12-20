# Compose production deploy

The Compose host is the writable primary. Fly is a read-only standby.

Host identity stays off git. Set these in the operator environment or `$DIVEMAP_ROOT/.env`:

- `DEPLOY_SSH_HOST`
- `DIVEMAP_ROOT` (default `/opt/divemap`)
- `PUBLIC_DOMAIN`
- `PRIMARY_ORIGIN_HOST`
- `STANDBY_ORIGIN`
- `FLY_NGINX_APP`, `FLY_BACKEND_APP`, `FLY_DB_APP`

## Layout on the primary host

- Checkout: `$DIVEMAP_ROOT/src`
- Compose file: `$DIVEMAP_ROOT/src/compose.prod.yml`
- Env: `$DIVEMAP_ROOT/.env`, `$DIVEMAP_ROOT/frontend.env`, `$DIVEMAP_ROOT/.divemap_backups`
- Scripts: `$DIVEMAP_ROOT/bin/deploy.sh`, `$DIVEMAP_ROOT/bin/dump-and-restore.sh`, `$DIVEMAP_ROOT/bin/check-health.sh`
- Last successful SHA: `$DIVEMAP_ROOT/DEPLOYED_SHA`

Env files are root-owned mode `0600`. Scripts are root-owned mode `0750`.

## Deploy after a merge to main

1. Wait until GitHub checks on that commit are green.
2. `ssh "$DEPLOY_SSH_HOST"`
3. `sudo "$DIVEMAP_ROOT/bin/deploy.sh"`
4. Optional SHA: `sudo "$DIVEMAP_ROOT/bin/deploy.sh" <git-sha>`

Then deploy the same SHA to Fly standby:

```bash
cd backend && fly deploy -a "$FLY_BACKEND_APP"
# build frontend assets, then:
cd nginx && fly deploy -a "$FLY_NGINX_APP"
fly secrets set READ_ONLY=true -a "$FLY_BACKEND_APP"
```

Merges to main do not deploy by themselves.

## Failover Worker

Apex traffic on `$PUBLIC_DOMAIN` is handled by `divemap-failover-worker`. Worker source reads `PRIMARY_ORIGIN` and `STANDBY_ORIGIN` from deploy-time vars. Keep those origin URLs out of git.

Set the Access service-token secrets once:

```bash
cd divemap-failover-worker
npx wrangler secret put CF_ACCESS_CLIENT_ID
npx wrangler secret put CF_ACCESS_CLIENT_SECRET
```

Deploy with the origin vars from the operator environment:

```bash
cd divemap-failover-worker
npx wrangler deploy \
  --var PRIMARY_ORIGIN:"https://${PRIMARY_ORIGIN_HOST}" \
  --var STANDBY_ORIGIN:"${STANDBY_ORIGIN}"
```

Wrangler deletes Worker vars that are missing from both `wrangler.toml` and `--var`. A deploy without those two `--var` flags drops the live origin bindings. Secrets stay in place across deploys.

After the deploy, request `https://$PUBLIC_DOMAIN/health` and confirm the primary is serving.

## Rollback

- Primary code: `sudo "$DIVEMAP_ROOT/bin/deploy.sh" <previous-sha>`
- Apex traffic: disable the failover Worker route, or change the Worker to prefer `$STANDBY_ORIGIN`. If the primary already accepted writes, dump the primary and restore Fly before making Fly writable.

## Daily dump

Cron runs `$DIVEMAP_ROOT/bin/dump-and-restore.sh`. Dump objects go to the private backup bucket with the credentials in `$DIVEMAP_ROOT/.divemap_backups`. Keep those keys out of `$DIVEMAP_ROOT/.env`, because Compose injects that file into the backend. The script starts the Fly DB machine, pauses autostop for the restore, then turns autostop back on. Success and failure mail `MAILTO` through SES when `AWS_SES_FROM_EMAIL` is set, because unauthenticated host mail is rejected by the inbound MX. Keep 14 objects under `db-backups/daily/` in the backup bucket.

## Encrypted-disk reboot

After reboot, unlock the disk. Until then the Worker should serve Fly read-only.

## Health

`sudo "$DIVEMAP_ROOT/bin/check-health.sh"`
