# Controlled two-factor authentication for Hope Wagtail

**Status: implementation available, inactive by default.** The reviewed
integration is `wagtail-2fa==2.0.0` (Django OTP/TOTP), locked in
`requirements.txt`. Installing the package or deploying the release **does
not enable MFA**, change users, enroll a device or force a new login.

## Why it cannot simply be enabled automatically

The integration has **two separate phases**:

- **Enrollment:** `HIM_ADMIN_MFA_ENABLED=true` and
  `HIM_ADMIN_MFA_REQUIRED=false` exposes the Wagtail device-management
  interface but does **not** enforce OTP for any account yet. An authorised
  owner can enroll without losing dashboard access.
- **Enforcement:** `HIM_ADMIN_MFA_REQUIRED=true` switches to the strict
  `VerifyUserMiddleware` and requires every Wagtail staff user, including
  superusers, to complete TOTP or enrollment before using the CMS. The
  permission-group variant is intentionally not used for this phase because
  it can leave staff outside MFA.

The phased behavior is validated against the pinned package's middleware
implementation, not inferred solely from its general documentation.
Password-attack throttling remains active independently.

The independent `/django-admin/` password-only interface is **disabled when
the MFA integration is enabled**, to avoid a path around Wagtail's TOTP flow.
It remains unchanged in the disabled state. No public pages are affected.

## Safe deployment and readiness

- Commit review, green GitHub quality gate, locked dependencies and a verified
  backup come first. Do not alter settings or add a fake enrollee as a shortcut.
- The canonical Hope Python environment is
  `/home/lightworld/webapps/hope-wagtail/.venv`; use that environment
  **only**, with no additional permanent VPS release directories. After the
  green CI gate, the authorised operator installs the exact pinned package
  in this venv. The guarded release script refuses to apply if it is missing.
- The two private deployment flags are:
  `HIM_ADMIN_MFA_ENABLED=false` and `HIM_ADMIN_MFA_REQUIRED=false` by
  default. The second cannot be true if the first is false.
- The read-only aggregate status command is:

  ```bash
  cd /home/lightworld/webapps/hope-wagtail
  .venv/bin/python manage.py audit_mission_mfa --json
  ```

  It reports only flags, package state, counts of active editors and
  confirmed owner TOTP devices; **no identity, password, OTP key or backup
  codes are displayed**. The tool cannot approve the deployment or prove
  that a human can retrieve or use their authenticator.

## Owner-controlled pilot activation (do not run unattended)

1. The owner and a backup site operator verify the correct Wagtail account,
   normal sign-in, secure account recovery and documented rollback access.
2. With the owner present, privately set
   `HIM_ADMIN_MFA_ENABLED=true` and
   `HIM_ADMIN_MFA_REQUIRED=false` in the existing approved production
   environment, while keeping all other private settings unchanged. No
   credentials or authenticator QR codes belong in GitHub or chat.
3. Apply the database migrations using that same authorised environment
   and the canonical `manage.py migrate --noinput`, then restart only the
   approved Hope public/CMS services, using the existing controlled process.
   This does not affect other Lightworld websites.
4. Have the authorised owner sign in through `/admin/`, follow the Wagtail
   MFA enrollment flow, scan the QR code privately and successfully complete
   an authenticator challenge. The integration uses TOTP compatible with
   common authenticator apps. **Never send codes or keys to an assistant.**
5. Confirm login from a fresh browser session, logout, expiry, assigned staff
   permissions, failed/expired code handling and a lost-device recovery drill
   using a documented authorised method. A password reset alone is not proof
   that MFA recovery works. Keep a second authorised recovery pathway.
6. Check `audit_mission_mfa --json` for an enrolled active owner and inspect
   the private staff enrollment checklist. Only after the organisation
   approves all affected users and recovery procedures, change
   `HIM_ADMIN_MFA_REQUIRED=true`, restart the approved services and
   re-check staff access. The `required` flag enforces group-wide MFA.
7. Mark MFA acceptance complete **only** after real staff sign-ins and
   recovery were verified. Green CI and an installed package are not enough.

**Rollback:** If enabling MFA interrupts access, the authorised operator with
out-of-band VPS access can set both flags back to `false` in the existing
private environment and restart the Hope services. Do not delete devices,
change database rows, reset owner passwords or reveal device secrets merely
to regain access. Check the release's existing backup and recovery plan.

## Technical QA

The normal release gate runs with MFA **disabled** and tests unchanged user
sessions/public routes. A separate isolated CI pass sets the following on an
in-memory SQLite test database only:

```bash
DJANGO_SETTINGS_MODULE=himsite.settings.test \
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=false \
python manage.py test mission.mfa_config_tests mission.mfa_enrollment_tests \
  --noinput

# Separate required-mode test process; all staff, not only permission groups:
DJANGO_SETTINGS_MODULE=himsite.settings.test \
HIM_ADMIN_MFA_ENABLED=true HIM_ADMIN_MFA_REQUIRED=true \
python manage.py test mission.mfa_config_tests mission.mfa_enforcement_tests \
  --noinput
```

It exercises the installed Wagtail/Django OTP hooks, published admin login
rendering, unverified owner access, TOTP-device enrollment counting and safe
redacted audit output; no real staff device or production database is used.
