from datetime import date, timedelta
from io import StringIO
from unittest.mock import patch

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from mission.lead_ops import follow_up_target
from mission.models import Enquiry, StaffDigestDelivery
from mission.management.commands.send_staff_digest import digest_summary


class LeadResponseTests(TestCase):
    def test_weekday_targets_skip_weekends(self):
        friday = date(2026, 11, 20)
        self.assertEqual(follow_up_target(friday, "partnership"), date(2026, 11, 23))
        self.assertEqual(follow_up_target(friday, "volunteer"), date(2026, 11, 24))
        self.assertEqual(follow_up_target(friday, "contact"), date(2026, 11, 24))
        self.assertEqual(follow_up_target(date(2026, 11, 23), "partnership"), date(2026, 11, 24))
        with self.assertRaises(ValueError):
            follow_up_target(friday, "unsupported")

    @override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
    def test_public_partnership_form_records_target(self):
        host = "hope-staging.163.245.212.15.sslip.io"
        client = Client(enforce_csrf_checks=True)
        request_opts = {
            "HTTP_HOST": host, "HTTP_X_FORWARDED_PROTO": "https",
            "HTTP_REFERER": "https://" + host + "/partner-with-us/",
            "HTTP_ORIGIN": "https://" + host,
        }
        response = client.get("/admin/login/", **request_opts)
        self.assertEqual(response.status_code, 200)
        csrf = response.cookies["csrftoken"].value
        data = {
            "kind": "partnership", "name": "Example Sponsor",
            "email": "sponsor@example.invalid",
            "organization": "Sample Foundation", "phone": "",
            "subject": "Corporate partnership",
            "message": "We would like to discuss supporting a community initiative.",
            "consent": "on", "website": "",
        }
        result = client.post(
            "/api/contact/", data, HTTP_X_CSRFTOKEN=csrf, **request_opts
        )
        self.assertEqual(result.status_code, 302)
        enquiry = Enquiry.objects.get(email="sponsor@example.invalid")
        self.assertEqual(enquiry.follow_up_on, follow_up_target(timezone.localdate(), "partnership"))
        self.assertIsNone(enquiry.assigned_to)
        self.assertEqual(enquiry.stage, "new")

    def _make_lead(self, **extra):
        fields = {
            "kind": "partnership", "name": "Private Sponsor Name",
            "email": "private-contact@example.invalid",
            "message": "Sensitive private proposal details are kept in Wagtail.",
            "follow_up_on": timezone.localdate() - timedelta(days=1),
        }
        fields.update(extra)
        return Enquiry.objects.create(**fields)

    def test_digest_previews_without_sending(self):
        self._make_lead()
        preview = StringIO()
        call_command("send_staff_digest", stdout=preview)
        self.assertIn("actionable=1", preview.getvalue())
        self.assertIn("PREVIEW_ONLY", preview.getvalue())
        self.assertFalse(StaffDigestDelivery.objects.exists())

    @override_settings(
        HIM_STAGING=False,
        HIM_NOTIFICATION_EMAIL="mission@example.invalid",
        DEFAULT_FROM_EMAIL="no-reply@lightworldtech.com",
    )
    @patch("mission.management.commands.send_staff_digest.delivery_enabled", return_value=True)
    @patch("mission.management.commands.send_staff_digest.send_mail", return_value=1)
    def test_daily_digest_sends_once_without_private_information(self, send, _enabled):
        self._make_lead()
        out = StringIO()
        call_command("send_staff_digest", "--send", stdout=out)
        self.assertIn("INTERNAL_DIGEST_SUBMITTED", out.getvalue())
        call_command("send_staff_digest", "--send", stdout=StringIO())
        send.assert_called_once()
        payload = send.call_args.kwargs["message"]
        self.assertIn("Actionable enquiries: 1", payload)
        self.assertIn("https://www.hopeinspiringmission.org/admin/growth/", payload)
        self.assertNotIn("Private Sponsor Name", payload)
        self.assertNotIn("private-contact@example.invalid", payload)
        self.assertNotIn("Sensitive private proposal details", payload)
        self.assertEqual(StaffDigestDelivery.objects.count(), 1)
        self.assertIsNotNone(StaffDigestDelivery.objects.get().sent_at)

    @override_settings(
        HIM_STAGING=False,
        HIM_NOTIFICATION_EMAIL="mission@example.invalid",
    )
    @patch("mission.management.commands.send_staff_digest.delivery_enabled", return_value=True)
    @patch("mission.management.commands.send_staff_digest.send_mail")
    def test_closed_requests_not_emailed(self, send, _enabled):
        self._make_lead(stage="closed")
        call_command("send_staff_digest", "--send", stdout=StringIO())
        send.assert_not_called()
        self.assertFalse(StaffDigestDelivery.objects.exists())

    @override_settings(
        HIM_STAGING=True,
        HIM_NOTIFICATION_EMAIL="mission@example.invalid",
    )
    @patch("mission.management.commands.send_staff_digest.delivery_enabled", return_value=True)
    @patch("mission.management.commands.send_staff_digest.send_mail")
    def test_staging_cannot_send_digest(self, send, _enabled):
        self._make_lead()
        with self.assertRaises(CommandError):
            call_command("send_staff_digest", "--send", stdout=StringIO())
        send.assert_not_called()

    @override_settings(
        HIM_STAGING=False,
        HIM_NOTIFICATION_EMAIL="mission@example.invalid",
    )
    @patch("mission.management.commands.send_staff_digest.delivery_enabled", return_value=True)
    @patch("mission.management.commands.send_staff_digest.send_mail", side_effect=RuntimeError("SMTP down"))
    def test_failed_mail_may_be_retried(self, send, _enabled):
        self._make_lead()
        with self.assertRaises(RuntimeError):
            call_command("send_staff_digest", "--send", stdout=StringIO())
        self.assertFalse(StaffDigestDelivery.objects.exists())

    def test_summary_prioritizes_unassigned_new_leads(self):
        self._make_lead(follow_up_on=timezone.localdate() + timedelta(days=3))
        self.assertEqual(digest_summary()["actionable"], 1)
        self.assertEqual(digest_summary()["new_unassigned"], 1)
        self.assertEqual(digest_summary()["overdue"], 0)
