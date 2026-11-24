#!/usr/bin/env bash
# Explicit Hope Wagtail deployment. Never invoked by GitHub Actions.
set -Eeuo pipefail
umask 077

APP=/home/lightworld/webapps/hope-wagtail
PRODUCTION_ENV=/home/lightworld/private/hope-wagtail/production.env
PUBLIC_ENV=/home/lightworld/private/hope-wagtail/public-site.env
PUBLIC_URL=https://www.hopeinspiringmission.org
SERVICES=(lightworld-hope-wagtail-public.service lightworld-hope-wagtail.service)
DATABASE_SERVICE=lightworld-hope-wagtail-pg.service

usage() {
  cat <<'HELP'
Hope Mission guarded release (authorised VPS administrator only):
  bash scripts/deploy_production.sh --help
  bash scripts/deploy_production.sh --plan
  bash scripts/deploy_production.sh --apply <full-reviewed-40-character-SHA>
Plan is read-only. Apply requires exact local/origin/main SHA, a clean
canonical checkout and verified private backup. No network pull or cloned
directories; no payment, mail, DNS or unrelated service changes.
HELP
}
die() {
  echo "HOPE_DEPLOY_REFUSED: $*" >&2
  exit 2
}
mode="${1:-}"
case "$mode" in
  --help|-h)
    [[ "$#" -eq 1 ]] || die "Unexpected arguments"
    usage; exit 0 ;;
  --plan)
    [[ "$#" -eq 1 ]] || die "Unexpected plan arguments" ;;
  --apply)
    [[ "$#" -eq 2 ]] || die "Usage: --apply FULL_SHA"
    [[ "$2" =~ ^[0-9a-f]{40}$ ]] || die "Require exact 40-character lowercase SHA"
    EXPECTED_SHA="$2" ;;
  *) die "Select --help, --plan, or --apply FULL_SHA explicitly" ;;
esac

[[ -d "$APP" ]] || die "Canonical checkout missing"
[[ "$(realpath -- "$APP")" == "$APP" ]] || die "App path is not canonical"
[[ "$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)" == "$APP" ]] \
  || die "Deploy from scripts/ in the canonical app checkout"
cd -- "$APP"
[[ "$(git rev-parse --show-toplevel 2>/dev/null)" == "$APP" ]] || die "Wrong Git checkout"
[[ "$(git branch --show-current)" == "main" ]] || die "Not on main branch"
[[ -z "$(git status --porcelain --untracked-files=normal)" ]] || die "Dirty checkout"
HEAD_SHA="$(git rev-parse --verify HEAD)"
REMOTE_SHA="$(git rev-parse --verify refs/remotes/origin/main)"
[[ "$HEAD_SHA" =~ ^[0-9a-f]{40}$ && "$REMOTE_SHA" =~ ^[0-9a-f]{40}$ ]] \
  || die "Invalid local Git references"

echo "HOPE_RELEASE_PLAN app=$APP head=$HEAD_SHA origin_main=$REMOTE_SHA clean=true"
for unit in "${SERVICES[@]}" "$DATABASE_SERVICE"; do
  if systemctl is-active --quiet "$unit"; then
    echo "$unit=active"
  else
    echo "$unit=inactive"
  fi
done
if [[ "$mode" == "--plan" ]]; then
  echo "PLAN_ONLY: no backups, writes, database changes, or restarts"
  exit 0
fi

[[ "$EUID" -eq 0 ]] || die "Apply requires authorised root operator"
[[ "$HEAD_SHA" == "$EXPECTED_SHA" && "$REMOTE_SHA" == "$EXPECTED_SHA" ]] \
  || die "Checkout or origin/main differs from reviewed release SHA"
# The app's isolated venv must contain the reviewed, pinned MFA library
# before a release can start; changing requirements never implicitly installs
# packages during a production deployment.
.venv/bin/python -c 'from importlib.metadata import version; assert version("wagtail-2fa") == "2.0.0"' \
  || die "Install reviewed wagtail-2fa==2.0.0 in the Hope venv before applying this release"
[[ -f "$PRODUCTION_ENV" && -r "$PRODUCTION_ENV" ]] || die "Private production env missing"
[[ -f "$PUBLIC_ENV" && -r "$PUBLIC_ENV" ]] || die "Private public-site env missing"
systemctl is-active --quiet "$DATABASE_SERVICE" || die "Hope PostgreSQL is not active"

exec 9>/run/lock/hope-wagtail-deploy.lock
flock -n 9 || die "A Hope deployment is already running"
stage=backup
on_failure() {
  local result="$?"
  echo "HOPE_RELEASE_FAILED stage=$stage code=$result; inspect before retrying" >&2
  exit "$result"
}
trap on_failure ERR

echo "HOPE_RELEASE_START commit=$EXPECTED_SHA"
# The backup script creates a private pending snapshot and checks SHA256,
# gzip and media archive integrity before atomic publication.
bash scripts/backup.sh
echo "HOPE_RELEASE_BACKUP_VERIFIED"

stage=production_checks
set -a
source "$PRODUCTION_ENV"
source "$PUBLIC_ENV"
set +a
export DJANGO_SETTINGS_MODULE=himsite.settings.production
.venv/bin/python manage.py check
.venv/bin/python manage.py makemigrations --check --dry-run

stage=migration
.venv/bin/python manage.py migrate --noinput
stage=static
.venv/bin/python manage.py collectstatic --noinput --verbosity=1
stage=restart
systemctl restart "${SERVICES[@]}"
for unit in "${SERVICES[@]}" "$DATABASE_SERVICE"; do
  systemctl is-active --quiet "$unit"
done

stage=release_parity
verified=0
for attempt in 1 2 3 4 5; do
  if python3 scripts/check_release_parity.py --base "$PUBLIC_URL" --expected "$EXPECTED_SHA"; then
    verified=1
    break
  fi
  sleep 2
done
[[ "$verified" == 1 ]] || die "Public process does not attest the reviewed release"

stage=public_smoke
python3 scripts/check_http.py --base "$PUBLIC_URL"
python3 scripts/check_security_headers.py --base "$PUBLIC_URL"
python3 scripts/audit_public_seo.py --base "$PUBLIC_URL" --allow-indexing --max-pages 100

echo "HOPE_RELEASE_OK commit=$EXPECTED_SHA"
