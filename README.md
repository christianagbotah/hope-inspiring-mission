# Hope Inspiring Mission — Wagtail CMS

A separate, modern nonprofit website on the Lightworld VPS, built with Wagtail 8.1, Django 5.2.19, PostgreSQL 18, Gunicorn, Nginx, and HTTPS.

LIVE — 20 November 2026: The Wagtail site now serves
https://www.hopeinspiringmission.org/ (public Gunicorn port 3090, localhost only).
The apex redirects to www. WordPress files and SQL are preserved for rollback.
Staging is separate on port 3089 and remains noindexed.


## Production and staging

- LIVE: https://www.hopeinspiringmission.org/
- CMS: https://www.hopeinspiringmission.org/admin/login/
- Staging preview: https://hope-staging.163.245.212.15.sslip.io/
- CMS sign-in page: https://hope-staging.163.245.212.15.sslip.io/admin/login/
- App: `/home/lightworld/webapps/hope-wagtail`
- Retained WordPress for rollback: `/home/lightworld/websites/hopeinspiringmission`
- Private runtime configuration: `/home/lightworld/private/hope-wagtail/production.env`
- PostgreSQL is isolated on 127.0.0.1:55458, with data in `var/pgdata`; Gunicorn listens only on 127.0.0.1:3089.
- Staging has HTTPS and is excluded from search indexing. The public domain serves the separate production-configured Wagtail process.

## CMS publishing

Wagtail admins can use **Pages** → **Hope Inspiring Mission** → **Edit** to edit the homepage, three-image carousel, slide order, headlines, CTA buttons, about text, statistics and volunteer sections.

Use **Pages** to maintain Projects, Causes, Team profiles, News, Events, Gallery albums, About, Contact, Volunteer, Donation, Newsletter and Privacy. Use **Images** for the restored original photos, **Snippets** for partners, testimonials and private enquiry records, and **Settings** for the mission's contact details, addresses and external giving links. The editor supports previews, revisions, scheduling and publishing permissions.

CMS activation: A secure invitation to the new hopeadmin account was
accepted by Gmail for hopeinspiringmission@gmail.com. Password activation
is pending. The client must follow the invitation, choose a private password
and then log in at https://www.hopeinspiringmission.org/admin/login/.
Do not put credentials in Git, chat or the deployment configuration.
Set up MFA and separate editing accounts after activation.

## Import, SEO and security

The initial migration brought in 35 editorial pages, three carousel slides, eight team entries and historical projects and campaigns. The archive enrichment imported 86 more historical images (114 total), eight photographs into two Wagtail galleries, two published testimonials and an additional privacy page. It also created 21 redirects from older WordPress URLs to Wagtail pages. The imported images and content remain editable; archival claims and financial metrics must be reviewed before publishing as current.

The original WordPress database and files are retained for rollback, with a fresh cutover backup. All 44 legacy URLs and the live contact form have been checked. The client should review historical content claims, donation destinations and analytics.

- HTTPS is enforced by Nginx for staging; Django cookies are marked Secure.
- Wagtail's authentication, CSRF protection, page revisions and staff roles are enabled.
- Newsletter uses double opt-in, but actual email transport is **not configured** in staging; Django sends email to its console backend.
- Donations continue to external channels; no card details are collected.
- Staging blocks search indexing via robots meta tag, response header and robots.txt.
- Missing pages return HTTP 404, historic redirects return HTTP 301.

## Services and backup

```bash
systemctl status lightworld-hope-wagtail.service
systemctl status lightworld-hope-wagtail-pg.service
systemctl status lightworld-hope-wagtail-backup.timer
journalctl -u lightworld-hope-wagtail.service -n 50 --no-pager
```

A scheduled backup runs daily at 03:15 UTC to `/home/lightworld/backups/hope-wagtail-daily/` with PostgreSQL SQL and Wagtail media archives, hashes and 30-day scoped retention. An initial backup completed successfully. Offsite replication and a restoration drill remain recommended before production.

To deploy a reviewed code change: back up, run `manage.py migrate`, `manage.py collectstatic --noinput`, `manage.py check` and restart the Gunicorn service. Use the production settings module and the private environment file. Do not commit secrets, exported databases or uploaded media.

## Production promotion checklist

1. Review every historical project, mission statistic, gallery attribution and public contact detail.
2. Set up administrator authentication, staff roles, MFA and approved email/SMTP transport.
3. Verify official donation channels, receipts and all forms; no real payment tests have been made on this staging.
4. Complete mobile/browser/accessibility and Core Web Vitals checks.
5. Register the intended permanent hostname in Cloudflare DNS and install its valid TLS certificate.
6. Update Django allowed hosts, CSRF origins, Wagtail Site hostname, canonical URLs and production robots policy.
7. Recheck every existing WordPress permalink and ensure 301 redirects preserve SEO value.
8. Perform a fresh database/media backup and test recovery.
9. Switch only the approved domain, monitor health and keep rollback ready.

