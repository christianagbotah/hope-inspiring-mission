"""Public form recovery: invalid enquiries stay on their Wagtail page.

Tests never send real email or write to the production database.
"""
from unittest.mock import patch

from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from wagtail.models import Page, Site

from home.models import HomePage
from mission.views import _safe_redirect
from mission.models import (
    CampaignPage, ContactPage, Enquiry, PartnershipPage,
    SectionIndexPage, VolunteerPage,
)


class SafeReturnUrlTests(SimpleTestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.host = "www.hopeinspiringmission.org"

    def request(self, path, referer):
        return self.factory.post(
            path, secure=True, HTTP_HOST=self.host, HTTP_REFERER=referer
        )

    def test_newsletter_can_return_to_homepage(self):
        request = self.request(
            "/api/newsletter/", "https://www.hopeinspiringmission.org/"
        )
        self.assertEqual(
            _safe_redirect(request, "/newsletter/"),
            "https://www.hopeinspiringmission.org/?sent=1",
        )

    def test_contact_retry_from_api_does_not_redirect_to_get_405(self):
        request = self.request(
            "/api/contact/", "https://www.hopeinspiringmission.org/api/contact/"
        )
        self.assertEqual(
            _safe_redirect(request, "/contact/"), "/contact/?sent=1"
        )

    def test_private_or_external_return_url_is_rejected(self):
        for referer in (
            "https://unrelated.example.invalid/contact/",
            "https://www.hopeinspiringmission.org/admin/",
            "https://www.hopeinspiringmission.org/api/newsletter/",
        ):
            with self.subTest(referer=referer):
                self.assertEqual(
                    _safe_redirect(
                        self.request("/api/contact/", referer),
                        "/contact/",
                    ),
                    "/contact/?sent=1",
                )


@override_settings(HIM_EMAIL_DELIVERY_ENABLED=False)
class PublicEnquiryRecoveryTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.opts = {
            "HTTP_HOST": self.host,
            "HTTP_X_FORWARDED_PROTO": "https",
            "HTTP_ORIGIN": f"https://{self.host}",
        }
        root = Page.get_first_root_node()
        self.home = root.add_child(instance=HomePage(
            title="Recovery Site", slug="recovery-site",
        ))
        site = Site.objects.get(is_default_site=True)
        site.root_page = self.home
        site.save(update_fields=["root_page"])
        self.contact = self.home.add_child(instance=ContactPage(
            title="Contact", slug="contact",
        ))
        self.volunteer = self.home.add_child(instance=VolunteerPage(
            title="Volunteer", slug="volunteer",
        ))
        self.partner = self.home.add_child(instance=PartnershipPage(
            title="Partner", slug="partner-with-us",
        ))
        causes = self.home.add_child(instance=SectionIndexPage(
            title="Causes", slug="causes", section_kind="campaigns",
        ))
        self.campaign = causes.add_child(instance=CampaignPage(
            title="School Campaign", slug="school-campaign",
            summary="A published programme for discussions about supporting education.",
        ))
        self.valid = {
            "kind": "contact",
            "name": "Visitor Example",
            "email": "visitor@example.invalid",
            "phone": "",
            "subject": "An enquiry",
            "message": "I would like to learn more about the mission programme.",
            "consent": "on",
            "website": "",
            "referral_source": "unattributed",
            "outreach_campaign": "",
        }

    def test_invalid_contact_preserves_escaped_fields_and_marks_errors(self):
        payload = {
            **self.valid,
            "name": "A",
            "email": "not-an-email",
            "message": "Please discuss <script>alert('test')</script> with me.",
        }
        response = self.client.post("/api/contact/", payload, **self.opts)
        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "mission/contact_page.html")
        body = response.content.decode()
        self.assertIn("Your enquiry has not been sent.", body)
        self.assertIn("enquiry-recovery.js", body)
        self.assertIn("aria-invalid=\"true\"", body)
        self.assertIn('value="not-an-email"', body)
        self.assertIn('&lt;script&gt;alert(', body)
        self.assertNotIn("<script>alert('test')</script>", body)
        self.assertIn('name="consent" type="checkbox" required checked', body)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("noindex", response["X-Robots-Tag"])
        self.assertFalse(Enquiry.objects.exists())

    def test_invalid_volunteer_shows_message_and_consent_errors(self):
        payload = {
            **self.valid, "kind": "volunteer",
            "subject": "Computer classes",
            "message": "short",
        }
        payload.pop("consent")
        response = self.client.post("/api/contact/", payload, **self.opts)
        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "mission/volunteer_page.html")
        self.assertContains(response, "Area of interest", status_code=400)
        self.assertContains(response, "Computer classes", status_code=400)
        self.assertContains(response, 'id="enquiry-message-error"', status_code=400)
        self.assertContains(response, 'id="enquiry-consent-error"', status_code=400)
        self.assertFalse(Enquiry.objects.exists())

    def test_invalid_partnership_keeps_selected_campaign_and_referral_tag(self):
        payload = {
            **self.valid, "kind": "partnership",
            "email": "invalid-address",
            "subject": "Education and skills",
            "organization": "Example Community Org",
            "interested_campaign": str(self.campaign.pk),
            "referral_source": "whatsapp",
            "outreach_campaign": "initiative-school-campaign",
        }
        response = self.client.post("/api/contact/", payload, **self.opts)
        self.assertEqual(response.status_code, 400)
        self.assertTemplateUsed(response, "mission/partnership_page.html")
        body = response.content.decode()
        self.assertIn(f'<option value="{self.campaign.pk}" selected>', body)
        self.assertIn('<option value="Education and skills" selected>', body)
        self.assertIn('value="Example Community Org"', body)
        self.assertIn('name="referral_source" value="whatsapp"', body)
        self.assertIn('name="outreach_campaign" value="initiative-school-campaign"', body)
        self.assertIn('id="partner-email-error"', body)
        self.assertIn("Selected initiative:", body)
        self.assertEqual(Enquiry.objects.count(), 0)

    def test_hidden_referral_tampering_resets_without_losing_public_message(self):
        payload = {
            **self.valid,
            "referral_source": "unsupported-source",
            "outreach_campaign": "NOT A SLUG",
        }
        response = self.client.post(
            "/api/contact/?src=unsupported-source&campaign=NOT%20A%20SLUG",
            payload, **self.opts,
        )
        self.assertEqual(response.status_code, 400)
        body = response.content.decode()
        self.assertIn("Invalid outreach link details were cleared.", body)
        self.assertIn('name="referral_source" value="unattributed"', body)
        self.assertIn('name="outreach_campaign" value=""', body)
        self.assertNotIn('value="unsupported-source"', body)
        self.assertNotIn('value="NOT A SLUG"', body)
        self.assertIn(payload["message"], body)
        self.assertFalse(Enquiry.objects.exists())

    def test_foreign_campaign_is_rejected_without_leaking_other_site(self):
        root = Page.get_first_root_node()
        other = root.add_child(instance=HomePage(
            title="Another Charity", slug="another-charity",
        ))
        causes = other.add_child(instance=SectionIndexPage(
            title="Other Causes", slug="other-causes", section_kind="campaigns",
        ))
        foreign = causes.add_child(instance=CampaignPage(
            title="Secret Unrelated Campaign", slug="secret-unrelated",
            summary="A public campaign from another separate Wagtail site.",
        ))
        payload = {
            **self.valid, "kind": "partnership",
            "interested_campaign": str(foreign.pk),
        }
        response = self.client.post("/api/contact/", payload, **self.opts)
        self.assertEqual(response.status_code, 400)
        body = response.content.decode()
        self.assertIn('id="partner-campaign-error"', body)
        self.assertNotIn(f'<option value="{foreign.pk}">', body)
        self.assertNotIn("Secret Unrelated Campaign", body)
        self.assertFalse(Enquiry.objects.exists())

    @patch("mission.views.send_mail")
    def test_valid_submission_after_error_is_saved_and_confirmation_is_clean(self, mail):
        bad = {**self.valid, "email": "invalid"}
        self.assertEqual(
            self.client.post("/api/contact/", bad, **self.opts).status_code, 400
        )
        self.assertFalse(Enquiry.objects.exists())
        good = {
            **self.valid,
            "email": "visitor@example.invalid",
            "referral_source": "qr",
            "outreach_campaign": "initiative-school-campaign",
        }
        response = self.client.post(
            "/api/contact/", good, **{
                **self.opts,
                "HTTP_REFERER": f"https://{self.host}/contact/",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response["Location"], f"https://{self.host}/contact/?sent=1"
        )
        self.assertNotIn(good["message"], response["Location"])
        enquiry = Enquiry.objects.get()
        self.assertEqual(enquiry.referral_source, "qr")
        self.assertEqual(enquiry.outreach_campaign, "initiative-school-campaign")
        self.assertEqual(enquiry.email, "visitor@example.invalid")
        self.assertEqual(enquiry.mail_handoff_status, "disabled")
        mail.assert_not_called()
        followup = self.client.get(response["Location"], **self.opts)
        self.assertContains(followup, "Thank you. Your enquiry was received.")

    def test_corrected_form_does_not_redirect_back_to_post_only_endpoint(self):
        self.assertEqual(
            self.client.post(
                "/api/contact/",
                {**self.valid, "email": "broken-email"},
                **self.opts,
            ).status_code, 400,
        )
        self.assertFalse(Enquiry.objects.exists())
        # A real browser now sends the validation-error endpoint as Referer.
        corrected = self.client.post(
            "/api/contact/",
            self.valid,
            **{
                **self.opts,
                "HTTP_REFERER": f"https://{self.host}/api/contact/",
            },
        )
        self.assertEqual(corrected.status_code, 302)
        self.assertEqual(corrected["Location"], "/contact/?sent=1")
        self.assertEqual(Enquiry.objects.count(), 1)
        self.assertEqual(
            self.client.get(corrected["Location"], **self.opts).status_code, 200
        )

    def test_normal_get_has_blank_form_and_does_not_echo_validation_error(self):
        for path in ("/contact/", "/volunteer/", "/partner-with-us/"):
            with self.subTest(path=path):
                response = self.client.get(path, **self.opts)
                self.assertEqual(response.status_code, 200)
                self.assertNotContains(response, "Your enquiry has not been sent.")
                self.assertNotContains(response, 'aria-invalid="true"')
                self.assertNotContains(response, "enquiry-recovery.js")
