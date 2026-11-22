"""Truthful campaign-tag response metrics across the private dashboard/report/CSV."""
from datetime import date, datetime, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from wagtail.models import Site

from mission.management_reporting import collected_month
from mission.models import Enquiry
from mission.outreach_measurement import campaign_response_summary


class OutreachMeasurementTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        self.opts = {
            "HTTP_HOST": self.site.hostname,
            "HTTP_X_FORWARDED_PROTO": "https",
        }
        self.admin = get_user_model().objects.create_superuser(
            "growth_metrics_admin", "admin@example.invalid", "dummy-password"
        )
        self.client.force_login(self.admin)

    def lead(self, *, kind="partnership", tag="initiative-literacy", stage="new"):
        return Enquiry.objects.create(
            kind=kind,
            name="PRIVATE VISITOR NAME",
            email="PRIVATE-EMAIL@example.invalid",
            message="PRIVATE VISITOR MESSAGE NOT FOR REPORTS",
            outreach_campaign=tag,
            referral_source="whatsapp",
            stage=stage,
        )

    def test_aggregated_breakdown_separates_interest_from_staff_status(self):
        self.lead(kind="partnership", tag="initiative-literacy", stage="won")
        self.lead(kind="partnership", tag="initiative-literacy", stage="new")
        self.lead(kind="volunteer", tag="initiative-literacy")
        self.lead(kind="contact", tag="volunteer-recruitment")
        self.lead(kind="contact", tag="")
        summary = campaign_response_summary(Enquiry.objects.all())
        self.assertEqual(summary["tagged_enquiries"], 4)
        self.assertEqual(summary["untagged_enquiries"], 1)
        self.assertEqual(summary["other_tagged_enquiries"], 0)
        self.assertEqual(summary["rows"][0]["outreach_campaign"], "initiative-literacy")
        self.assertEqual(summary["rows"][0]["enquiries"], 3)
        self.assertEqual(summary["rows"][0]["partnership"], 2)
        self.assertEqual(summary["rows"][0]["volunteer"], 1)
        self.assertEqual(summary["rows"][0]["contact"], 0)
        self.assertEqual(summary["rows"][0]["partnerships_marked_established"], 1)
        self.assertNotIn("PRIVATE VISITOR", str(summary))
        self.assertNotIn("PRIVATE-EMAIL", str(summary))

    def test_dashboard_report_and_csv_include_counts_not_personal_information(self):
        self.lead(kind="partnership", stage="won")
        self.lead(kind="volunteer", tag="volunteer-recruitment")
        self.lead(kind="contact", tag="")
        dashboard = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(dashboard.status_code, 200)
        self.assertContains(dashboard, "Outreach campaigns generating enquiries")
        # The dashboard has a separate, explicitly private recent-enquiries
        # table; campaign *aggregates* must not expose personal details.
        rows = dashboard.context["outreach_campaign_response"]["rows"]
        self.assertEqual(len(rows), 2)
        self.assertNotIn("PRIVATE VISITOR", str(rows))
        self.assertIn("no-store", dashboard["Cache-Control"])

        now_month = timezone.localdate().strftime("%Y-%m")
        report = self.client.get(
            f"/admin/growth/report/?month={now_month}", **self.opts
        )
        self.assertEqual(report.status_code, 200)
        self.assertContains(report, "Which outreach messages received enquiries?")
        self.assertContains(report, "initiative-literacy")
        self.assertContains(report, "volunteer-recruitment")
        self.assertNotContains(report, "PRIVATE VISITOR NAME")
        self.assertNotContains(report, "PRIVATE VISITOR MESSAGE")
        self.assertNotContains(report, "PRIVATE-EMAIL")

        csv = self.client.get(
            f"/admin/growth/export.csv?month={now_month}", **self.opts
        )
        self.assertEqual(csv.status_code, 200)
        self.assertIn(b"outreach_campaign_enquiries,initiative-literacy,1", csv.content)
        self.assertIn(b"outreach_campaign_partner", csv.content)
        self.assertIn(b"outreach_campaign_tagged,all_campaigns,2", csv.content)
        self.assertIn(b"outreach_campaign_untagged,none,1", csv.content)
        self.assertNotIn(b"PRIVATE VISITOR NAME", csv.content)
        self.assertNotIn(b"PRIVATE-EMAIL", csv.content)
        self.assertIn("no-store", csv["Cache-Control"])
        self.assertIn("noindex", csv["X-Robots-Tag"])

    def test_report_preserves_month_boundaries_and_start_date_disclosure(self):
        current_month = date(2026, 12, 1)
        current = self.lead(tag="initiative-current")
        Enquiry.objects.filter(pk=current.pk).update(
            received_at=timezone.make_aware(datetime(2026, 12, 3, 9, 0))
        )
        past = self.lead(tag="initiative-older")
        previous_month_end = current_month - timedelta(days=1)
        past_timestamp = timezone.make_aware(
            datetime.combine(previous_month_end, datetime.min.time())
        )
        Enquiry.objects.filter(pk=past.pk).update(received_at=past_timestamp)
        result = collected_month(current_month)
        self.assertEqual(result["outreach_campaign_response"]["tagged_enquiries"], 1)
        self.assertEqual(
            result["outreach_campaign_response"]["rows"][0]["outreach_campaign"],
            "initiative-current",
        )
        self.assertFalse(collected_month(date(2026, 10, 1))["measurement_available"])

    def test_dashboard_and_report_show_top_twelve_csv_has_all_campaign_tags(self):
        for index in range(14):
            self.lead(tag=f"initiative-{index:02}")
        summary = campaign_response_summary(Enquiry.objects.all())
        self.assertEqual(len(summary["rows"]), 12)
        self.assertEqual(summary["other_tagged_enquiries"], 2)
        self.assertEqual(
            campaign_response_summary(Enquiry.objects.all(), limit=None)[
                "other_tagged_enquiries"
            ], 0,
        )
        dashboard = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(
            dashboard.context["outreach_campaign_response"]["other_tagged_enquiries"], 2
        )
        month = timezone.localdate().strftime("%Y-%m")
        csv = self.client.get(f"/admin/growth/export.csv?month={month}", **self.opts)
        self.assertEqual(csv.status_code, 200)
        self.assertIn(b"outreach_campaign_enquiries,initiative-13,1", csv.content)
        self.assertIn(b"outreach_campaign_other_top_12,other,2", csv.content)

    def test_anonymous_and_non_superusers_cannot_read_campaign_breakdown(self):
        self.lead()
        self.client.logout()
        for route in ("/admin/growth/", "/admin/growth/report/", "/admin/growth/export.csv"):
            self.assertEqual(self.client.get(route, **self.opts).status_code, 302)
        staff = get_user_model().objects.create_user(
            "metrics_staff", "staff@example.invalid", "dummy-password",
            is_staff=True,
        )
        self.client.force_login(staff)
        for route in ("/admin/growth/", "/admin/growth/report/", "/admin/growth/export.csv"):
            self.assertEqual(self.client.get(route, **self.opts).status_code, 302)
