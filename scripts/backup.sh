#!/bin/bash
# Isolated Hope Mission Wagtail database and media backup; no other projects touched.
set -Eeuo pipefail
umask 077

verify_snapshot() {
  local snapshot="$1"
  test -s "$snapshot/database.sql.gz"
  test -s "$snapshot/media.tar.gz"
  test -s "$snapshot/SHA256SUMS"
  (cd "$snapshot" && sha256sum -c SHA256SUMS >/dev/null)
  gzip -t "$snapshot/database.sql.gz"
  tar -tzf "$snapshot/media.tar.gz" >/dev/null
}

# Safe offline regression entry point: checks a supplied fixture, never connects
# to production, creates directories, or prunes retention.
if [[ "${1:-}" == "--verify-only" ]]; then
  [[ "$#" == 2 ]] || { echo "Usage: backup.sh --verify-only SNAPSHOT_DIR" >&2; exit 2; }
  verify_snapshot "$2"
  echo "HOPE_BACKUP_VERIFIED"
  exit 0
fi
[[ "$#" == 0 ]] || { echo "Unexpected backup arguments" >&2; exit 2; }

APP=/home/lightworld/webapps/hope-wagtail
ROOT=/home/lightworld/backups/hope-wagtail-daily
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
DEST="$ROOT/$STAMP"
TMP="$ROOT/.pending-$STAMP-$$"
mkdir -p "$ROOT"
# Do not overwrite a completed backup or another in-progress snapshot.
[[ ! -e "$DEST" && ! -e "$TMP" ]] || {
  echo "Backup destination already exists; refusing overwrite" >&2
  exit 2
}
mkdir -m 700 "$TMP"
cleanup() {
  if [[ -d "$TMP" ]]; then
    rm -rf -- "$TMP"
  fi
}
trap cleanup EXIT
if ! /usr/local/apps/pgsql18/bin/pg_isready -h 127.0.0.1 -p 55458 >/dev/null 2>&1; then
  echo "PostgreSQL backup aborted: local instance not ready" >&2
  exit 1
fi
runuser -u lightworld -- /usr/local/apps/pgsql18/bin/pg_dump -h "$APP/var/pgsocket" -p 55458 -U lightworld -d hope_mission --no-owner --no-acl | gzip -c > "$TMP/database.sql.gz"
tar -czf "$TMP/media.tar.gz" -C "$APP/var" media
(cd "$TMP" && sha256sum database.sql.gz media.tar.gz > SHA256SUMS)
verify_snapshot "$TMP"
# A snapshot is visible to the restore drill only after full integrity checks.
mv -T -- "$TMP" "$DEST"
chmod 700 "$DEST"
trap - EXIT
# Prune only after a newly completed and verified backup is safely published.
find "$ROOT" -mindepth 1 -maxdepth 1 -type d -name "20??????T??????Z" -mtime +30 -exec rm -rf -- {} +
echo "HOPE_BACKUP_OK $STAMP"
