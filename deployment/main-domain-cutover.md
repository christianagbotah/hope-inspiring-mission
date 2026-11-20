# Hope Inspiring Mission — main-domain cutover runbook

Status: **LIVE AS OF 2026-11-20 01:08 UTC**; this file documents the original cutover approach and rollback plan.
Main domain now serves Wagtail. The administrator accepted invitation remains pending password activation.

## Current deployment

- Existing public website: `https://www.hopeinspiringmission.org/` (WordPress; live).
- New replacement: `https://hope-staging.163.245.212.15.sslip.io/` (Wagtail; live).
- PostgreSQL and Wagtail service are isolated from other Lightworld projects.
- The original tree mark from the HE Rose Foundation material has been preserved and its
  tree crop is installed in both headers and favicons. Wagtail logo and favicon are CMS-editable.
- Main-domain WordPress theme files and the previous site-icon ID are backed up under
  `/home/lightworld/backups/hope-redesign-20261119/brand-rollout-20261119/`.

## Mandatory launch gates

Run read-only command under the restricted production environment:

`DJANGO_SETTINGS_MODULE=himsite.settings.production .venv/bin/python manage.py check_cutover_readiness --json`

The preflight must pass before any public-domain switch. In particular:

1. A legitimate site administrator must create and test a Wagtail superuser using
   `python manage.py createsuperuser` interactively in an authenticated VPS terminal.
   Do not place passwords in shell command history, generated files or chat.
2. Configure an authorized SMTP service in the private environment, complete
   an external-inbox delivery test and run `check_mission_email --probe`.
   Newsletters remain disabled until this is working.
3. Client content review: confirm mission descriptions, staff, archived HE Rose
   logo reuse, donation URLs, event dates, and all historical impact figures.
4. Recheck backup restoration after the final media/database import and obtain
   final acceptance of the desktop and mobile interfaces.
5. Run all isolated integration tests, public smoke checks, content parity URL
   audit, accessibility/performance checks and full SEO crawler audit.

## Reversible production switch — only after acceptance

1. Freeze WordPress content editing and capture final WordPress DB + files backup.
2. Back up `webuzoVH.conf`, all domain-specific Nginx includes and current certificate
   configuration. Keep those backup files outside the webroot. Do NOT replace the
   shared Webuzo Nginx config in bulk or alter another project's vhost.
3. Update the Wagtail protected environment:
   - `DJANGO_ALLOWED_HOSTS` includes `www.hopeinspiringmission.org` and
     `hopeinspiringmission.org` alongside the staging host;
   - `DJANGO_CSRF_TRUSTED_ORIGINS` includes both public HTTPS origins;
   - `WAGTAIL_SITE_URL=https://www.hopeinspiringmission.org`;
   - `HIM_STAGING=false` only for the public-facing production instance;
   - secure cookies remain enabled even if Nginx handles HTTP→HTTPS redirects.
4. Configure canonical Wagtail Site hostname as `www.hopeinspiringmission.org`,
   port 443. Ensure the staging hostname remains noindex (ideally separate Wagtail
   deployment settings).
5. Change ONLY the managed main-domain Nginx vhost to proxy its public traffic to
   Wagtail, preserving the existing TLS certificate, Cloudflare Full (strict)
   expectation, Webuzo defaults, and the original WordPress files for rollback.
   Redirect apex to www with HTTP 301. Nginx must overwrite forwarding headers.
   Bypass caching for admin, auth, contact forms and all POST requests.
6. Check `nginx -t` before graceful reload. Confirm homepage, all 44 legacy URLs,
   slider, static assets, WordPress redirects, images, admin login, canonical URLs,
   structured data, sitemap, robots, donation links and form processing.
7. Submit sitemap and track SEO/404 logs. Do not claim that Google indexing or
   search performance is guaranteed.

## Rollback criteria

Immediately restore the saved vhost and staging environment if any of the following
fails: HTTPS/TLS, admin login, CSRF-protected forms, main content navigation,
legacy redirects, canonical headers, media files or backup restoration.

Do not delete the WordPress database, uploads or configuration as part of cutover.

## Important security note

The staging-site SSL certificate for `sslip.io` is **not** the main-domain
certificate. The public domain must keep its own valid certificate or equivalent
Cloudflare-compatible secure origin configuration.
