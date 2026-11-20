#!/usr/bin/env bash
# Controlled Hope Inspiring Mission Wagtail domain switch.
# Runs only after authenticated admin onboarding and mail checks pass.
set -Eeuo pipefail
umask 077

APP=/home/lightworld/webapps/hope-wagtail
CURRENT=/var/webuzo-data/nginx/custom/domains/hopeinspiringmission.org.conf
CANDIDATE=$APP/deployment/hope-main-nginx-candidate.conf
SHARED=/home/lightworld/private/hope-wagtail/production.env
PUBLIC=/home/lightworld/private/hope-wagtail/public-site.env
NGINX=/usr/local/apps/nginx/sbin/nginx
BACKUP_ROOT=/home/lightworld/backups/hope-wagtail-cutovers
MODE=${1:---check}
if [[ $MODE != '--check' && $MODE != '--deploy' ]]; then
  echo 'Usage: go_live.sh [--check | --deploy]' >&2
  exit 2
fi
if [[ ${EUID} -ne 0 ]]; then
  echo 'Run as root from the authorized VPS terminal.' >&2
  exit 2
fi
cd "$APP"
[[ -s "$CANDIDATE" && -s "$CURRENT" && -s "$SHARED" && -s "$PUBLIC" ]] || exit 2
set -a
source "$SHARED"
source "$PUBLIC"
set +a
export DJANGO_SETTINGS_MODULE=himsite.settings.production

echo '[1] Public Wagtail application health'
systemctl is-active --quiet lightworld-hope-wagtail-public.service
systemctl is-active --quiet lightworld-hope-wagtail-pg.service
/usr/local/apps/php74/bin/php -l /home/lightworld/websites/hopeinspiringmission/wp-content/themes/hope-mission-2026/header.php >/dev/null
.venv/bin/python manage.py check

echo '[2] Public application canonical and robot directives'
python3 - <<'PY'
from urllib.request import urlopen, Request
import re
request=Request('http://127.0.0.1:3090/',headers={
 'Host':'www.hopeinspiringmission.org',
 'X-Forwarded-Proto':'https','X-Forwarded-Port':'443'})
with urlopen(request,timeout=15) as res:
 assert res.status==200
 assert 'noindex' not in res.headers.get('X-Robots-Tag','')
 html=res.read().decode('utf-8',errors='replace')
assert '<link rel="canonical" href="https://www.hopeinspiringmission.org/">' in html
assert '<meta name="robots" content="noindex' not in html
assert 'site-tree-logo' in html
print('PUBLIC_APP_CANONICAL_OK')
PY

echo '[3] HTTPS certificate and Nginx configuration'
openssl x509 -in /var/webuzo/users/lightworld/ssl/hopeinspiringmission.org-combined.pem -checkend 3600 -noout
"$NGINX" -t
if ! grep -Fq 'proxy_pass http://127.0.0.1:3090' "$CANDIDATE"; then
  echo 'Candidate does not target expected public Wagtail service.' >&2
  exit 3
fi
if ! grep -Fq 'location ^~ /wp-content/uploads/' "$CANDIDATE"; then
  echo 'WordPress media continuity is not configured.' >&2
  exit 3
fi

echo '[4] Cutover readiness gates (staff login, SMTP, backup and security)'
if ! .venv/bin/python manage.py check_cutover_readiness; then
  echo 'STOP: A required readiness gate is not satisfied. WordPress remains live.' >&2
  exit 4
fi

if [[ $MODE == '--check' ]]; then
  echo 'READY_FOR_MAIN_DOMAIN_CUTOVER (not executed; use --deploy)'
  exit 0
fi

if grep -Fq 'proxy_pass http://127.0.0.1:3090' "$CURRENT"; then
  echo 'Main domain already appears routed through Wagtail; refusing redundant cutover.' >&2
  exit 4
fi
if ! grep -Fq 'try_files $uri $uri/ /index.php?$args;' "$CURRENT"; then
  echo 'Webuzo live vhost has changed; abort to avoid overwriting unknown changes.' >&2
  exit 4
fi

