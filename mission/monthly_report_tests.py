"""Regression tests for confidential, factual monthly management reporting."""
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.utils import timezone

from mission.management_reporting import (
    MONITORING_STARTED, collected_month, comparison_label,
    management_report, parse_month, previous_month, next_month,
)
from mission.models import (
    Enquiry, WebsiteExpense, VerifiedGift, SupportClick, ImpactResult,
)


class MonthlyReportTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.options = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
        }
        self.client = Client()
        self.nov = date(2026, 11, 1)

    def test_month_selection_rejects_invalid_and_future_dates(self):
        self.assertEqual(parse_month("2026-11", today=date(2026, 11, 21)), self.nov)
        self.assertEqual(parse_month(None, today=date(2026, 11, 21)), self.nov)
        for invalid in ("2026-13", "2026-00", "2026/11", "2099-01", "foo", "2026-11-01"):
            with self.assertRaises(ValueError, msg=invalid):
                parse_month(invalid, today=date(2026, 11, 21))
        self.assertEqual(previous_month(date(2027, 1, 1)), date(2026, 12, 1))
        self.assertEqual(next_month(date(2026, 12, 1)), date(2027, 1, 1))

    def test_prelaunch_has_no_comparable_baseline(self):
        self.assertEqual(MONITORING_STARTED, date(2026, 11, 20))
        self.assertFalse(collected_month(date(2026, 10, 1))["measurement_available"])
        self.assertTrue(collected_month(self.nov)["partial_baseline"])
        self.assertEqual(
            comparison_label(10, 0, date(2026, 10, 1)),
            "No pre-launch baseline",
        )
        self.assertEqual(
            comparison_label(2, 1, self.nov),
            "+100.0% vs previous month",
        )

    def test_fundraising_and_operating_costs_are_separate_by_currency(self):
        for currency, value, status, ref in [
            ("USD", "120.50", "verified", "QA-PAYPAL-1"),
            ("GHS", "350.00", "verified", "QA-MOMO-2"),
            ("USD", "999.00", "pending", "QA-PENDING-3"),
            ("USD", "999.00", "reversed", "QA-REVERSED-4"),
        ]:
            VerifiedGift.objects.create(
                amount=Decimal(value),
                currency_code=currency,
                provider="Test Provider",
                external_reference=ref,
                status=status,
                received_on=date(2026, 11, 20),
            )
        WebsiteExpense.objects.create(
            category="hosting",
            vendor="Test Hosting",
            incurred_on=date(2026, 11, 19),
            amount=Decimal("35.25"),
            currency_code="USD",
            reference="QA-HOSTING-001",
            evidence_note="Receipt kept in the team's verified finance register.",
            status="verified",
        )
        WebsiteExpense.objects.create(
            category="domain",
            vendor="Test Registrar",
            incurred_on=date(2026, 11, 19),
            amount=Decimal("800.00"),
            currency_code="GHS",
            reference="QA-DOMAIN-002",
            evidence_note="Verified printed invoice in the finance file.",
            status="draft",
        )
        result = collected_month(self.nov)
        self.assertEqual(result["verified_gifts"]["USD"]["total"], Decimal("120.50"))
        self.assertEqual(result["verified_gifts"]["GHS"]["total"], Decimal("350.00"))
        self.assertEqual(result["website_costs"]["USD"]["total"], Decimal("35.25"))
        self.assertEqual(result["website_costs"]["GHS"]["total"], Decimal("0.00"))
        self.assertEqual(result["website_costs"]["GHS"]["count"], 0)

    def test_expense_verification_requires_real_reference(self):
        candidate = WebsiteExpense(
            category="hosting",vendor="Example Host",
            amount=Decimal("200.00"),currency_code="GHS",
            incurred_on=date(2026, 11, 21),
            status="verified",
        )
        with self.assertRaises(ValidationError):
            candidate.save()
        self.assertFalse(WebsiteExpense.objects.exists())

        candidate.reference = "QA-INVOICE-2026-001"
        candidate.evidence_note = "Invoice held by the mission's finance officer."
        candidate.save()
        candidate.refresh_from_db()
        self.assertIsNotNone(candidate.verified_at)
        candidate.status="draft"
        candidate.save(update_fields=["status"])
        candidate.refresh_from_db()
        self.assertIsNone(candidate.verified_at)

    def test_visitor_tags_are_aggregated_without_private_details(self):
        lead = Enquiry.objects.create(
            kind="partnership",
            name="Private Partner With A Name",
            email="secret@example.invalid",
            message="Confidential partnership discussion.",
            referral_source="whatsapp",
            stage="won",
        )
        Enquiry.objects.filter(pk=lead.pk).update(
            received_at=timezone.make_aware(datetime(2026, 11, 21, 9, 0)),
        )
        click=SupportClick.objects.create(channel="paypal")
        SupportClick.objects.filter(pk=click.pk).update(
            created_at=timezone.make_aware(datetime(2026, 11, 21, 11, 0))
        )
        monthly=collected_month(self.nov)
        self.assertEqual(monthly["enquiries"],1)
        self.assertEqual(monthly["leads_by_kind"]["partnership"],1)
        self.assertEqual(monthly["partnership_established_now"],1)
        self.assertEqual(monthly["sources"][0]["referral_source"],"whatsapp")
        self.assertEqual(monthly["support_clicks"],1)

        user=get_user_model().objects.create_superuser(
            "private_report_admin","qa@example.invalid","test-password"
        )
        self.client.force_login(user)
        response=self.client.get(
            "/admin/growth/report/?month=2026-11", **self.options
        )
        self.assertEqual(response.status_code,200)
        text=response.content.decode()
        for expected in (
            "MONTHLY PERFORMANCE", "November 2026",
            "Supporter activity recorded", "WhatsApp",
            "₵", "Outreach and enquiries",
        ):
            self.assertIn(expected, text)
        for secret in ("Private Partner With A Name", "secret@example.invalid",
                       "Confidential partnership discussion."):
            self.assertNotIn(secret, text)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertIn("script-src 'self'", response["Content-Security-Policy"])

    def test_report_auth_and_validation(self):
        self.assertEqual(
            self.client.get("/admin/growth/report/", **self.options).status_code, 302
        )
        normal=get_user_model().objects.create_user(
            username="report_staff",password="test",is_staff=True
        )
        self.client.force_login(normal)
        self.assertEqual(
            self.client.get("/admin/growth/report/", **self.options).status_code, 302
        )
        admin=get_user_model().objects.create_superuser(
            username="report_admin",email="report@example.invalid",password="test"
        )
        self.client.force_login(admin)
        self.assertEqual(
            self.client.get("/admin/growth/report/?month=foo", **self.options).status_code, 400
        )
        self.assertEqual(
            self.client.get("/admin/growth/report/?month=2099-01", **self.options).status_code, 400
        )
        self.assertEqual(
            self.client.get("/admin/growth/report/?month=2026-10", **self.options).status_code, 200
        )
        html=self.client.get("/admin/growth/report/?month=2026-10",**self.options).content.decode()
        self.assertIn("No pre-launch baseline", html)
        self.assertIn("No reliable historical baseline", html)

    def test_manual_impact_activity_not_automatically_unique_beneficiaries(self):
        report=management_report(self.nov)
        self.assertEqual(report["selected"]["approved_impact_records"],0)
        self.assertEqual(report["selected"]["new_active_subscribers"],0)
        self.assertEqual(report["money_rows"][0]["currency"],"GHS")
        self.assertEqual(report["money_rows"][1]["currency"],"USD")
        self.assertFalse(report["money_rows"][0]["has_recorded_costs"])
