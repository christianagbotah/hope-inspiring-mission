from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.utils import timezone

from home.models import HomePage
from mission.models import ImpactReportPage, ImpactResult
from wagtail.models import Page, Site


class EvidencePublishingTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.common = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
        }
        self.client = Client()
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Example Mission", slug="test-impact-home",
        ))
        self.report = self.home.add_child(instance=ImpactReportPage(
            title="Our Impact", slug="impact",
            intro="Transparent reporting of our documented programme outcomes."
        ))
        self.report.save_revision().publish()

    def _sample(self, **updates):
        kwargs = {
            "label": "Digital literacy session attendance",
            "quantity": 25, "unit": "people",
            "outcome_date": timezone.localdate() - timedelta(days=1),
            "public_summary": (
                "Twenty-five participants attended a practical "
                "training session on basic digital skills."
            ),
            "evidence_type": "register",
            "evidence_reference": "QA-REGISTER-2026-001",
            "evidence_note": (
                "Private register held by mission project lead, "
                "reviewed against facilitator's session report."
            ),
            "reviewer_name": "Mission Project Supervisor",
            "status": "draft",
        }
        kwargs.update(updates)
        return ImpactResult(**kwargs)

    def test_draft_does_not_create_public_claim(self):
        draft = self._sample()
        draft.save()
        context = self.report.get_context(self.client.get("/impact/", **self.common).wsgi_request)
        self.assertEqual(list(context["approved_results"]), [])
        self.assertIsNone(draft.approved_at)

    def test_approval_rejects_absent_evidence(self):
        record = self._sample(
            status="approved", evidence_reference=None,
            evidence_note="", reviewer_name=""
        )
        with self.assertRaises(ValidationError):
            record.save()
        self.assertFalse(ImpactResult.objects.exists())

    def test_approval_rejects_future_activities(self):
        record = self._sample(
            status="approved", outcome_date=timezone.localdate() + timedelta(days=10)
        )
        with self.assertRaises(ValidationError):
            record.save()

    def test_approved_result_is_public_but_private_evidence_is_not(self):
        draft = self._sample()
        draft.save()
        draft.status = "approved"
        draft.save()
        draft.refresh_from_db()
        self.assertIsNotNone(draft.approved_at)
        context = self.report.get_context(self.client.get("/impact/", **self.common).wsgi_request)
        self.assertEqual([r.pk for r in context["approved_results"]], [draft.pk])
        from django.template.loader import render_to_string
        page_html = render_to_string(
            "mission/impact_report_page.html",
            {**context, "page": self.report, "him_staging": True},
            request=self.client.get("/impact/", **self.common).wsgi_request,
        )
        self.assertIn("Digital literacy session attendance", page_html)
        self.assertIn("Twenty-five participants", page_html)
        self.assertNotIn("QA-REGISTER-2026-001", page_html)
        self.assertNotIn("Private register held by", page_html)
        self.assertNotIn("Mission Project Supervisor", page_html)

    def test_withdrawal_clears_approval_and_hides_result(self):
        record = self._sample(status="approved")
        record.save()
        self.assertIsNotNone(record.approved_at)
        record.status = "withdrawn"
        record.save(update_fields=["status"])
        record.refresh_from_db()
        self.assertIsNone(record.approved_at)
        self.assertFalse(
            ImpactResult.objects.filter(status="approved", pk=record.pk).exists()
        )

    def test_dashboard_and_csv_only_count_approved_results(self):
        self._sample(status="approved").save()
        self._sample(
            label="Draft participation figure",
            evidence_reference="QA-REGISTER-2026-002",
        ).save()
        admin = get_user_model().objects.create_superuser(
            username="impact_qa_admin",
            email="impact@example.invalid",
            password="test-password",
        )
        self.client.force_login(admin)
        dashboard = self.client.get("/admin/growth/", **self.common)
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Digital literacy session attendance", dashboard.content)
        self.assertNotIn(b"QA-REGISTER-2026-001", dashboard.content)
        self.assertNotIn(b"Private register held by", dashboard.content)
        self.assertContains(dashboard, "Documented programme impact")
        self.assertEqual(dashboard.context["approved_impact_count"], 1)
        self.assertEqual(dashboard.context["pending_impact_count"], 1)
        report = self.client.get("/admin/growth/export.csv", **self.common)
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"approved_impact_records,activity_level,1", report.content)
        self.assertNotIn(b"QA-REGISTER", report.content)

    def test_dashboard_requires_login(self):
        result = self.client.get("/admin/growth/", **self.common)
        self.assertEqual(result.status_code, 302)
