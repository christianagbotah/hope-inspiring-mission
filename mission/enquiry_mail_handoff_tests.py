"""Durable, privacy-safe notification handoff status for real enquiries.

The SMTP server accepting a message is not proof of delivery to an inbox.
No tests send real email, and no visitor PII is exposed on the dashboard.
"""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from mission.models import Enquiry

SMTP_ENABLED = {
    "HIM_EMAIL_DELIVERY_ENABLED": True,
    "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "EMAIL_HOST": "smtp.example.invalid",
    "DEFAULT_FROM_EMAIL": "no-reply@example.invalid",
    "HIM_NOTIFICATION_EMAIL": "staff@example.invalid",
}
SMTP_DISABLED = {"HIM_EMAIL_DELIVERY_ENABLED": False}


class EnquiryMailHandoffTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.common = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
            "HTTP_REFERER": f"https://{self.host}/contact/",
            "HTTP_ORIGIN": f"https://{self.host}",
        }
        self.client = Client(enforce_csrf_checks=True)
        self.data = {
            "kind": "partnership", "name": "Private Contact",
            "email": "private@example.invalid",
            "message": "This private proposal should never appear in the mail dashboard.",
            "consent": "on", "website": "",
        }

    def submit(self):
        auth = self.client.get("/admin/login/", **self.common)
        csrf = auth.cookies["csrftoken"].value
        response = self.client.post(
            "/api/contact/", self.data,
            HTTP_X_CSRFTOKEN=csrf, **self.common,
        )
        return response

    @override_settings(**SMTP_ENABLED)
    @patch("mission.views.send_mail", return_value=1)
    def test_smtp_acceptance_is_recorded_not_inbox_delivery(self, send):
        response = self.submit()
        self.assertEqual(response.status_code, 302)
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.mail_handoff_status, "accepted")
        self.assertIsNotNone(enquiry.mail_handoff_at)
        self.assertIsNotNone(enquiry.follow_up_on)
        self.assertEqual(send.call_count, 1)
        self.assertNotIn(self.data["message"], send.call_args.kwargs["message"])
        self.assertNotIn(self.data["email"], send.call_args.kwargs["message"])

    @override_settings(**SMTP_ENABLED)
    @patch("mission.views.send_mail", return_value=0)
    def test_zero_messages_accepted_is_a_failed_submission(self, send):
        self.assertEqual(self.submit().status_code, 302)
        self.assertEqual(Enquiry.objects.get().mail_handoff_status, "failed")

    @override_settings(**SMTP_ENABLED)
    @patch("mission.views.send_mail", side_effect=ConnectionError("SMTP unavailable"))
    def test_smtp_exception_cannot_erase_enquiry_or_leak_error(self, send):
        response = self.submit()
        self.assertEqual(response.status_code, 302)
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.mail_handoff_status, "failed")
        self.assertIsNotNone(enquiry.follow_up_on)
        self.assertNotIn(b"SMTP unavailable", response.content)
        self.assertNotIn(b"SMTP unavailable", enquiry.message.encode())

    @override_settings(**SMTP_DISABLED)
    @patch("mission.views.send_mail")
    def test_disabled_mail_is_not_a_delivery_failure(self, send):
        self.assertEqual(self.submit().status_code, 302)
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.mail_handoff_status, "disabled")
        self.assertIsNone(enquiry.mail_handoff_at)
        send.assert_not_called()

    def test_legacy_enquiries_remain_unknown_without_fabricating_status(self):
        enquiry = Enquiry.objects.create(
            name="Older Record", email="legacy@example.invalid",
            message="A real record from before handoff tracking.",
        )
        self.assertEqual(enquiry.mail_handoff_status, "unknown")
        self.assertIsNone(enquiry.mail_handoff_at)

    def test_statuses_are_not_editable_from_the_enquiry_model_form(self):
        self.assertFalse(Enquiry._meta.get_field("mail_handoff_status").editable)
        self.assertFalse(Enquiry._meta.get_field("mail_handoff_at").editable)


class HandoffDashboardTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.common = {"HTTP_HOST": self.host, "HTTP_X_FORWARDED_PROTO": "https"}
        self.admin = get_user_model().objects.create_superuser(
            "mail_handoff_admin", "admin@example.invalid", "Test-Pass-123"
        )

    def lead(self, status):
        lead = Enquiry.objects.create(
            kind="partnership",
            name="SECRET VISITOR NAME",
            email="secret@example.invalid",
            message="SECRET VISITOR MESSAGE",
        )
        Enquiry.objects.filter(pk=lead.pk).update(
            mail_handoff_status=status,
            mail_handoff_at=timezone.now() if status != "unknown" else None,
        )
        return lead

    def test_private_dashboard_aggregates_mail_handoff_without_message_content(self):
        self.lead("accepted")
        failed = self.lead("failed")
        self.lead("disabled")
        self.lead("attempting")
        self.lead("unknown")
        self.client.force_login(self.admin)
        result = self.client.get("/admin/growth/", **self.common)
        self.assertEqual(result.status_code, 200)
        counts = result.context["mail_handoff_counts"]
        self.assertEqual(counts["accepted"], 1)
        self.assertEqual(counts["failed"], 1)
        self.assertEqual(counts["disabled"], 1)
        self.assertEqual(counts["attempting"], 1)
        self.assertEqual(counts["unknown"], 1)
        self.assertContains(result, "Enquiry notification handoff")
        self.assertContains(result, "Accepted does not mean received in an inbox.")
        self.assertContains(result, f"/admin/snippets/mission/enquiry/edit/{failed.pk}/")
        self.assertIn("no-store", result["Cache-Control"])
        self.assertIn("noindex", result["X-Robots-Tag"])
        self.assertNotContains(result, "SECRET VISITOR MESSAGE")
        self.assertNotContains(result, "secret@example.invalid")

    def test_no_public_access_to_private_notification_status(self):
        self.lead("failed")
        self.assertEqual(
            self.client.get("/admin/growth/", **self.common).status_code, 302
        )
        staff = get_user_model().objects.create_user(
            "ordinary_staff", "staff@example.invalid", "dummy-password",
            is_staff=True,
        )
        self.client.force_login(staff)
        self.assertEqual(
            self.client.get("/admin/growth/", **self.common).status_code, 302
        )
