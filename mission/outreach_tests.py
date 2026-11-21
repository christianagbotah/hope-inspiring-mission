"""Ensure staff outreach links create only appropriately labeled, private leads."""
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.utils import timezone

from mission.models import Enquiry
from mission.outreach_views import outreach_links


class OutreachFlowTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.common = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
        }

    def test_link_generator_tags_approved_channels_without_visiting_site(self):
        links = outreach_links(
            "https://www.hopeinspiringmission.org",
            "/partner-with-us/",
            "initiative-school-programme"
        )
        self.assertEqual(len(links), 5)
        self.assertTrue(all(
            link["url"].startswith("https://www.hopeinspiringmission.org/partner-with-us/?")
            for link in links
        ))
        self.assertIn("src=whatsapp", links[0]["url"])
        self.assertIn("campaign=initiative-school-programme", links[0]["url"])
        self.assertNotIn("email=", links[0]["url"])

    def test_valid_source_tag_is_stored_only_with_explicit_enquiry(self):
        client = Client(enforce_csrf_checks=True)
        opts = {
            **self.common,
            "HTTP_REFERER": f"https://{self.host}/partner-with-us/?src=whatsapp",
            "HTTP_ORIGIN": f"https://{self.host}",
        }
        login = client.get("/admin/login/", **opts)
        token = login.cookies["csrftoken"].value
        data = {
            "name": "Example Partner", "email": "partner@example.invalid",
            "kind": "partnership", "subject": "Programme partnership",
            "organization": "A sample organisation",
            "message": "I would like to discuss a project collaboration with the mission.",
            "consent": "on", "website": "",
            "referral_source": "whatsapp",
            "outreach_campaign": "initiative-school-programme",
        }
        result = client.post("/api/contact/", data, HTTP_X_CSRFTOKEN=token, **opts)
        self.assertEqual(result.status_code, 302)
        lead = Enquiry.objects.get()
        self.assertEqual(lead.referral_source, "whatsapp")
        self.assertEqual(lead.outreach_campaign, "initiative-school-programme")
        self.assertIsNotNone(lead.follow_up_on)

    def test_bad_source_tag_is_rejected_not_recorded(self):
        client = Client(enforce_csrf_checks=True)
        opts = {
            **self.common,
            "HTTP_REFERER": f"https://{self.host}/partner-with-us/",
            "HTTP_ORIGIN": f"https://{self.host}",
        }
        login = client.get("/admin/login/", **opts)
        token = login.cookies["csrftoken"].value
        data = {
            "name": "Spam Example", "email": "spam@example.invalid",
            "kind": "partnership", "message": "This is a sample spam input that must be rejected.",
            "consent": "on", "website": "",
            "referral_source": "<script>alert(1)</script>",
            "outreach_campaign": "not a safe slug !",
        }
        result = client.post("/api/contact/", data, HTTP_X_CSRFTOKEN=token, **opts)
        self.assertEqual(result.status_code, 400)
        self.assertFalse(Enquiry.objects.exists())

    def test_toolkit_requires_administrator(self):
        client = Client()
        anon = client.get("/admin/outreach/", **self.common)
        self.assertEqual(anon.status_code, 302)
        User = get_user_model()
        staff = User.objects.create_user(
            username="outreach_staff_qa", password="test",
            email="staff@example.invalid", is_staff=True
        )
        client.force_login(staff)
        self.assertEqual(client.get("/admin/outreach/", **self.common).status_code, 302)
        admin = User.objects.create_superuser(
            username="outreach_admin_qa", email="admin@example.invalid", password="test"
        )
        client.force_login(admin)
        response = client.get("/admin/outreach/", **self.common)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Outreach Toolkit", response.content)
        self.assertIn(b"/partner-with-us/?src=whatsapp", response.content)
        self.assertIn(b"/volunteer/?src=email", response.content)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotIn(b"Private Sponsor Name", response.content)

    def test_source_breakdown_does_not_claim_verified_referrals(self):
        Enquiry.objects.create(
            kind="partnership", name="Private Partner",
            email="private@example.invalid",
            message="A real partner would use this confidential contact route.",
            referral_source="whatsapp",
            outreach_campaign="initiative-sample",
        )
        admin = get_user_model().objects.create_superuser(
            username="source_dashboard_qa", email="owner@example.invalid",
            password="test"
        )
        client = Client()
        client.force_login(admin)
        dashboard = client.get("/admin/growth/", **self.common)
        self.assertEqual(dashboard.status_code, 200)
        self.assertIn(b"Enquiry source tags", dashboard.content)
        self.assertIn(b"not confirmed visitor acquisition", dashboard.content)
        report = client.get("/admin/growth/export.csv", **self.common)
        self.assertEqual(report.status_code, 200)
        self.assertIn(b"enquiry_referral_tag,whatsapp,1", report.content)
        self.assertNotIn(b"private@example.invalid", report.content)
