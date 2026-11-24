"""Staged MFA configuration must never silently lock out administrators."""
import json
import os
import subprocess
import sys
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase


class MFAConfigurationTests(SimpleTestCase):
    def test_flags_and_middleware_agree_with_rollout_setting(self):
        self.assertEqual(
            settings.HIM_ADMIN_MFA_ENABLED,
            "wagtail_2fa" in settings.INSTALLED_APPS,
        )
        optional = "wagtail_2fa.middleware.VerifyUserPermissionsMiddleware"
        enforced = "wagtail_2fa.middleware.VerifyUserMiddleware"
        mfa = enforced if settings.HIM_ADMIN_MFA_REQUIRED else optional
        self.assertEqual(settings.HIM_ADMIN_MFA_ENABLED, mfa in settings.MIDDLEWARE)
        self.assertNotIn(
            optional if settings.HIM_ADMIN_MFA_REQUIRED else enforced,
            settings.MIDDLEWARE,
        )
        self.assertFalse(
            settings.HIM_ADMIN_MFA_REQUIRED and not settings.HIM_ADMIN_MFA_ENABLED
        )
        if settings.HIM_ADMIN_MFA_ENABLED:
            self.assertIn("django_otp", settings.INSTALLED_APPS)
            self.assertIn("django_otp.plugins.otp_totp", settings.INSTALLED_APPS)
            self.assertEqual(
                settings.MIDDLEWARE.index(mfa),
                settings.MIDDLEWARE.index(
                    "django.contrib.auth.middleware.AuthenticationMiddleware"
                ) + 1,
            )
            self.assertEqual(
                settings.WAGTAIL_2FA_REQUIRED, settings.HIM_ADMIN_MFA_REQUIRED
            )

    def test_enforcement_without_integration_is_refused_at_startup(self):
        env = {
            **os.environ,
            "DJANGO_SETTINGS_MODULE": "himsite.settings.test",
            "HIM_ADMIN_MFA_ENABLED": "false",
            "HIM_ADMIN_MFA_REQUIRED": "true",
            "DJANGO_SECRET_KEY": "isolated-only-not-production",
        }
        result = subprocess.run(
            [sys.executable, "-c", "import django; django.setup()"],
            cwd=Path(__file__).resolve().parent.parent,
            env=env,
            capture_output=True, text=True, timeout=25,
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(
            "HIM_ADMIN_MFA_REQUIRED cannot be true",
            result.stderr,
        )


class MFADisabledAuditTests(SimpleTestCase):
    def test_disabled_audit_is_non_destructive_and_aggregate_only(self):
        if settings.HIM_ADMIN_MFA_ENABLED:
            self.skipTest("Disabled mode tested in main release configuration")
        stream = StringIO()
        call_command("audit_mission_mfa", "--json", stdout=stream)
        result = json.loads(stream.getvalue())
        self.assertFalse(result["mfa_integration_enabled"])
        self.assertFalse(result["owner_enrollment_verified"])
        self.assertFalse(result["all_wagtail_editors_required"])
        self.assertTrue(result["audit_read_only"])
        self.assertEqual(
            result["status"], "disabled_pending_owner_controlled_activation"
        )
        self.assertNotIn("password", stream.getvalue().lower())
        self.assertNotIn("secret", stream.getvalue().lower())
