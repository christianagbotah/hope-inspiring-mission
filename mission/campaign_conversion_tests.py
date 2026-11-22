"""End-to-end public sponsorship journey: shared link -> selected project -> saved lead."""
from urllib.parse import parse_qs, urlsplit
from unittest.mock import PropertyMock, patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import CampaignPage, Enquiry, PartnershipPage, SectionIndexPage
from mission.outreach_views import outreach_links


class CampaignEnquiryJourneyTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.common = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
        }
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(title="Hope Home", slug="hope-home"))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.save(update_fields=["root_page"])
        self.partner_page = self.home.add_child(instance=PartnershipPage(
            title="Partner With Us", slug="partner-with-us",
            summary="Discuss a practical partnership with the mission.",
        ))
        section = self.home.add_child(instance=SectionIndexPage(
            title="Causes", slug="causes", section_kind="campaigns",
        ))
        self.campaign = section.add_child(instance=CampaignPage(
            title="Education Support", slug="education-support",
            summary="Learn about this published education initiative and contact the mission to discuss potential support.",
            funding_approved=False,
        ))

    def test_general_outreach_links_do_not_invent_project_and_campaign_links_keep_it(self):
        root = "https://www.hopeinspiringmission.org"
        general = outreach_links(root, "/partner-with-us/", "general-partner-outreach")
        self.assertEqual(len(general), 5)
        self.assertNotIn("project", parse_qs(urlsplit(general[0]["url"]).query))
        tagged = outreach_links(
            root, "/partner-with-us/", "initiative-education-support",
            project_id=self.campaign.pk,
        )
        self.assertEqual(len(tagged), 5)
        for row in tagged:
            query = parse_qs(urlsplit(row["url"]).query)
            self.assertEqual(query["project"], [str(self.campaign.pk)])
            self.assertEqual(query["campaign"], ["initiative-education-support"])
            self.assertEqual(query["src"], [row["code"]])
            self.assertNotIn("email", query)

    def test_admin_toolkit_campaign_sharing_link_selects_real_campaign(self):
        admin = get_user_model().objects.create_superuser(
            "sponsor_admin_qa", "qa-admin@example.invalid", "password"
        )
        self.client.force_login(admin)
        result = self.client.get("/admin/outreach/", **self.common)
        self.assertEqual(result.status_code, 200)
        entry = next(row for row in result.context["cards"]
                     if row["title"] == self.campaign.title)
        self.assertTrue(entry["is_campaign"])
        self.assertFalse(entry["approved_to_fundraise"])
        params = parse_qs(urlsplit(entry["links"][0]["url"]).query)
        self.assertEqual(params["project"], [str(self.campaign.pk)])
        self.assertEqual(params["src"], ["whatsapp"])
        self.assertEqual(params["campaign"], ["initiative-education-support"])
        self.assertIn("private", result["Cache-Control"])

    @override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
    def test_public_shared_campaign_link_persists_selected_project_to_real_enquiry(self):
        client = Client(enforce_csrf_checks=True)
        query = (f"?project={self.campaign.pk}"
                 "&src=whatsapp&campaign=initiative-education-support")
        opts = {
            **self.common,
            "HTTP_REFERER": "https://" + self.host + "/partner-with-us/" + query,
            "HTTP_ORIGIN": "https://" + self.host,
        }
        form = client.get("/partner-with-us/" + query, **opts)
        self.assertEqual(form.status_code, 200)
        self.assertContains(form, 'id="partner-enquiry"')
        self.assertContains(form, f'<option value="{self.campaign.pk}" selected>')
        token = form.cookies["csrftoken"].value
        response = client.post(
            "/api/contact/",
            data={
                "kind": "partnership",
                "name": "Test Prospective Partner",
                "email": "example-partner@example.invalid",
                "organization": "Test Organisation",
                "phone": "",
                "subject": "Project sponsorship",
                "message": "I would like to discuss contributing to this initiative.",
                "interested_campaign": str(self.campaign.pk),
                "referral_source": "whatsapp",
                "outreach_campaign": "initiative-education-support",
                "consent": "on",
                "website": "",
            },
            HTTP_X_CSRFTOKEN=token, **opts,
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Enquiry.objects.count(), 1)
        lead = Enquiry.objects.get()
        self.assertEqual(lead.kind, "partnership")
        self.assertEqual(lead.interested_campaign_id, self.campaign.pk)
        self.assertEqual(lead.referral_source, "whatsapp")
        self.assertEqual(lead.outreach_campaign, "initiative-education-support")
        self.assertEqual(lead.stage, "new")
        self.assertIsNotNone(lead.follow_up_on)

    def test_campaign_cta_available_whether_funding_approved_or_not(self):
        campaign_url = self.campaign.get_url()
        self.assertTrue(campaign_url)
        unapproved = self.client.get(campaign_url, **self.common)
        self.assertEqual(unapproved.status_code, 200)
        href = (f"/partner-with-us/?project={self.campaign.pk}"
                "&amp;campaign=initiative-education-support#partner-enquiry")
        self.assertContains(unapproved, href)
        with patch.object(CampaignPage, "ready_for_giving",
                          new_callable=PropertyMock) as ready:
            ready.return_value = True
            approved = self.client.get(campaign_url, **self.common)
        self.assertEqual(approved.status_code, 200)
        self.assertContains(approved, href)
        self.assertContains(approved, "Discuss a partnership for this project")

    def test_sponsor_brief_links_into_same_selected_project_form(self):
        response = self.client.get(
            f"/sponsor/campaign/{self.campaign.pk}/?src=qr", **self.common
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, f"project={self.campaign.pk}")
        self.assertContains(response, "src=qr")
        self.assertContains(response, "#partner-enquiry")
        self.assertIn("noindex", response["X-Robots-Tag"])

    @override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
    def test_other_wagtail_site_campaign_cannot_be_injected_into_lead(self):
        root = Page.get_first_root_node()
        other_home = root.add_child(instance=HomePage(
            title="Other Site", slug="other-site-home",
        ))
        other_section = other_home.add_child(instance=SectionIndexPage(
            title="Other Causes", slug="other-causes", section_kind="campaigns",
        ))
        foreign_campaign = other_section.add_child(instance=CampaignPage(
            title="Other Organization Campaign", slug="other-campaign",
            summary="A published campaign belonging to an unrelated website."
        ))
        response = self.client.get(
            f"/partner-with-us/?project={foreign_campaign.pk}", **self.common
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(
            response, f'<option value="{foreign_campaign.pk}">'
        )
        lead = self.client.post("/api/contact/", {
            "kind": "partnership", "name": "Test Partner",
            "email": "partner@example.invalid",
            "message": "I want to support this foreign campaign.",
            "interested_campaign": str(foreign_campaign.pk),
            "consent": "on", "website": "",
        }, **self.common)
        self.assertEqual(lead.status_code, 400)
        self.assertFalse(Enquiry.objects.exists())
