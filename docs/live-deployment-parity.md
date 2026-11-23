# Live deployment parity — Hope Inspiring Mission

The GitHub code quality gate verifies source changes in isolated SQLite tests.
It does **not** establish that the production Wagtail process was restarted.

## Read-only runtime attestation

The mission Django app captures the Git SHA once, in `MissionConfig.ready()`
at Gunicorn process startup. The existing database-backed `GET /healthz/`
endpoint includes a `revision` (40 lowercase hexadecimal characters) or
`unavailable` when no Git checkout is present. Responses are `no-store`,
`noindex`, and contain no credentials, database names or visitor information.
When the DB is unreachable, health remains HTTP 503.

Run the read-only local/external check after deployment:

```bash
python3 scripts/check_release_parity.py \
  --base https://www.hopeinspiringmission.org \
  --expected "$(git rev-parse HEAD)"
```

The checker allows only official mission HTTPS hostnames and performs a single
GET request; it never restarts workers, modifies a site, submits an enquiry or
collects data from visitors. A matching SHA means the HTTP-serving process
was started from the expected Git checkout, **not** that the editor accepted
content or that payment and email delivery are certified. If the checkout is
not Git-backed, report `unavailable` rather than pretending deployment parity.

## GitHub workflow behaviour

`.github/workflows/public-site-audit.yml` runs on pushes to `main`, daily
and on manual dispatch. It performs public GET-only smoke, browser header and
SEO checks, then compares the live process revision with `github.sha`.
A non-green audit after a merge may indicate that **the release still needs
its separate VPS deployment**; do not 'fix' it by bypassing the parity test.
The CI quality gate and the public deployment audit are separate evidence.

## Deployment acceptance steps (authorised operator only)

1. Confirm the canonical checkout is
   `/home/lightworld/webapps/hope-wagtail`, with clean Git tree and intended
   `origin/main`. Do not create duplicate release directories or touch
   other VPS projects.
2. Take a successful `scripts/backup.sh` snapshot and verify the backup.
   Stop on failure; do not restart or migrate on an unverified snapshot.
3. Use the existing private production environment. Run Django system checks,
   migration drift checks, any approved migrations and collectstatic.
4. Restart only the approved Hope Wagtail public and CMS services. Confirm
   PostgreSQL and service state.
5. GET the homepage, key forms, CMS login and health endpoint. Run the public
   SEO and security audits. Compare `/healthz/` to the exact release SHA.
6. Verify a real authorised editor can log in, preview, save and publish with
   appropriate roles. Conduct a controlled genuine enquiry with consent and
   observe the internal follow-up flow; do not fabricate bulk production leads.
7. Confirm owner-approved sender/DNS, mailbox receipt, donation destinations,
   image rights and content claims separately. A passing code or parity check
   is not a substitute for these operational approvals.

## If the audit reports a mismatch

Compare the externally observed SHA against the intended GitHub main SHA and
the VPS checkout. If the checkout matches but the health SHA is older, the
public worker might not have restarted; verify the service process before any
remediation. If health reports `unavailable`, verify that the app directory
is a Git checkout accessible at startup; do not manufacture a SHA. If the site
cannot be reached, triage DNS/TLS/Nginx/services before claiming anything
about deployment. Never auto-restart live services from public workflow code.
