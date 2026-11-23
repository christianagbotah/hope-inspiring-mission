"""Regression tests for genuine staff-attested first-contact metrics."""
from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from wagtail.models import Site

from mission.first_response_metrics import first_response_summary
from mission.models import Enquiry, EnquiryStaffAction
from mission.management_reporting import collected_month


class FirstResponseMetricsTests(TestCase):
    def setUp(self):
        self.now = timezone.now().replace(microsecond=0)
        self.start = self.now - timedelta(days=30)

    def enquiry(self, age_hours, *, kind="contact", stage="new"):
        e = Enquiry.objects.create(
            kind=kind, stage=stage, name="Private Visitor",
            email="sensitive@example.invalid",
            message="Do not display this visitor's private message.",
        )
        Enquiry.objects.filter(pk=e.pk).update(
            received_at=self.now-timedelta(hours=age_hours)
        )
        return Enquiry.objects.get(pk=e.pk)

    def audit(self, e, after_hours, action="contacted"):
        event = EnquiryStaffAction.objects.create(
            enquiry=e, action=action,
        )
        EnquiryStaffAction.objects.filter(pk=event.pk).update(
            occurred_at=e.received_at+timedelta(hours=after_hours)
        )

    def summary(self):
        return first_response_summary(
            Enquiry.objects.filter(received_at__gte=self.start,
                                   received_at__lte=self.now),
            as_of=self.now,
        )

    def test_only_first_attested_action_counts_and_median_is_correct(self):
        early = self.enquiry(100)
        self.audit(early, 0.1, action="claim")
        self.audit(early, 1)
        self.audit(early, 20)
        mid = self.enquiry(95, kind="partnership")
        self.audit(mid, 4)
        late = self.enquiry(90, kind="volunteer")
        self.audit(late, 60)
        unlogged = self.enquiry(80, stage="contacted")
        unlogged.contacted_at = self.now - timedelta(hours=70)
        unlogged.save(update_fields=["contacted_at"])
        self.enquiry(1)
        result = self.summary()
        self.assertEqual(result["enquiries"], 5)
        self.assertEqual(result["first_contact_recorded"], 3)
        self.assertEqual(result["without_audited_contact"], 2)
        self.assertEqual(result["without_contact_over_48h"], 1)
        self.assertEqual(result["matured_48h"], 4)
        self.assertEqual(result["matured_within_48h"], 2)
        self.assertEqual(result["matured_48h_pct"], 50.0)
        self.assertEqual(result["within_48h"], 2)
        self.assertEqual(result["median_recorded_response_hours"], 4.0)

    def test_no_eligible_cohort_is_not_misreported_as_zero_percent(self):
        self.enquiry(2)
        result = self.summary()
        self.assertEqual(result["enquiries"], 1)
        self.assertEqual(result["first_contact_recorded"], 0)
        self.assertEqual(result["matured_48h"], 0)
        self.assertIsNone(result["matured_48h_pct"])
        self.assertIsNone(result["median_recorded_response_hours"])

    def test_invalid_future_audit_is_not_fast_contact(self):
        lead = self.enquiry(72)
        self.audit(lead, 80)
        result = self.summary()
        self.assertEqual(result["invalid_timing"], 1)
        self.assertEqual(result["first_contact_recorded"], 0)
        self.assertEqual(result["without_contact_over_48h"], 1)

    def test_older_received_leads_are_excluded_from_cohort(self):
        self.enquiry(31*24)
        self.assertEqual(self.summary()["enquiries"], 0)

    def test_private_dashboard_contains_aggregates_not_sensitive_messages(self):
        lead = self.enquiry(85)
        admin = get_user_model().objects.create_superuser(
            "metrics-admin", "admin@example.invalid", "dummy-password"
        )
        self.client.force_login(admin)
        site = Site.objects.get(is_default_site=True)
        r = self.client.get("/admin/growth/", HTTP_HOST=site.hostname)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "First recorded responses")
        self.assertEqual(r.context["first_response_30d"]["enquiries"], 1)
        self.assertEqual(r.context["first_response_30d"]["without_contact_over_48h"], 1)
        self.assertNotContains(r, "sensitive@example.invalid")
        self.assertNotContains(r, "Do not display this visitor")
        self.assertIn("no-store", r["Cache-Control"])
        self.client.logout()
        self.assertEqual(
            self.client.get("/admin/growth/", HTTP_HOST=site.hostname).status_code,
            302,
        )

    def test_private_monthly_report_and_csv_show_cohort_based_metrics(self):
        lead = self.enquiry(70)
        self.audit(lead, 3)
        month = self.now.strftime("%Y-%m")
        admin = get_user_model().objects.create_superuser(
            "metrics-report", "admin@example.invalid", "dummy-password"
        )
        self.client.force_login(admin)
        site = Site.objects.get(is_default_site=True)
        args = {"HTTP_HOST": site.hostname}
        report = self.client.get("/admin/growth/report/?month="+month, **args)
        self.assertEqual(report.status_code, 200)
        self.assertContains(report, "Staff-recorded first response")
        self.assertNotContains(report, "sensitive@example.invalid")
        csv = self.client.get("/admin/growth/export.csv?month="+month, **args)
        self.assertEqual(csv.status_code, 200)
        self.assertIn("staff_first_response_first_contact_recorded", csv.content.decode())
        self.assertIn("staff_first_response_median_recorded_response_hours", csv.content.decode())
        self.assertNotIn("sensitive@example.invalid", csv.content.decode())
        self.assertIn("no-store", csv["Cache-Control"])
