from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import Client, TestCase
from django.utils import timezone

from home.models import HomePage
from mission.models import CampaignPage, Enquiry, SectionIndexPage, SiteIdentity, SupportClick
from wagtail.models import Page, Site


class CampaignReadinessTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.common = {
            "HTTP_HOST": "hope-staging.163.245.212.15.sslip.io",
            "HTTP_X_FORWARDED_PROTO": "https",
        }

    def test_unapproved_campaign_does_not_accept_donations(self):
        root = Page.get_first_root_node()
        home = root.add_child(instance=HomePage(title="Test Home", slug="test-home"))
        # The target must belong to the active Wagtail website; a campaign
        # under any other site's root must now correctly return 404.
        active_site = Site.objects.get(is_default_site=True)
        active_site.root_page = home
        active_site.save(update_fields=["root_page"])
        section = home.add_child(instance=SectionIndexPage(
            title="Test Causes", slug="test-causes", section_kind="campaigns"
        ))
        campaign = section.add_child(instance=CampaignPage(
            title="Test Campaign", slug="test-campaign",
            summary="This is an imported initiative that still needs a confirmed funding goal.",
            verified_donation_url="https://www.paypal.com/paypalme/himfi",
            funding_approved=False,
        ))
        self.assertFalse(campaign.ready_for_giving)
        self.assertIn("funding goal", campaign.readiness_missing)
        response = self.client.get(
            "/support/campaign/{}/".format(campaign.pk), **self.common
        )
        self.assertEqual(response.status_code, 503)
        self.assertFalse(SupportClick.objects.exists())
        CampaignPage.objects.filter(pk=campaign.pk).update(funding_approved=True)
        campaign.refresh_from_db()
        self.assertFalse(campaign.ready_for_giving)
        second=self.client.get("/support/campaign/{}/".format(campaign.pk), **self.common)
        self.assertEqual(second.status_code, 503)
        self.assertFalse(SupportClick.objects.exists())

    def test_cannot_approve_campaign_with_missing_evidence(self):
        campaign = CampaignPage(
            title="Incomplete Test Campaign",
            slug="incomplete-campaign",
            summary="Short description",
            goal_amount=Decimal("100"),
            funding_use="Missing details",
            verified_donation_url="https://www.paypal.com/paypalme/himfi",
            funding_approved=True,
        )
        with self.assertRaises(ValidationError):
            campaign.clean()

    def test_followup_queue_excludes_closed_items(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        for name, stage in (
            ("Due Sponsor", "new"), ("Closed Sponsor", "closed")
        ):
            Enquiry.objects.create(
                kind="partnership", name=name,
                email="test@example.invalid",
                message="A request for sponsorship follow-up.",
                stage=stage, follow_up_on=yesterday,
            )
        user = get_user_model().objects.create_superuser(
            "growth_qa_admin", "growth@example.invalid", "test-password"
        )
        self.client.force_login(user)
        response = self.client.get("/admin/growth/", **self.common)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["follow_up_overdue"], 1)
        self.assertEqual(response.context["follow_up_due_today"], 0)
        self.assertContains(response, "Due Sponsor")
        self.assertNotIn("Closed Sponsor", [e.name for e in response.context["follow_up_queue"]])
        report = self.client.get("/admin/growth/export.csv", **self.common)
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"follow_up_overdue,current_open,1", report.content)

    def test_search_console_token_must_be_safe(self):
        setting = SiteIdentity.for_site(Site.objects.get(is_default_site=True))
        setting.search_console_token = "invalid token"
        with self.assertRaises(ValidationError):
            setting.full_clean()
        setting.search_console_token = "AA1234_abcdxyz"
        setting.full_clean()

class AnalyticsReadinessTests(TestCase):
    def test_analytics_identifier_is_optional_and_validated(self):
        identity = SiteIdentity.for_site(Site.objects.get(is_default_site=True))
        self.assertEqual(identity.analytics_measurement_id, "")
        identity.analytics_measurement_id = "invalid-measurement-id"
        with self.assertRaises(ValidationError):
            identity.full_clean()
        identity.analytics_measurement_id = "G-ABC123DEF0"
        identity.full_clean()

    def test_verification_token_is_optional_and_validated(self):
        identity = SiteIdentity.for_site(Site.objects.get(is_default_site=True))
        self.assertEqual(identity.search_console_token, "")
        identity.search_console_token = "invalid token with spaces"
        with self.assertRaises(ValidationError):
            identity.full_clean()
        identity.search_console_token = "ABC123_DEFXYZ"
        identity.full_clean()
