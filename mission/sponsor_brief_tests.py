"""Sponsorship brief safety, Wagtail navigation and campaign-linked leads."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from home.models import HomePage
from mission.models import (
    CampaignPage, Enquiry, PartnershipPage, SectionIndexPage,
)
from wagtail.models import Page, Site


class SponsorBriefTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Example NGO homepage",slug="sponsor-qa-home"
        ))
        self.site.root_page = self.home
        self.site.save(update_fields=["root_page"])
        section = self.home.add_child(instance=SectionIndexPage(
            title="Donation campaigns",slug="causes",section_kind="campaigns"
        ))
        self.campaign = section.add_child(instance=CampaignPage(
            title="Sample Education Campaign",
            slug="sample-education-campaign",
            summary="A community programme documented on the NGO website.",
            funding_approved=False,
        ))
        self.campaign.save_revision().publish()
        self.partner_page = self.home.add_child(instance=PartnershipPage(
            title="Partner with Us", slug="partner-with-us"
        ))
        self.partner_page.save_revision().publish()
        self.host = self.site.hostname
        self.common = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
        }

    def test_public_brief_has_no_unverified_funding_amount_or_payment_cta(self):
        response = self.client.get(
            reverse("sponsor_campaign_brief", args=[self.campaign.pk]),
            **self.common,
        )
        self.assertEqual(response.status_code,200)
        html = response.content.decode()
        for expected in (
            "PARTNERSHIP DISCUSSION BRIEF",
            "Sample Education Campaign",
            "Funding details under verification",
            "Funding requirements, budget, allocation and payment terms have not yet been approved",
            "No specific amount is requested",
            "/partner-with-us/?project=",
            "Print / Save PDF",
        ):
            self.assertIn(expected,html)
        self.assertNotIn("Support this campaign",html)
        self.assertNotIn("href=\"/support/campaign/",html)
        self.assertNotIn("Verified gifts received",html)
        self.assertIn("noindex",response["X-Robots-Tag"])
        self.assertEqual(response["Content-Type"].split(";")[0],"text/html")

    def test_unpublished_campaign_brief_returns_404(self):
        self.campaign.unpublish()
        response = self.client.get(
            reverse("sponsor_campaign_brief",args=[self.campaign.pk]),
            **self.common,
        )
        self.assertEqual(response.status_code,404)

    def test_missing_campaign_brief_returns_404(self):
        response = self.client.get(
            reverse("sponsor_campaign_brief",args=[987654]),
            **self.common,
        )
        self.assertEqual(response.status_code,404)

    def test_partner_form_preselects_valid_published_campaign(self):
        response = self.client.get(
            "/partner-with-us/?project={}".format(self.campaign.pk),
            **self.common,
        )
        self.assertEqual(response.status_code,200)
        self.assertIn(
            'value="{}" selected'.format(self.campaign.pk),
            response.content.decode()
        )
        self.assertContains(response,"Sample Education Campaign")

    def test_maliciously_oversized_project_query_does_not_crash(self):
        response=self.client.get(
            "/partner-with-us/?project=" + "9" * 9000, **self.common
        )
        self.assertEqual(response.status_code,200)
        self.assertIn("Mission-wide or general partnership",response.content.decode())

    def test_invalid_partner_campaign_is_not_preselected(self):
        response = self.client.get(
            "/partner-with-us/?project=900000",
            **self.common,
        )
        self.assertEqual(response.status_code,200)
        self.assertNotIn('value="900000" selected',response.content.decode())

    def test_campaign_interest_saved_from_real_consent_form(self):
        client=Client(enforce_csrf_checks=True)
        opts={
            **self.common,
            "HTTP_REFERER":"https://"+self.host+"/partner-with-us/?project="+str(self.campaign.pk),
            "HTTP_ORIGIN":"https://"+self.host,
        }
        login=client.get("/admin/login/",**opts)
        token=login.cookies["csrftoken"].value
        payload={
            "kind":"partnership",
            "name":"Sponsor Enquiry Test",
            "email":"sponsor@example.invalid",
            "organization":"Example Partnership",
            "subject":"Project sponsorship",
            "message":"We would like to discuss helping this published campaign.",
            "consent":"on",
            "website":"",
            "interested_campaign":str(self.campaign.pk),
            "outreach_campaign":"initiative-sample-education-campaign",
            "referral_source":"linkedin",
        }
        posted=client.post(
            "/api/contact/",payload,HTTP_X_CSRFTOKEN=token,**opts
        )
        self.assertEqual(posted.status_code,302)
        enquiry=Enquiry.objects.get(kind="partnership")
        self.assertEqual(enquiry.interested_campaign_id,self.campaign.pk)
        self.assertEqual(enquiry.referral_source,"linkedin")
        self.assertEqual(enquiry.outreach_campaign,"initiative-sample-education-campaign")
        self.assertIsNotNone(enquiry.follow_up_on)

    def test_nonexistent_campaign_rejected_no_fake_lead(self):
        client=Client(enforce_csrf_checks=True)
        opts={
            **self.common,
            "HTTP_REFERER":"https://"+self.host+"/partner-with-us/",
            "HTTP_ORIGIN":"https://"+self.host,
        }
        login=client.get("/admin/login/",**opts)
        token=login.cookies["csrftoken"].value
        response=client.post("/api/contact/",{
            "kind":"partnership",
            "name":"Invalid Test Partner",
            "email":"bad@example.invalid",
            "message":"This is an invalid campaign id and must not be accepted.",
            "consent":"on",
            "website":"",
            "interested_campaign":"999999",
        }, HTTP_X_CSRFTOKEN=token, **opts)
        self.assertEqual(response.status_code,400)
        self.assertFalse(Enquiry.objects.exists())

    def test_form_rejects_campaign_from_another_site_root(self):
        root=Page.get_first_root_node()
        other_home=root.add_child(instance=HomePage(
            title="Different Organisation",slug="other-organisation"
        ))
        other_section=other_home.add_child(instance=SectionIndexPage(
            title="Other causes",slug="causes",section_kind="campaigns"
        ))
        outside=other_section.add_child(instance=CampaignPage(
            title="Outside Campaign",slug="outside-campaign",
            summary="This cause belongs to a different website."
        ))
        outside.save_revision().publish()
        Site.objects.create(
            hostname="other-ngo.example.invalid",
            port=443, root_page=other_home
        )
        client=Client(enforce_csrf_checks=True)
        opts={
            **self.common,
            "HTTP_REFERER":"https://"+self.host+"/partner-with-us/",
            "HTTP_ORIGIN":"https://"+self.host,
        }
        login=client.get("/admin/login/",**opts)
        token=login.cookies["csrftoken"].value
        response=client.post("/api/contact/",{
            "kind":"partnership",
            "name":"Outside Site Test Partner",
            "email":"outside@example.invalid",
            "message":"This request should fail because its campaign belongs to a different site.",
            "consent":"on",
            "website":"",
            "interested_campaign":str(outside.pk),
        }, HTTP_X_CSRFTOKEN=token, **opts)
        self.assertEqual(response.status_code,400)
        self.assertFalse(Enquiry.objects.exists())

    def test_growth_dashboard_shows_campaign_sponsor_interest_without_identity(self):
        Enquiry.objects.create(
            kind="partnership",
            name="Confidential Partner Person",
            email="privateperson@example.invalid",
            message="This is a private discussion with sensitive details.",
            interested_campaign=self.campaign,
            stage="new",
        )
        admin=get_user_model().objects.create_superuser(
            username="brief_admin",email="admin@example.invalid",password="test"
        )
        self.client.force_login(admin)
        dashboard=self.client.get("/admin/growth/",**self.common)
        self.assertEqual(dashboard.status_code,200)
        row=next(
            item for item in dashboard.context["campaign_checklist"]
            if item["page"].pk==self.campaign.pk
        )
        self.assertEqual(row["enquiries"],1)
        csv=self.client.get("/admin/growth/export.csv",**self.common)
        self.assertEqual(csv.status_code,200)
        # CSV counts only current reporting-month enquiries.
        self.assertNotIn(b"privateperson@example.invalid",csv.content)
        toolkit=self.client.get("/admin/outreach/",**self.common)
        self.assertEqual(toolkit.status_code,200)
        self.assertIn(
            "/sponsor/campaign/{}/".format(self.campaign.pk),
            toolkit.content.decode()
        )
