"""Tests for sender-identity transparency and the complete staff follow-up queues."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from wagtail.models import Site

from mission.mail_readiness import email_readiness_for_site
from mission.management.commands.audit_mission_mail_dns import assess_mail_dns
from mission.models import Enquiry


class MailReadinessTests(SimpleTestCase):
    @override_settings(
        DEFAULT_FROM_EMAIL="Hope Office <no-reply@lightworldtech.com>",
        EMAIL_HOST="127.0.0.1",
        EMAIL_PORT=25,
        EMAIL_USE_TLS=False,
        EMAIL_USE_SSL=False,
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        HIM_EMAIL_DELIVERY_ENABLED=True,
    )
    def test_local_handoff_is_not_mistaken_for_external_tls_or_inbox_proof(self):
        result = email_readiness_for_site("www.hopeinspiringmission.org")
        self.assertEqual(result["sender_domain"], "lightworldtech.com")
        self.assertEqual(result["organization_domain"], "hopeinspiringmission.org")
        self.assertTrue(result["local_handoff"])
        self.assertTrue(result["outbound_enabled"])
        self.assertTrue(result["sender_review_needed"])
        self.assertIn("separate checks", result["transport_note"])

    @override_settings(
        DEFAULT_FROM_EMAIL="notifications@hopeinspiringmission.org",
        EMAIL_HOST="smtp.mailprovider.example",
        EMAIL_PORT=587,
        EMAIL_USE_TLS=True,
        EMAIL_USE_SSL=False,
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        HIM_EMAIL_DELIVERY_ENABLED=True,
    )
    def test_authorized_mission_sender_would_be_aligned_but_not_delivery_proof(self):
        result = email_readiness_for_site("hopeinspiringmission.org")
        self.assertFalse(result["sender_review_needed"])
        self.assertFalse(result["local_handoff"])
        self.assertTrue(result["sender_matches_organization"])
        self.assertIn("verification", result["transport_note"])

    def test_dns_audit_reports_both_domains_without_misrepresenting_policy(self):
        dns = {
            ("MX", "hopeinspiringmission.org"): ["10 mail.hopeinspiringmission.org."],
            ("TXT", "hopeinspiringmission.org"): ["google-site-verification=abc"],
            ("TXT", "_dmarc.hopeinspiringmission.org"): [],
            ("TXT", "lightworldtech.com"): ["v=spf1 a mx ~all"],
            ("TXT", "_dmarc.lightworldtech.com"): ["v=DMARC1; p=none"],
        }
        result = assess_mail_dns(
            "hopeinspiringmission.org", "lightworldtech.com",
            lookup=lambda kind, domain: dns.get((kind, domain), []),
        )
        self.assertTrue(result["organization_mx_present"])
        self.assertFalse(result["organization_spf_present"])
        self.assertFalse(result["organization_dmarc_present"])
        self.assertTrue(result["sender_spf_present"])
        self.assertTrue(result["sender_dmarc_present"])
        self.assertFalse(result["sender_is_organization"])
        self.assertTrue(result["needs_sender_dns_setup"])
        self.assertIn("does not verify", result["limitations"])

    def test_dns_audit_recognizes_authenticated_organization(self):
        def lookup(kind, domain):
            return {
                ("MX", "hopeinspiringmission.org"): ["10 mail.hopeinspiringmission.org."],
                ("TXT", "hopeinspiringmission.org"): ["v=spf1 mx -all"],
                ("TXT", "_dmarc.hopeinspiringmission.org"): ["v=DMARC1; p=quarantine"],
            }.get((kind, domain), [])
        result = assess_mail_dns(
            "hopeinspiringmission.org", "hopeinspiringmission.org",
            lookup=lookup,
        )
        self.assertTrue(result["sender_is_organization"])
        self.assertFalse(result["needs_sender_dns_setup"])
        self.assertTrue(result["sender_spf_present"])
        self.assertTrue(result["sender_dmarc_present"])


class FullFollowupQueueTests(TestCase):
    def setUp(self):
        self.admin = get_user_model().objects.create_superuser(
            "queue_admin", "queue@example.invalid", "TestPassword1234!"
        )
        self.client.force_login(self.admin)
        self.site = Site.objects.get(is_default_site=True)
        self.opts = {"HTTP_HOST": self.site.hostname}
        today = timezone.localdate()
        self.due = Enquiry.objects.create(
            kind="contact", name="Due Enquiry", email="due@example.invalid",
            message="Please call", follow_up_on=today,
        )
        self.future = Enquiry.objects.create(
            kind="partnership", name="Future Enquiry", email="future@example.invalid",
            message="Partnership request", assigned_to=self.admin,
            follow_up_on=today + timedelta(days=5),
        )
        self.unscheduled = Enquiry.objects.create(
            kind="volunteer", name="Unscheduled Enquiry",
            email="unscheduled@example.invalid", message="Volunteering",
            assigned_to=self.admin, follow_up_on=None,
        )
        self.closed = Enquiry.objects.create(
            kind="contact", name="Closed Enquiry", email="closed@example.invalid",
            message="Resolved", stage="closed",
            follow_up_on=today + timedelta(days=7),
        )

    def test_future_and_unscheduled_open_enquiries_are_visible_and_actionable(self):
        response = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Upcoming scheduled follow-ups")
        self.assertContains(response, "Open enquiries without a scheduled date")
        self.assertContains(response, "Email notification readiness")
        self.assertIn(self.future, response.context["upcoming_followups"])
        self.assertIn(self.unscheduled, response.context["unscheduled_followups"])
        self.assertIn(self.due, response.context["follow_up_queue"])
        self.assertNotIn(self.closed, response.context["upcoming_followups"])
        self.assertNotIn(self.closed, response.context["unscheduled_followups"])
        self.assertContains(response, f"/admin/growth/enquiries/{self.future.pk}/action/")
        self.assertContains(response, f"/admin/growth/enquiries/{self.unscheduled.pk}/action/")
        self.assertContains(response, "contact_confirm")
        self.assertContains(response, "Record contact")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])

    def test_future_and_unscheduled_queues_hide_from_unauthorized_visitors(self):
        self.client.logout()
        response = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(b"Future Enquiry", response.content)
