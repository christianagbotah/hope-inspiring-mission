#!/bin/bash
# Isolated Hope Mission Wagtail database and media backup; no other projects touched.
set -Eeuo pipefail
umask 077
APP=/home/lightworld/webapps/hope-wagtail
ROOT=/home/lightworld/backups/hope-wagtail-daily
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
DEST="$ROOT/$STAMP"
mkdir -p "$DEST"
if ! /usr/local/apps/pgsql18/bin/pg_isready -h 127.0.0.1 -p 55458 >/dev/null 2>&1; then
  echo "PostgreSQL backup aborted: local instance not ready" >&2
  exit 1
fi
runuser -u lightworld -- /usr/local/apps/pgsql18/bin/pg_dump -h "$APP/var/pgsocket" -p 55458 -U lightworld -d hope_mission --no-owner --no-acl | gzip -c > "$DEST/database.sql.gz"
test -s "$DEST/database.sql.gz"
tar -czf "$DEST/media.tar.gz" -C "$APP/var" media
sha256sum "$DEST/database.sql.gz" "$DEST/media.tar.gz" > "$DEST/SHA256SUMS"
chmod 700 "$DEST"
find "$ROOT" -mindepth 1 -maxdepth 1 -type d -name "20??????T??????Z" -mtime +30 -exec rm -rf -- {} +
echo "HOPE_BACKUP_OK $STAMP"
