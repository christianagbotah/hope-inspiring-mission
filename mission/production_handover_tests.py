"""Owner handover dashboard stays private, factual and aggregate-only."""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from wagtail.models import Site

from mission.models import Enquiry, SiteIdentity
from mission.production_handover import production_handover_for_site


class OwnerHandoverTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        self.options = {"HTTP_HOST": self.site.hostname}
        User = get_user_model()
        self.owner = User.objects.create_superuser(
            username="owner_handover_test",
            email="owner-handover@example.invalid",
            password="test-only-strong-password",
        )
        self.other = User.objects.create_user(
            username="editor_handover_test",
            password="test-only-editor-password",
            is_staff=True,
        )
        Enquiry.objects.create(
            kind="contact", name="PRIVATE CONTACT NAME",
            email="private-contact@example.invalid",
            message="This private enquiry needs a real staff owner.",
        )
        SiteIdentity.for_site(self.site)

    def test_only_superuser_can_see_private_handover(self):
        self.assertEqual(self.client.get("/admin/growth/", **self.options).status_code, 302)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get("/admin/growth/", **self.options).status_code, 302)
        self.client.force_login(self.owner)
        response = self.client.get("/admin/growth/", **self.options)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("private", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertContains(response, "Production handover")
        self.assertContains(response, "final operational sign-off is still pending")
        self.assertContains(response, "/admin/2fa/devices/new", count=0)

    def test_pending_actions_are_grounded_not_auto_certified(self):
        info = production_handover_for_site(self.site)
        self.assertTrue(info["pending_owner_acceptance"])
        self.assertEqual(info["approved_giving_channel_count"], 0)
        self.assertEqual(info["open_enquiry_count"], 1)
        self.assertEqual(info["active_editor_count"], 2)
        rows = {row["title"]: row for row in info["rows"]}
        self.assertEqual(len(rows), 5)
        self.assertEqual(
            rows["Administrator MFA"]["status"], "Enrollment not enabled"
        )
        self.assertEqual(
            rows["Donation receiving accounts"]["status"],
            "No real giving destination approved",
        )
        self.assertIn("1 unassigned", rows["Enquiry follow-up"]["status"])
        self.assertEqual(rows["Enquiry follow-up"]["href"], "/admin/growth/#follow-up-queue")
        self.assertEqual(rows["Organisational email"]["href"], "#email-notification-readiness")
        text = repr(info)
        self.assertNotIn("private-contact@example.invalid", text)
        self.assertNotIn("PRIVATE CONTACT NAME", text)
        self.assertNotIn("test-only-strong-password", text)

    @override_settings(
        HIM_ADMIN_MFA_ENABLED=True,
        HIM_ADMIN_MFA_REQUIRED=False,
    )
    @patch("mission.production_handover._owner_mfa_counts", return_value=0)
    def test_enrollment_phase_never_claims_enforcement(self, _counts):
        info = production_handover_for_site(self.site)
        self.assertTrue(info["mfa_integration_enabled"])
        self.assertFalse(info["mfa_required"])
        mfa = info["rows"][0]
        self.assertIn("owner action required", mfa["status"])
        self.assertEqual(mfa["href"], "/admin/2fa/devices/new")
        self.assertTrue(info["pending_owner_acceptance"])

    @override_settings(
        HIM_ADMIN_MFA_ENABLED=True,
        HIM_ADMIN_MFA_REQUIRED=False,
    )
    @patch("mission.production_handover._owner_mfa_counts", return_value=1)
    def test_enrolled_owner_still_requires_recovery_verification(self, _counts):
        info = production_handover_for_site(self.site)
        self.assertIn("test recovery before enforcement", info["rows"][0]["status"])
        self.assertTrue(info["pending_owner_acceptance"])

    @override_settings(
        HIM_ADMIN_MFA_ENABLED=True,
        HIM_ADMIN_MFA_REQUIRED=True,
    )
    @patch("mission.production_handover._owner_mfa_counts", return_value=1)
    def test_required_mfa_does_not_falsely_complete_handover(self, _counts):
        info = production_handover_for_site(self.site)
        self.assertIn("verify staff recovery", info["rows"][0]["status"])
        self.assertTrue(info["pending_owner_acceptance"])

    def test_owner_dashboard_contains_action_targets_and_no_fake_success(self):
        self.client.force_login(self.owner)
        response = self.client.get("/admin/growth/", **self.options)
        html = response.content.decode()
        self.assertIn('id="owner-handover-title"', html)
        self.assertIn('id="email-notification-readiness"', html)
        self.assertIn('id="follow-up-queue"', html)
        self.assertIn('href="/admin/settings/mission/siteidentity/"', html)
        self.assertIn('href="/admin/editorial/"', html)
        self.assertIn("SMTP handoff", html)
        self.assertNotIn("All operational checks completed", html)
