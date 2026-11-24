# Administrator login protection and MFA rollout

## Shared failed-login protection

Both the Wagtail editor login (`/admin/login/`) and the separate Django
administration login (`/django-admin/login/`) now block **further POSTs**
after **10 failed authentication attempts in 15 minutes** from the same
client IP. The response is HTTP 429 with a 15-minute `Retry-After` value;
public forms, site pages, admin GET requests and already-authenticated
editor sessions are not touched.

The throttle uses existing PostgreSQL-backed `SubmissionAttempt` records
shared by all web workers. Only an HMAC-SHA256 identifier derived from the
trusted client IP is recorded. **Never** store or print the raw IP, username,
password, email, request body, browser fingerprint or login failure reason.
The site's existing retention job removes old hashed attempt records after
two days; records older than 15 minutes are not counted.

We trust `X-Real-IP` only when the request originated with the local Nginx
reverse proxy. Untrusted client-supplied `X-Forwarded-For` is ignored.

**Shared offices or mobile-network NAT:** multiple administrators can share
an IP. After 10 recent failures, users behind that IP may temporarily be
blocked from password sign-in, including with correct credentials. No account
is permanently locked or disabled. Owners should use their existing secure
password-recovery method or wait for the 15-minute window, rather than
disabling the shared security control. Investigate suspected attacks safely
using authorised server access; do not expose attempts publicly.

## MFA is an independent owner activation

Administrator password throttling is not MFA. The next step is to install
and safely test Wagtail-compatible TOTP authentication in an isolated
environment. The current maintained `wagtail-2fa` integration documents
Wagtail/Django 8.x/5.2 support and uses `django-otp`. **Do not enable
mandatory MFA blindly**, as forcing verification before the owner and staff
enrol authenticator devices and verify recovery options can lock them out.

A controlled rollout should involve an authorised owner administrator:
1. Verify the owner's existing Wagtail login and password-reset route.
2. Test installation and migrations in an isolated copy and verify role
   access and session policies, then promote through the guarded release.
3. Enrol at least one authorised owner with TOTP on a device they control;
   store recovery details securely outside the website.
4. Test login, logout, password resets, session expiry, lost-device recovery,
   assigned staff access and emergency rollback with the owner.
5. Only then enforce MFA for all Wagtail staff and certify that access is
   protected. No assistant/operator should generate or retain an owner's
   TOTP secret or recovery code.

## Verification

The `mission.admin_login_guard_tests` suite covers actual unsuccessful
Wagtail password submissions, shared database counts, 429, 15-minute
expiry, trusted-proxy handling, non-admin routes and privacy. CI runs
these tests in an isolated SQLite database only. Live acceptance is
read-only; it does **not** deliberately send failed passwords against
the real public login.