## Version control

This directory may be initialized as a private local Git repository. `.gitignore` excludes virtualenvs, secrets, databases, media and temporary job logs. Do not publicly publish the source or private credentials.

## Verification update — 19 November 2026 (21:00 UTC)

- The Wagtail application, isolated PostgreSQL, HTTPS proxy and staging homepage are running.
- Public smoke checks pass, including galleries, redirects, CMS login, canonical tags and staging noindex.
- Six database-isolated integration tests pass: CSRF, consent, enquiry persistence,
  double opt-in, trusted proxy rate limiting and spoofed forwarding-header rejection.
- Mobile and desktop homepage screenshots were captured under the private var/qa directory.
- Form security fixes were committed in 54c0b46.

### Remaining prerequisites for client CMS handover
No superuser is configured in the new database. An authorized VPS administrator must
run the interactive manage.py createsuperuser command under production settings,
choose a unique password and configure staff access and MFA. Never commit credentials.

### Remaining prerequisites before production cutover
Configure and verify SMTP (current newsletter confirmation uses console email),
verify historic project descriptions and donation destinations, test real visitor
form emails, audit accessibility and performance, verify complete redirects, and
perform a backup restoration drill. Keep the live WordPress site until acceptance.

## Performance and legacy SEO audit (19 November 2026)

A responsive homepage slider optimization now preloads only the first slide image:
desktop rendition approximately 199 KB, mobile rendition approximately 148 KB.
The other two slides' responsive images are deferred until selected. Next/Previous
buttons and autoplay were verified using real Chromium desktop and mobile sessions;
no page JavaScript errors were observed. Baseline three full-size slides totaled
approximately 647 KB if fetched together. Real-world Core Web Vitals are not
yet certified; run Lighthouse and Search Console checks on the permanent domain.

The read-only permalink audit (python3 scripts/audit_content_parity.py) checked
44 mapped WordPress editorial URLs. All resolved to an HTTP 200 Wagtail page
with an H1 and canonical link (some through existing 301 redirects).
The report is written under var/qa. Production promotion still requires
checking external inbound links and legacy media URLs.

## Verified backup restoration (19 November 2026)

The isolated restore drill scripts/verify_backup_restore.sh successfully:
1. Validated the SHA256 checksums for the latest Wagtail PostgreSQL and media archives.
2. Restored the SQL backup into a newly created scratch database with a constrained name.
3. Confirmed that restored/live row counts matched: 38 pages, 114 images,
   3 hero slides and 21 redirects.
4. Verified the media archive could be opened and removed the scratch database.
The script prevents overwriting a preexisting scratch database and does
not modify the production/staging database. This is an application-level
backup integrity drill, not a complete disaster recovery certification.
Offsite replication and separate-host restoration remain recommended.

## Optional container deployment

The production VPS currently uses systemd and Gunicorn, but an optional
Dockerfile is maintained for portability and future disaster recovery.
It targets Python 3.11 (the tested runtime), pinned requirements, a non-root
application user and separate database migration steps. Runtime credentials
must be supplied through environment variables or a secrets manager.
The Docker build context excludes virtual environments, exported databases,
local settings, media and secrets. Ensure uploaded media is stored on a
persistent volume, and keep PostgreSQL as a separate persistent service.

Docker/Podman is not installed on the VPS, so this image has **not** been
built or smoke-tested in a clean container. Do not replace the current
staging deployment with it without a dedicated container QA run.

## Follow-up verification — November 19, 2026

- All ten Django/Wagtail unit and integration tests passed against an isolated temporary test database.
- Read-only public SEO crawler audited 34 linked pages plus 12 sampled media files with zero reported issues.
- Public historical permalink mapping audit resolved 44 legacy WordPress URLs to valid Wagtail pages.
- Puppeteer gallery QA passed desktop/mobile open, next, keyboard-arrow, Escape, and zero JS exceptions.
- Responsive hero QA passed desktop/mobile next/previous and automatic advancement after seven seconds;
  image downloads are deferred until a slide is activated.
- The backup restore test successfully restored and dropped a scratch database without modifying the
  live Wagtail database.
- These are staging results, not an assurance of real-world Core Web Vitals or production acceptance.

Outstanding: secure staff administrator onboarding, MFA, configured SMTP, real form-email delivery,
client approval of historic text, external donation channels, full accessibility testing, and
production DNS/canonical/redirect cutover verification.

## Outbound email and newsletter go-live checklist

The staging server currently uses Django's console email backend, which DOES
NOT deliver real messages. Contact enquiries are still saved privately in
Wagtail. Newsletter signups are fail-closed (HTTP 503 in the API, and a clear
message on the website) until SMTP is configured and tested.