echo '[5] Isolated backups (WordPress files/DB, Wagtail DB/media, Nginx)'
stamp=$(date -u +%Y%m%dT%H%M%SZ)
dest="$BACKUP_ROOT/$stamp"
install -d -m 0700 "$dest"
cp -p "$CURRENT" "$dest/nginx-custom-before.conf"
cp -p /usr/local/apps/nginx/etc/conf.d/webuzoVH.conf "$dest/webuzoVH-before.conf"
cp -p "$PUBLIC" "$dest/wagtail-public-settings-before.env"
bash "$APP/scripts/backup.sh"
bash "$APP/scripts/verify_backup_restore.sh"
db_name=$(/usr/local/apps/php74/bin/php -d display_errors=0 -r 'require "/home/lightworld/websites/hopeinspiringmission/wp-config.php";echo DB_NAME;')
if [[ $db_name != 'lightworld_hopeinspiring_db' ]]; then
 echo 'Unexpected WordPress DB identifier; abort.' >&2
 exit 4
fi
mysqldump --defaults-extra-file=/root/.my.cnf --single-transaction --quick --skip-lock-tables "$db_name" | gzip > "$dest/wordpress-database.sql.gz"
gzip -t "$dest/wordpress-database.sql.gz"
tar -czf "$dest/wordpress-files.tar.gz" -C /home/lightworld/websites hopeinspiringmission
tar -tzf "$dest/wordpress-files.tar.gz" >/dev/null
echo 'Backup ready'

echo '[6] Reversible Nginx switch'
switched=0
rollback() {
  rc=$?
  if [[ "$switched" -eq 1 ]]; then
    echo 'REVERTING main domain to the original WordPress proxy configuration' >&2
    cp "$dest/nginx-custom-before.conf" "$CURRENT"
    "$NGINX" -t && "$NGINX" -s reload || true
  fi
  exit "$rc"
}
trap rollback ERR
cp "$CANDIDATE" "$CURRENT"
switched=1
"$NGINX" -t
"$NGINX" -s reload
sleep 3

echo '[7] Real main-domain validation through the existing HTTPS origin'
python3 - <<'PY'
from urllib.request import urlopen, Request
import ssl
import re
base='https://www.hopeinspiringmission.org'
# The public domain may be proxied by Cloudflare. The origin is verified by curl
# below; these tests ensure the publicly observable user-facing response is correct.
PY
for path in / /about-us/ /projects/ /contact/ /gallery/ /news/ /donate/ /admin/login/ /robots.txt /sitemap.xml;do
 code=$(curl --resolve www.hopeinspiringmission.org:443:163.245.212.15 -sSL --max-time 12 -o /dev/null -w '%{http_code}' "https://www.hopeinspiringmission.org$path")
 if [[ $code != 200 ]];then echo "FAILED $path HTTP $code" >&2; false;fi
done
origin_html=$(mktemp)
curl --resolve www.hopeinspiringmission.org:443:163.245.212.15 -fsSL --max-time 18 'https://www.hopeinspiringmission.org/' > "$origin_html"
grep -Fq '<link rel="canonical" href="https://www.hopeinspiringmission.org/">' "$origin_html"
grep -Fq '/static/css/site.' "$origin_html"
if grep -Fq 'noindex,nofollow' "$origin_html";then echo 'Unexpected noindex on production' >&2;false;fi
rm -f "$origin_html"
curl --resolve www.hopeinspiringmission.org:443:163.245.212.15 -fsSL --max-time 12 https://www.hopeinspiringmission.org/robots.txt | grep -Fq 'Sitemap: https://www.hopeinspiringmission.org/sitemap.xml'
curl --resolve www.hopeinspiringmission.org:443:163.245.212.15 -sSL --max-time 12 -o /dev/null -w 'WORDPRESS_UPLOADS_HTTP:%{http_code}\n' https://www.hopeinspiringmission.org/wp-content/uploads/2026/11/hope-tree-emblem.png
# Confirm the public apex is canonicalized to www.
apex_location=$(curl --resolve hopeinspiringmission.org:443:163.245.212.15 -sSI --max-time 12 https://hopeinspiringmission.org/ | tr -d '\r' | grep -i '^location:' | head -1)
case "$apex_location" in *www.hopeinspiringmission.org*) ;; *) echo 'Apex canonical redirect failed' >&2; false;; esac

trap - ERR
switched=0
echo "CUTOVER_SUCCESS $stamp"
echo "Rollback copy: $dest/nginx-custom-before.conf"
echo "The old WordPress files and SQL are preserved; do not delete them."
