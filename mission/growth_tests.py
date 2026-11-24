from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .models import (
    CampaignPage, Enquiry, SiteIdentity, SupportClick, VerifiedGift,
)
from .views import _approved_support_url


class FundraisingSafetyTests(TestCase):
    def setUp(self):
        self.host = "hope-staging.163.245.212.15.sslip.io"
        self.client = Client(enforce_csrf_checks=True)
        self.common = {"HTTP_HOST": self.host, "HTTP_X_FORWARDED_PROTO": "https"}
        from wagtail.models import Site
        identity = SiteIdentity.for_site(Site.objects.get(is_default_site=True))
        identity.paypal_url = "https://www.paypal.com/paypalme/himfi"
        identity.cashapp_url = "https://cash.app/$HIMFI"
        # Only these tests explicitly approve the fixture destinations.
        identity.paypal_approved = True
        identity.cashapp_approved = True
        identity.save()

    def test_approved_and_rejected_redirects(self):
        self.assertTrue(_approved_support_url("https://www.paypal.com/paypalme/himfi"))
        self.assertTrue(_approved_support_url("https://cash.app/$HIMFI"))
        for candidate in (
            "http://www.paypal.com/unsafe",
            "https://paypal.com.attacker.invalid/steal",
            "https://example.org/paypal",
            "https://evil@paypal.com:444/give",
            "javascript:alert(1)",
            "https://paypal.com:badport/pay",
        ):
            self.assertFalse(_approved_support_url(candidate), candidate)

    def test_support_click_is_just_a_click_not_a_gift(self):
        result = self.client.get("/support/paypal/", **self.common)
        self.assertEqual(result.status_code,302)
        self.assertEqual(result["Location"], "https://www.paypal.com/paypalme/himfi")
        self.assertEqual(SupportClick.objects.count(),1)
        self.assertEqual(VerifiedGift.objects.count(),0)
        self.assertEqual(result["Cache-Control"], "no-store")

    def test_reject_unapproved_destination_without_telemetry(self):
        from wagtail.models import Site
        identity = SiteIdentity.for_site(Site.objects.get(is_default_site=True))
        identity.paypal_url = "https://example.com/unauthorized"
        identity.save()
        result = self.client.get("/support/paypal/", **self.common)
        self.assertEqual(result.status_code,503)
        self.assertFalse(SupportClick.objects.exists())

    def test_gift_must_have_positive_amount_and_valid_reference(self):
        bad = VerifiedGift(
            amount=Decimal("-10.00"),currency_code="USD",
            provider="PayPal",external_reference="NOPE",status="verified"
        )
        with self.assertRaises(ValidationError):
            bad.full_clean()
        other = VerifiedGift(
            amount=Decimal("10.00"),currency_code="USD",
            provider="PayPal",external_reference="",status="verified"
        )
        with self.assertRaises(ValidationError):
            other.full_clean()
        gift = VerifiedGift(
            amount=Decimal("10.00"),currency_code="USD",
            provider="PayPal",external_reference="RECONCILED-TEST-1",status="pending"
        )
        gift.full_clean();gift.save()
        self.assertIsNone(gift.reconciled_at)
        gift.status = "verified";gift.save();gift.refresh_from_db()
        self.assertIsNotNone(gift.reconciled_at)
        gift.status = "reversed";gift.save();gift.refresh_from_db()
        self.assertIsNone(gift.reconciled_at)

    def test_growth_dashboard_requires_admin(self):
        anon=self.client.get("/admin/growth/",**self.common)
        self.assertEqual(anon.status_code,302)
        User=get_user_model()
        ordinary=User.objects.create_user(username="ordinary_growth_test",password="not-used",is_staff=True)
        self.client.force_login(ordinary)
        blocked=self.client.get("/admin/growth/",**self.common)
        self.assertEqual(blocked.status_code,302)
        admin=User.objects.create_superuser(username="owner_growth_test",email="owner@example.invalid",password="not-used")
        self.client.force_login(admin)
        allowed=self.client.get("/admin/growth/",**self.common)
        self.assertEqual(allowed.status_code,200)
        self.assertIn(b"Growth &amp; Impact",allowed.content)
        self.assertIn(b"0 recorded",allowed.content)
        self.assertIn("no-store",allowed["Cache-Control"])
        self.assertIn("private",allowed["Cache-Control"])

    def test_public_partnership_form_creates_pipeline_record(self):
        login=self.client.get("/admin/login/",**self.common)
        self.assertEqual(login.status_code,200)
        csrf=login.cookies.get("csrftoken")
        self.client.cookies["csrftoken"]=csrf.value
        data={
            "kind":"partnership","name":"Sponsor Test","email":"sponsor@example.invalid",
            "organization":"Example Foundation", "phone":"","subject":"Project sponsorship",
            "message":"We would like to discuss funding an education project with you.",
            "consent":"on", "website":""
        }
        response=self.client.post(
            "/api/contact/", data, HTTP_X_CSRFTOKEN=csrf.value,
            HTTP_REFERER="https://"+self.host+"/partner-with-us/",
            HTTP_ORIGIN="https://"+self.host,**self.common
        )
        self.assertEqual(response.status_code,302)
        enquiry=Enquiry.objects.get(kind="partnership")
        self.assertEqual(enquiry.organization,"Example Foundation")
        self.assertEqual(enquiry.stage,"new")
        self.assertEqual(response["Location"],"https://"+self.host+"/partner-with-us/?sent=1")
