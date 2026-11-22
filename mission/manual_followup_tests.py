"""Read-only email DNS checks and assigned-owner manual response workflow."""
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from wagtail.models import Site

from mission.management.commands.audit_mission_mail_dns import assess_mail_dns
from mission.models import Enquiry, EnquiryStaffAction
from mission.templatetags.mission_followup import manual_reply_link


class ManualMailDraftUnitTests(SimpleTestCase):
    def test_generic_reply_draft_contains_no_original_private_message(self):
        for kind in ("contact", "volunteer", "partnership"):
            with self.subTest(kind=kind):
                enquiry = Enquiry(
                    kind=kind, name="Private Person",
                    email="reply+help@example.invalid",
                    message="Confidential proposal with private financial details",
                )
                uri = manual_reply_link(enquiry)
                parts = urlsplit(uri)
                self.assertEqual(parts.scheme, "mailto")
                self.assertEqual(parts.path, "reply+help@example.invalid")
                params = parse_qs(parts.query)
                self.assertIn("Hope Inspiring Mission", params["subject"][0])
                self.assertIn("Thank you for contacting", params["body"][0])
                self.assertNotIn(enquiry.message, uri)
                self.assertNotIn("Private Person", uri)

    def test_untrusted_historical_emails_cannot_inject_mailto_headers(self):
        for bad in ("", "missing-at-sign", "a@b.invalid?subject=malicious",
                    "a@b.invalid\r\nBcc:x@example.invalid", "a@b.invalid#fragment",
                    "a@b.invalid&cc=another@example.invalid"):
            with self.subTest(address=bad):
                self.assertEqual(manual_reply_link(Enquiry(email=bad)), "")
        self.assertEqual(manual_reply_link(None), "")

    def test_encoded_email_rejects_unsafe_chars_and_subject_is_kind_specific(self):
        partnership = Enquiry(kind="partnership", email="sponsor@example.invalid")
        volunteer = Enquiry(kind="volunteer", email="helper@example.invalid")
        a = parse_qs(urlsplit(manual_reply_link(partnership)).query)["subject"][0]
        b = parse_qs(urlsplit(manual_reply_link(volunteer)).query)["subject"][0]
        self.assertIn("partnership", a)
        self.assertIn("volunteer", b)


class PrivateOwnerReplyTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        self.opts = {"HTTP_HOST": self.site.hostname}
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            "reply_admin", "admin@example.invalid", "test-secret"
        )
        self.other = User.objects.create_superuser(
            "reply_other", "other@example.invalid", "test-secret"
        )
        self.staff = User.objects.create_user(
            "reply_staff", "staff@example.invalid", "test-secret",
            is_staff=True,
        )
        self.owned = Enquiry.objects.create(
            kind="partnership", name="Private Partner",
            email="partner@example.invalid",
            message="Confidential partner enquiry",
            assigned_to=self.admin,
        )
        self.unassigned = Enquiry.objects.create(
            kind="volunteer", name="Private Volunteer",
            email="volunteer@example.invalid",
            message="Confidential volunteer enquiry",
        )

    @patch("mission.views.send_mail")
    def test_only_assigned_owner_has_manual_email_draft_link(self, mail):
        self.client.force_login(self.admin)
        result = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(result.status_code, 200)
        markup = result.content.decode()
        self.assertIn("Draft email reply", markup)
        self.assertIn("mailto:partner@example.invalid?", markup)
        self.assertNotIn("mailto:volunteer@example.invalid?", markup)
        self.assertIn("nothing is sent yet", markup)
        self.assertIn("no-store", result["Cache-Control"])
        mail.assert_not_called()
        self.assertFalse(EnquiryStaffAction.objects.exists())

        self.client.force_login(self.other)
        result = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(result.status_code, 200)
        self.assertNotIn("Draft email reply", result.content.decode())

    def test_non_superusers_cannot_see_email_draft_links(self):
        self.client.force_login(self.staff)
        self.assertEqual(
            self.client.get("/admin/growth/", **self.opts).status_code, 302
        )
        self.client.logout()
        self.assertEqual(
            self.client.get("/admin/growth/", **self.opts).status_code, 302
        )


class MailDnsRouteTests(SimpleTestCase):
    def test_existing_mx_needs_a_real_address_and_single_spf_dmarc_policy(self):
        root = "hopeinspiringmission.org"
        answers = {
            ("MX", root): ["10 mail.hopeinspiringmission.org."],
            ("A", "mail.hopeinspiringmission.org"): ["163.245.212.15"],
            ("TXT", root): ["v=spf1 mx ~all", "v=spf1 a ~all"],
            ("TXT", "_dmarc." + root): [
                "v=DMARC1; p=none", "v=DMARC1; p=reject"
            ],
        }
        report = assess_mail_dns(
            root, root, lookup=lambda kind, name: answers.get((kind, name), [])
        )
        self.assertEqual(report["organization_mx_hosts"],
                         ["mail.hopeinspiringmission.org"])
        self.assertTrue(report["organization_mx_present"])
        self.assertTrue(report["organization_mx_host_dns_resolves"])
        self.assertEqual(report["organization_spf_record_count"], 2)
        self.assertEqual(report["organization_dmarc_record_count"], 2)
        self.assertTrue(report["organization_spf_has_multiple_records"])
        self.assertTrue(report["organization_dmarc_has_multiple_records"])
        self.assertFalse(report["organization_spf_present"])
        self.assertFalse(report["organization_dmarc_present"])
        self.assertTrue(report["needs_sender_dns_setup"])

    def test_null_mx_and_unresolvable_mailhost_are_not_reported_as_ready(self):
        root = "hopeinspiringmission.org"
        null = assess_mail_dns(
            root, root, lookup=lambda kind, name: ["0 ."] if kind == "MX" else []
        )
        self.assertFalse(null["organization_mx_present"])
        self.assertEqual(null["organization_mx_hosts"], [])
        self.assertFalse(null["organization_mx_host_dns_resolves"])
        incomplete = assess_mail_dns(
            root, root,
            lookup=lambda kind, name: ["10 mail.hopeinspiringmission.org."]
            if kind == "MX" else [],
        )
        self.assertTrue(incomplete["organization_mx_present"])
        self.assertFalse(incomplete["organization_mx_host_dns_resolves"])