Configure client-approved SMTP with these variables in the protected system
environment file /home/lightworld/private/hope-wagtail/production.env:

    EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
    MAIL_HOST=<provider-hostname>
    MAIL_PORT=587
    MAIL_USERNAME=<provider-user>
    MAIL_PASSWORD=<provider-app-password-or-token>
    MAIL_FROM=<approved-sender-address>
    HIM_NOTIFICATION_EMAIL=<approved-admin-inbox>
    MAIL_USE_TLS=true
    MAIL_USE_SSL=false
    HIM_EMAIL_DELIVERY_ENABLED=false

Do not use TLS and SSL simultaneously. Make sure SPF, DKIM and DMARC match
the approved sending domain. Under the production Django environment, run
python manage.py check_mission_email --probe to test SMTP connectivity.
After an actual authorized inbox receives a delivery test, enable
HIM_EMAIL_DELIVERY_ENABLED=true, restart Wagtail, then test double opt-in.
No email provider has been activated or paid for.

Wagtail superuser onboarding must be completed interactively in a private
VPS session using python manage.py createsuperuser. Do not record login
passwords in Git, chat, deployment scripts or application logs.

## Daily form-protection housekeeping

A dedicated systemd timer, lightworld-hope-wagtail-throttle-prune.timer,
runs daily around 03:50 UTC with a small randomized delay. The corresponding
lightworld-hope-wagtail-throttle-prune.service executes the management command:

    python manage.py prune_submission_attempts --days 2

The job removes only hashed per-IP rate-limit attempt records older than
48 hours. It never deletes volunteer/contact enquiries or newsletter
subscribers. To preview the number of records affected without deleting them,
run the same command with --dry-run under the production environment.
The service runs as lightworld using the restricted environment file.

## Quality checks, 19 November 2026

- Fourteen isolated form and privacy tests passed, including unsubscribe
  confirmation and expiry of anti-spam attempt logs.
- Existing WordPress permalink audit: 44 / 44 imported public paths resolved
  successfully with the expected heading and canonical metadata.
- Database recovery drill verified current content counts against a restored
  temporary database; media backup integrity was also confirmed.
- SMTP is NOT active: no real newsletter confirmation email is delivered
  until the client supplies credentials and a tested provider is enabled.

## Main-domain branding and production cutover hold

The originally uploaded 2020 tree-and-branches artwork is in the WordPress
archive as wp-content/uploads/2020/10/logo-design-jpg.jpg. It is identified
in that file as HE ROSE FOUNDATION, so the new Hope identity uses a crop of
the recognizable tree emblem rather than the old foundation headline.

The Wagtail tree asset lives in himsite/static/img/tree-emblem.png, with
matching PNG and ICO favicons. In **Wagtail Settings → Hope site identity**,
authorized editors can replace both site_logo and site_favicon, now held
as Wagtail image records. The previous logo HTML and CSS were backed up
before modification.

The currently public WordPress main domain has also been updated with the
same tree image for its header/footer and Site Icon. WordPress site icon
attachment ID is 3705. Prior theme files and prior site icon option are
backed up at:
  /home/lightworld/backups/hope-redesign-20261119/brand-rollout-20261119/

**The main domain remains WordPress**, pending production cutover gates.
Use `python manage.py check_cutover_readiness --json` under the protected
production environment to get a read-only release readiness report.
Do not bypass mandatory editor account onboarding or email delivery testing.
See deployment/main-domain-cutover.md for a reversible cutover and rollback plan.

## Verified live deployment — November 20, 2026

- Public main domain serves Wagtail, with HTTPS 200 and www canonical.
- Apex redirects to www with HTTP 301. Staging remains noindexed.
- Public sitemap contains 37 URLs pointing to www, with no staging URLs.
- All 44 original WordPress URLs resolve successfully with headings and canonicals.
- Public SEO crawl checked 34 pages and 12 images, with zero errors. The
  Cloudflare-specific email-protection endpoint is intentionally excluded.
- The tree-emblem header image and favicon were verified on desktop and mobile.
- Public contact form passed a real CSRF-protected GET and POST. The test
  enquiry was stored and cleaned up; the notification reached Gmail SMTP.
- Public outbound mail temporarily uses no-reply@lightworldtech.com via
  local Exim. SPF/DKIM for hopeinspiringmission.org must still be set in
  Cloudflare to send email from Hope's own domain.
- Production database and media restoration drills passed. The cutover
  backup is in /home/lightworld/backups/hope-wagtail-cutovers/20261120T010827Z/
  containing the prior Nginx custom configuration and full WordPress
  database and file archive.
- CMS invitation accepted at the remote mail server; password creation
  by the invited client administrator remains pending.

Emergency Nginx rollback, in a privileged VPS shell:

    cp -p /home/lightworld/backups/hope-wagtail-cutovers/20261120T010827Z/nginx-custom-before.conf /var/webuzo-data/nginx/custom/domains/hopeinspiringmission.org.conf
    /usr/local/apps/nginx/sbin/nginx -t && /usr/local/apps/nginx/sbin/nginx -s reload

Never delete the original WordPress files or database before client sign-off.
