"""MFA integration smoke tests; enabled only in isolated opt-in CI pass."""
import json
from io import StringIO
from unittest import skipUnless

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase


@skipUnless(
    getattr(settings, "HIM_ADMIN_MFA_ENABLED", False),
    "Integration is disabled for the ordinary public release",
)
class MFAEnrollmentIntegrationTests(TestCase):
    def setUp(self):
        self.superuser = get_user_model().objects.create_superuser(
            username="mfa-qa-owner",
            email="mfa-qa-owner@example.invalid",
            password="strong-test-password-not-an-actual-user-account",
        )

    def audit(self):
        output = StringIO()
        call_command("audit_mission_mfa", "--json", stdout=output)
        return json.loads(output.getvalue()), output.getvalue()

    def test_otp_integration_uses_optional_group_middleware(self):
        self.assertTrue(apps.is_installed("wagtail_2fa"))
        self.assertTrue(apps.is_installed("django_otp"))
        self.assertTrue(apps.is_installed("django_otp.plugins.otp_totp"))
        self.assertIn(
            "wagtail_2fa.middleware.VerifyUserPermissionsMiddleware",
            settings.MIDDLEWARE,
        )
        self.assertFalse(settings.WAGTAIL_2FA_REQUIRED)
        self.assertEqual(settings.WAGTAIL_2FA_OTP_TOTP_NAME,
                         "Hope Inspiring Mission")

    def test_independent_django_admin_is_disabled_during_mfa_pilot(self):
        self.assertEqual(self.client.get("/django-admin/login/").status_code, 404)

    def test_public_site_and_admin_login_still_render(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)
        self.assertEqual(self.client.get("/healthz/").status_code, 200)

    def test_audit_shows_owner_enrollment_pending_without_credential_details(self):
        info, raw = self.audit()
        self.assertTrue(info["mfa_integration_enabled"])
        self.assertTrue(info["totp_app_loaded"])
        self.assertFalse(info["all_wagtail_editors_required"])
        self.assertEqual(info["active_superusers"], 1)
        self.assertEqual(info["enrolled_active_superusers"], 0)
        self.assertFalse(info["owner_enrollment_verified"])
        self.assertEqual(info["status"], "owner_enrollment_pending")
        self.assertNotIn(self.superuser.username, raw)
        self.assertNotIn(self.superuser.email, raw)
        self.assertNotIn("password", raw.lower())
        self.assertNotIn("secret", raw.lower())

    def test_enrollment_audit_counts_only_confirmed_active_owner_devices(self):
        TOTPDevice = apps.get_model("otp_totp", "TOTPDevice")
        unconfirmed = TOTPDevice.objects.create(
            user=self.superuser,
            name="Owner unconfirmed authenticator", confirmed=False,
        )
        info, _ = self.audit()
        self.assertFalse(info["owner_enrollment_verified"])
        unconfirmed.confirmed = True
        unconfirmed.save(update_fields=["confirmed"])
        count_before = TOTPDevice.objects.count()
        info, raw = self.audit()
        self.assertTrue(info["owner_enrollment_verified"])
        self.assertEqual(info["enrolled_active_superusers"], 1)
        self.assertEqual(
            info["status"], "owner_enrolled_test_recovery_before_required"
        )
        self.assertEqual(TOTPDevice.objects.count(), count_before)
        self.assertNotIn(unconfirmed.key, raw)
        # Merely having an enrolled *inactive* owner is not readiness.
        self.superuser.is_active = False
        self.superuser.save(update_fields=["is_active"])
        info, _ = self.audit()
        self.assertFalse(info["owner_enrollment_verified"])

    def test_enrollment_phase_keeps_owner_admin_access_available(self):
        self.client.force_login(self.superuser)
        response = self.client.get("/admin/")
        # Device enrollment phase is deliberately not enforcement. The
        # owner can enrol before requiring TOTP on any existing account.
        self.assertEqual(response.status_code, 200)
        device_url = f"/admin/2fa/devices/{self.superuser.pk}"
        device_page = self.client.get(device_url)
        self.assertEqual(device_page.status_code, 200)
        self.assertContains(device_page, "2FA")
