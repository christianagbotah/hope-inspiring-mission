#!/usr/bin/env bash
# Safe, isolated Hope Wagtail backup restoration drill. Never writes the live DB.
set -Eeuo pipefail
umask 077
APP=/home/lightworld/webapps/hope-wagtail
ROOT=/home/lightworld/backups/hope-wagtail-daily
PG=/usr/local/apps/pgsql18/bin
SOCKET="$APP/var/pgsocket"
PORT=55458
LIVE_DB=hope_mission
SCRATCH_DB="hope_restorecheck_$(date -u +%Y%m%d)"
LOG="$APP/var/qa/restore-check-$(date -u +%Y%m%dT%H%M%SZ).log"
mkdir -p "$APP/var/qa"
created=0
cleanup(){
  if [[ "$created" == 1 ]]; then
    runuser -u lightworld -- "$PG/dropdb" -h "$SOCKET" -p "$PORT" --if-exists "$SCRATCH_DB" >/dev/null
    echo "Restoration check database removed" >&2
  fi
}
trap cleanup EXIT
[[ "$SCRATCH_DB" =~ ^hope_restorecheck_[0-9]{8}$ ]]
[[ "$SCRATCH_DB" != "$LIVE_DB" ]]
SNAPSHOT="$(find "$ROOT" -mindepth 1 -maxdepth 1 -type d -name '20??????T??????Z' | sort | tail -1)"
test -n "$SNAPSHOT"
test -s "$SNAPSHOT/database.sql.gz"
test -s "$SNAPSHOT/media.tar.gz"
(
 cd "$SNAPSHOT"
 sha256sum -c SHA256SUMS >/dev/null
)
echo "Backup archives: integrity verified"
# Reject collisions instead of overwriting a previous drill database.
if runuser -u lightworld -- "$PG/psql" -h "$SOCKET" -p "$PORT" -d postgres -Atc \
  "SELECT 1 FROM pg_database WHERE datname='$SCRATCH_DB'" | grep -q '^1$'; then
  echo "Backup restoration aborted: scratch database already exists" >&2
  exit 2
fi
runuser -u lightworld -- "$PG/createdb" -h "$SOCKET" -p "$PORT" "$SCRATCH_DB"
created=1
gzip -cd "$SNAPSHOT/database.sql.gz" |
  runuser -u lightworld -- "$PG/psql" -h "$SOCKET" -p "$PORT" -v ON_ERROR_STOP=1 -d "$SCRATCH_DB" >"$LOG" 2>&1
QUERY="SELECT (SELECT count(*) FROM wagtailcore_page),(SELECT count(*) FROM wagtailimages_image),(SELECT count(*) FROM home_homeheroslide),(SELECT count(*) FROM wagtailredirects_redirect)"
live_counts="$(runuser -u lightworld -- "$PG/psql" -h "$SOCKET" -p "$PORT" -d "$LIVE_DB" -Atc "$QUERY")"
restored_counts="$(runuser -u lightworld -- "$PG/psql" -h "$SOCKET" -p "$PORT" -d "$SCRATCH_DB" -Atc "$QUERY")"
echo "Current counts: $live_counts"
echo "Restored counts: $restored_counts"
[[ "$restored_counts" == "$live_counts" ]] || {
  echo "Backup snapshot is not current: snapshot content differs from live database" >&2
  exit 3
}
tar -tzf "$SNAPSHOT/media.tar.gz" >/dev/null
echo "Media archive: readable"
echo "BACKUP_RESTORE_DRILL_PASSED"
