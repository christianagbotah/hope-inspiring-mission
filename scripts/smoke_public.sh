#!/bin/bash
set -Eeuo pipefail
BASE=https://hope-staging.163.245.212.15.sslip.io
fail=0
check(){
 local path="$1" expected="$2" actual
 actual=$(curl -sS --max-time 13 -o /dev/null -w '%{http_code}' "$BASE$path")
 if [ "$actual" = "$expected" ];then echo "PASS $actual $path";else echo "FAIL $actual expected=$expected $path";fail=1;fi
}
check / 200
check /projects/ 200
check /causes/ 200
check /team/ 200
check /news/ 200
check /gallery/ 200
check /gallery/moj-programmes/ 200
check /privacy-policy/ 200
check /contact/ 200
check /donate/ 200
check /admin/login/ 200
check /healthz/ 200
check /sitemap.xml 200
check /robots.txt 200
check /what-we-do/ 301
check /project/computer-literacy/ 301
check /donations/education-for-every-child/ 301
check /not-a-real-page/ 404
check /static/css/site.css 200
if ! curl -sSI --max-time 10 "$BASE/" | grep -qi 'X-Robots-Tag: noindex'; then echo 'FAIL NOINDEX';fail=1;else echo 'PASS NOINDEX';fi
if ! curl -sS --max-time 10 "$BASE/" | grep -qF '<link rel="canonical" href="https://hope-staging.163.245.212.15.sslip.io/"'; then echo 'FAIL CANONICAL';fail=1;else echo 'PASS CANONICAL';fi
if ! systemctl is-active --quiet lightworld-hope-wagtail.service || ! systemctl is-active --quiet lightworld-hope-wagtail-pg.service; then echo 'FAIL SERVICES';fail=1;else echo 'PASS SERVICES';fi
if ! systemctl is-active --quiet lightworld-hope-wagtail-backup.timer; then echo 'FAIL BACKUP_TIMER';fail=1;else echo 'PASS BACKUP_TIMER';fi
if [ "$(curl -sS --max-time 10 -o /dev/null -w '%{http_code}' https://www.hopeinspiringmission.org/)" != "200" ]; then echo 'FAIL WORDPRESS_LIVE';fail=1;else echo 'PASS WORDPRESS_LIVE';fi
if [ "$fail" = 0 ]; then echo 'ALL_PUBLIC_STAGING_SMOKE_CHECKS_PASSED';else exit 2;fi
