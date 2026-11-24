"""Mandatory Wagtail MFA must protect owners and ordinary staff, not only groups.

Runs only in a dedicated, isolated test process with both MFA flags true.
Never turns on production MFA or tests real login credentials.
"""
from unittest import skipUnless

from django.apps import apps
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase


@skipUnless(
    getattr(settings, "HIM_ADMIN_MFA_ENABLED", False)
    and getattr(settings, "HIM_ADMIN_MFA_REQUIRED", False),
    "Mandatory mode requires an isolated opt-in test environment",
)
class MFAEnforcementTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_superuser(
            username="mfa-owner-required-test",
            email="mfa-required-owner@example.invalid",
            password="test-only-credential",
        )

    def test_required_mode_enforces_all_staff_without_group_exception(self):
        self.assertTrue(settings.WAGTAIL_2FA_REQUIRED)
        self.assertIn(
            "wagtail_2fa.middleware.VerifyUserMiddleware",
            settings.MIDDLEWARE,
        )
        self.assertNotIn(
            "wagtail_2fa.middleware.VerifyUserPermissionsMiddleware",
            settings.MIDDLEWARE,
        )
        self.assertTrue(apps.is_installed("django_otp.plugins.otp_totp"))

    def test_owner_without_authenticator_redirected_to_setup(self):
        self.client.force_login(self.owner)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/2fa/devices/new", response["Location"])

    def test_owner_with_device_needs_fresh_otp_verification(self):
        TOTPDevice = apps.get_model("otp_totp", "TOTPDevice")
        TOTPDevice.objects.create(
            user=self.owner, name="Test authenticator", confirmed=True
        )
        self.client.force_login(self.owner)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/2fa/auth", response["Location"])

    def test_staff_without_permission_group_still_required_to_enroll(self):
        staff = get_user_model().objects.create_user(
            username="mfa-ordinary-staff",
            password="test-only-staff-credential",
            is_staff=True,
        )
        self.client.force_login(staff)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/2fa/devices/new", response["Location"])

    def test_public_and_login_routes_work_but_django_admin_bypass_closed(self):
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/admin/login/").status_code, 200)
        self.assertEqual(self.client.get("/django-admin/login/").status_code, 404)
