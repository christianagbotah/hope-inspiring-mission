"""External donation destinations require approved owner verification.

A valid payment-provider domain alone is not proof of a receiving account's
ownership. These tests protect the fail-closed CMS and public redirect design.
"""
from django.core.exceptions import ValidationError
from django.test import TestCase
from wagtail.models import Page, Site

from home.models import HomePage
from mission.models import DonationPage, SiteIdentity, SupportClick


class GivingApprovalsTests(TestCase):
    def setUp(self):
        self.site = Site.objects.get(is_default_site=True)
        self.identity = SiteIdentity.for_site(self.site)
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.request_opts = {
            "HTTP_HOST": self.host, "HTTP_X_FORWARDED_PROTO": "https",
        }

    def test_prefilled_provider_urls_do_not_authorize_public_redirects(self):
        self.assertTrue(self.identity.paypal_url)
        self.assertTrue(self.identity.cashapp_url)
        self.assertFalse(self.identity.paypal_approved)
        self.assertFalse(self.identity.cashapp_approved)
        self.assertFalse(self.identity.zelle_approved)
        for channel in ("paypal", "cashapp"):
            with self.subTest(channel=channel):
                result = self.client.get(
                    f"/support/{channel}/", **self.request_opts
                )
                self.assertEqual(result.status_code, 503)
                self.assertNotIn("Location", result)
        self.assertFalse(SupportClick.objects.exists())

    def test_approved_provider_redirect_still_tracks_click_not_payment(self):
        self.identity.paypal_approved = True
        self.identity.cashapp_approved = True
        self.identity.full_clean()
        self.identity.save()
        for channel in ("paypal", "cashapp"):
            response = self.client.get(f"/support/{channel}/", **self.request_opts)
            self.assertEqual(response.status_code, 302)
            self.assertTrue(response["Location"].startswith("https://"))
        self.assertEqual(SupportClick.objects.count(), 2)

    def test_approved_url_cannot_change_without_revoking_approval(self):
        self.identity.paypal_approved = True
        self.identity.full_clean()
        self.identity.save()
        self.identity.paypal_url = "https://www.paypal.com/paypalme/different-account"
        with self.assertRaises(ValidationError):
            self.identity.full_clean()
        self.identity.paypal_approved = False
        self.identity.full_clean()
        self.identity.save()
        self.assertEqual(
            self.client.get("/support/paypal/", **self.request_opts).status_code,
            503,
        )
        self.assertFalse(SupportClick.objects.exists())

    def test_cannot_approve_non_provider_or_empty_account(self):
        self.identity.paypal_url = "https://unauthorised.example/collect"
        self.identity.paypal_approved = True
        with self.assertRaises(ValidationError):
            self.identity.full_clean()
        self.identity.paypal_approved = False
        self.identity.zelle_email = ""
        self.identity.zelle_approved = True
        with self.assertRaises(ValidationError):
            self.identity.full_clean()

    def test_donation_page_does_not_publish_unapproved_account(self):
        root = Page.get_first_root_node()
        home = root.add_child(instance=HomePage(
            title="Hope Donation Test Home", slug="giving-test-home",
        ))
        home.add_child(instance=DonationPage(title="Donate", slug="donate"))
        self.site.root_page = home
        self.site.hostname = self.host
        self.site.save(update_fields=["root_page", "hostname"])
        response = self.client.get("/donate/", **self.request_opts)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertNotIn('href="/support/paypal/"', html)
        self.assertNotIn('href="/support/cashapp/"', html)
        self.assertNotIn("$HIMFI", html)
        self.assertIn("pending recipient-account verification", html)
        self.assertIn("Contact Hope Inspiring Mission", html)

        self.identity.paypal_approved = True
        self.identity.full_clean()
        self.identity.save()
        approved = self.client.get("/donate/", **self.request_opts)
        self.assertContains(approved, 'href="/support/paypal/"')
        self.assertNotContains(approved, 'href="/support/cashapp/"')
        self.assertNotContains(approved, "$HIMFI")
