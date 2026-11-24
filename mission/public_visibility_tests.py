"""Regression suite: public surface must never discover restricted Wagtail pages.

Use isolated test database; never send email, redirect to payments, or access
the live website.  A published Wagtail page can still be private.
"""
from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from wagtail.models import Page, PageViewRestriction, Site

from home.models import HomePage
from mission.models import (
    ArticlePage, CampaignPage, ContactPage, Enquiry, EventPage, ImpactReportPage,
    ImpactResult, ImpactStoryPage, PartnershipPage, ProgramPage, SectionIndexPage,
    SupportClick, TeamMemberPage,
)


@override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
class PublicPageVisibilityTests(TestCase):
    def setUp(self):
        self.host = "www.hopeinspiringmission.org"
        self.opts = {
            "HTTP_HOST": self.host, "HTTP_X_FORWARDED_PROTO": "https",
        }
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Hope QA Home", slug="hope-visibility-home",
        ))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.hostname = self.host
        site.save(update_fields=["root_page", "hostname"])
        self.projects = self.section("projects", "programs")
        self.causes = self.section("causes", "campaigns")
        self.team = self.section("team", "team")
        self.news = self.section("news", "news")
        self.events = self.section("events", "events")
        self.stories = self.section("stories", "stories")
        self.contact = self.home.add_child(instance=ContactPage(
            title="Contact", slug="contact",
        ))
        self.partner = self.home.add_child(instance=PartnershipPage(
            title="Partner with us", slug="partner-with-us",
        ))
        self.impact = self.home.add_child(instance=ImpactReportPage(
            title="Impact and transparency", slug="impact",
        ))

    def section(self, slug, kind):
        return self.home.add_child(instance=SectionIndexPage(
            title=slug.title(), slug=slug, section_kind=kind,
        ))

    def restrict(self, page, kind="login"):
        PageViewRestriction.objects.create(
            page=page, restriction_type=kind,
            **({"password": "qa-not-real"} if kind == "password" else {})
        )

    def test_homepage_featured_cards_show_only_public_content(self):
        public_project = self.projects.add_child(instance=ProgramPage(
            title="Public education programme", slug="public-education",
        ))
        private_project = self.projects.add_child(instance=ProgramPage(
            title="Hidden education programme", slug="hidden-education",
        ))
        self.restrict(private_project)
        visible_campaign = self.causes.add_child(instance=CampaignPage(
            title="Public community campaign", slug="public-campaign",
        ))
        hidden_campaign = self.causes.add_child(instance=CampaignPage(
            title="Private board campaign", slug="private-campaign",
        ))
        self.restrict(hidden_campaign, kind="password")
        public_person = self.team.add_child(instance=TeamMemberPage(
            title="Public community leader", slug="public-leader",
        ))
        private_person = self.team.add_child(instance=TeamMemberPage(
            title="Hidden volunteer representative", slug="hidden-representative",
        ))
        self.restrict(private_person)
        public_news = self.news.add_child(instance=ArticlePage(
            title="Public Hope news", slug="public-hope-news",
        ))
        private_news = self.news.add_child(instance=ArticlePage(
            title="Private Hope announcement", slug="private-announcement",
        ))
        self.restrict(private_news)
        response = self.client.get("/", **self.opts)
        self.assertEqual(response.status_code, 200)
        for group, expected in (
            ("projects", public_project.pk),
            ("campaigns", visible_campaign.pk),
            ("team", public_person.pk),
            ("news", public_news.pk),
        ):
            self.assertEqual(
                [page.pk for page in response.context[group]], [expected],
                msg=f"Unexpected private page on homepage in {group}",
            )
        for forbidden in (
            private_project.title, hidden_campaign.title,
            private_person.title, private_news.title,
        ):
            self.assertNotContains(response, forbidden)

    def test_navigation_excludes_restricted_section_and_descendants(self):
        self.restrict(self.news)
        article = self.news.add_child(instance=ArticlePage(
            title="Unlisted updates", slug="unlisted-updates",
        ))
        response = self.client.get("/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(self.news.pk, [
            p.pk for p in response.context["navigation_pages"]
        ])
        self.assertNotContains(response, article.title)
        # The public homepage still offers the navigation links for sections
        # that remain unrestricted.
        self.assertIn(self.projects.pk, [
            p.pk for p in response.context["navigation_pages"]
        ])

    def test_private_event_id_never_prefills_contact(self):
        private_event = self.events.add_child(instance=EventPage(
            title="Private Support Gathering", slug="private-gathering",
        ))
        self.restrict(private_event)
        response = self.client.get(
            "/contact/", {"event": str(private_event.pk)}, **self.opts
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("selected_event", response.context)
        self.assertNotContains(response, private_event.title)
        self.assertNotContains(response, "event-private-gathering")

    def test_private_campaign_not_offered_for_partnership_or_brief(self):
        private_campaign = self.causes.add_child(instance=CampaignPage(
            title="Restricted funding initiative", slug="restricted-funding",
        ))
        public_campaign = self.causes.add_child(instance=CampaignPage(
            title="Open community campaign", slug="open-community",
        ))
        self.restrict(private_campaign)
        form = self.client.get(
            "/partner-with-us/", {"project": str(private_campaign.pk)}, **self.opts
        )
        self.assertEqual(form.status_code, 200)
        self.assertIsNone(form.context["selected_campaign_id"])
        self.assertEqual(
            [c.pk for c in form.context["sponsorable_campaigns"]],
            [public_campaign.pk],
        )
        self.assertNotContains(form, private_campaign.title)
        self.assertEqual(
            self.client.get(
                f"/sponsor/campaign/{private_campaign.pk}/", **self.opts
            ).status_code, 404,
        )

    def test_private_campaign_cannot_be_recorded_as_public_partner_interest(self):
        private_campaign = self.causes.add_child(instance=CampaignPage(
            title="Hidden contribution request", slug="hidden-contribution",
        ))
        self.restrict(private_campaign)
        payload = {
            "kind": "partnership",
            "name": "QA Partner",
            "email": "partner@example.invalid",
            "message": "Please tell me about supporting a public programme.",
            "consent": "on",
            "interested_campaign": str(private_campaign.pk),
            "website": "",
        }
        response = self.client.post("/api/contact/", payload, **self.opts)
        self.assertEqual(response.status_code, 400)
        self.assertFalse(Enquiry.objects.exists())
        self.assertNotContains(response, private_campaign.title, status_code=400)

    def test_private_campaign_donation_route_is_not_discoverable(self):
        private_campaign = self.causes.add_child(instance=CampaignPage(
            title="Private receiving campaign", slug="private-receiving",
        ))
        self.restrict(private_campaign)
        result = self.client.get(
            f"/support/campaign/{private_campaign.pk}/", **self.opts
        )
        self.assertEqual(result.status_code, 404)
        self.assertFalse(SupportClick.objects.exists())

    def test_internal_outreach_does_not_generate_links_to_private_pages(self):
        visible = self.projects.add_child(instance=ProgramPage(
            title="Open volunteer project", slug="open-volunteer-project",
        ))
        hidden = self.projects.add_child(instance=ProgramPage(
            title="Private volunteer project", slug="private-volunteer-project",
        ))
        self.restrict(hidden)
        admin = get_user_model().objects.create_superuser(
            username="visibility_qa_admin",
            email="visibility-qa-admin@example.invalid", password="qa-pass",
        )
        self.client.force_login(admin)
        response = self.client.get("/admin/outreach/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertIn(visible.title, response.content.decode())
        self.assertNotContains(response, hidden.title)
        self.assertNotContains(response, f"/projects/{hidden.slug}/")

    def test_approved_impact_never_links_to_private_programme(self):
        hidden = self.projects.add_child(instance=ProgramPage(
            title="Private impact project", slug="private-impact-project",
        ))
        self.restrict(hidden)
        visible = self.projects.add_child(instance=ProgramPage(
            title="Public impact project", slug="public-impact-project",
        ))
        for page, label in (
            (hidden, "Previously reviewed activity A"),
            (visible, "Previously reviewed activity B"),
        ):
            ImpactResult.objects.create(
                programme=page,
                status="approved",
                label=label,
                quantity=2,
                unit="sessions",
                public_summary="An independently reviewed and approved activity result.",
                evidence_type="programme",
                evidence_reference=f"qa-evidence-{page.pk}",
                evidence_note="Evidence kept in a private mission archive.",
                reviewer_name="QA reviewer",
            )
        response = self.client.get("/impact/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Previously reviewed activity A")
        self.assertContains(response, "Previously reviewed activity B")
        self.assertNotContains(response, hidden.title)
        self.assertNotContains(response, f"/projects/{hidden.slug}/")
        self.assertContains(response, f"/projects/{visible.slug}/")

    def test_private_story_not_recommended_in_public_impact_archive(self):
        private_story = self.stories.add_child(instance=ImpactStoryPage(
            title="Confidential impact story", slug="confidential-story",
        ))
        self.restrict(private_story)
        response = self.client.get("/impact/", **self.opts)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, private_story.title)
        self.assertNotIn(private_story.pk, [
            page.pk for page in response.context["impact_stories"]
        ])

    def test_invalid_contact_recovers_without_rendering_restricted_page(self):
        self.restrict(self.contact)
        response = self.client.post("/api/contact/", {
            "kind": "contact",
            "name": "",
            "email": "not-an-email",
            "message": "short",
            "website": "",
        }, **self.opts)
        self.assertEqual(response.status_code, 400)
        self.assertNotContains(response, "<form", status_code=400)
        self.assertFalse(Enquiry.objects.exists())
