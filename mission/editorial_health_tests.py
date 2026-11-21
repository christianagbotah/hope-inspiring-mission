"""Regression coverage for the private, read-only editorial review queue."""
from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from wagtail.models import Page, Site

from home.models import HomePage
from mission.editorial_health import editorial_health_for_site
from mission.models import ArticlePage, CampaignPage, SectionIndexPage


class EditorialHealthTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Mission home", slug="editorial-audit-home"
        ))
        self.site.root_page = self.home
        self.site.save(update_fields=["root_page"])
        section = self.home.add_child(instance=SectionIndexPage(
            title="Our campaigns", slug="causes", section_kind="campaigns"
        ))
        self.campaign = section.add_child(instance=CampaignPage(
            title="Community education", slug="community-education",
            summary="Community-led education support with verified local partners.",
            search_description="Support community education programmes and explore responsible ways to partner with Hope Inspiring Mission."
        ))
        self.campaign.save_revision().publish()
        news = self.home.add_child(instance=SectionIndexPage(
            title="Latest news", slug="news", section_kind="news"
        ))
        self.article = news.add_child(instance=ArticlePage(
            title="Documented update", slug="documented-update",
            published_date=date(2026, 11, 1),
        ))
        self.article.save_revision().publish()
        other_home = root.add_child(instance=HomePage(
            title="A different NGO", slug="another-ngo-audit"
        ))
        other_section = other_home.add_child(instance=SectionIndexPage(
            title="Their causes", slug="causes", section_kind="campaigns"
        ))
        other_section.add_child(instance=CampaignPage(
            title="Other organization's private work", slug="other-work"
        ))
        self.opts = {"HTTP_HOST": self.site.hostname, "HTTP_X_FORWARDED_PROTO": "https"}

    def test_audit_only_checks_live_pages_below_requested_site_root(self):
        result = editorial_health_for_site(self.site, today=date(2026, 11, 21))
        self.assertEqual(result["page_count"], 2)
        self.assertEqual(result["missing_description"], 1)
        self.assertEqual(result["missing_summary"], 1)
        self.assertEqual(result["missing_cover"], 2)
        self.assertEqual(result["recent_news"], 1)
        self.assertEqual(result["upcoming_events"], 0)
        titles = [row["page"].title for row in result["opportunities"]]
        self.assertIn("Community education", titles)
        self.assertNotIn("Other organization's private work", titles)

    def test_only_superuser_sees_actionable_private_dashboard(self):
        self.assertEqual(self.client.get("/admin/growth/", **self.opts).status_code, 302)
        staff = get_user_model().objects.create_user(
            "editorial_staff", password="test", is_staff=True
        )
        self.client.force_login(staff)
        self.assertEqual(self.client.get("/admin/growth/", **self.opts).status_code, 302)
        admin = get_user_model().objects.create_superuser(
            "editorial_admin", "admin@example.invalid", "test"
        )
        self.client.force_login(admin)
        response = self.client.get("/admin/growth/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Editorial and search visibility opportunities", response.content)
        self.assertIn(b"Documented update", response.content)
        self.assertIn(b"Custom search descriptions", response.content)
        self.assertEqual(response.context["campaign_count"], 1)
        self.assertNotIn(b"Other organization&#x27;s private work", response.content)
        toolkit = self.client.get("/admin/outreach/", **self.opts)
        self.assertEqual(toolkit.status_code, 200)
        self.assertNotIn(b"Other organization&#x27;s private work", toolkit.content)
        home = self.client.get("/", **self.opts)
        self.assertEqual(home.status_code, 200)
        self.assertNotIn(b"Other organization&#x27;s private work", home.content)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])

    def test_another_sites_campaign_cannot_be_used_for_donation_redirect(self):
        foreign_campaign = CampaignPage.objects.get(slug="other-work")
        response = self.client.get(
            f"/support/campaign/{foreign_campaign.pk}/", **self.opts
        )
        self.assertEqual(response.status_code, 404)

    def test_draft_article_is_excluded(self):
        self.article.unpublish()
        result = editorial_health_for_site(self.site, today=date(2026, 11, 21))
        self.assertEqual(result["page_count"], 1)
        self.assertEqual(result["recent_news"], 0)
