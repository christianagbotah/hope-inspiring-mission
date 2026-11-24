"""Newsletter consent requires a deliberate action, never a scanner GET."""
from unittest.mock import patch

from django.core import signing
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from wagtail.models import Site
from mission.mail_config import unsubscribe_link
from mission.models import NewsletterSubscriber, SiteIdentity


class NewsletterConfirmationSafetyTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.email = "person@example.invalid"
        self.subscriber = NewsletterSubscriber.objects.create(
            email=self.email, active=False
        )
        token = signing.dumps(self.email, salt="hope-newsletter-confirm-v1")
        self.url = reverse("confirm_newsletter", kwargs={"token": token})

    def test_link_prefetch_get_and_head_cannot_activate_subscription(self):
        for _ in range(3):
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "Yes, confirm my subscription")
            self.assertNotContains(response, self.email)
            self.assertIn("no-store", response["Cache-Control"])
            self.assertIn("noindex", response["X-Robots-Tag"])
            self.subscriber.refresh_from_db()
            self.assertFalse(self.subscriber.active)
        self.assertEqual(self.client.head(self.url).status_code, 405)
        self.subscriber.refresh_from_db()
        self.assertFalse(self.subscriber.active)

    def test_post_without_csrf_is_blocked_without_mutation(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 403)
        self.subscriber.refresh_from_db()
        self.assertFalse(self.subscriber.active)

    def test_explicit_form_post_confirms_once(self):
        landing = self.client.get(self.url)
        self.assertEqual(landing.status_code, 200)
        self.assertIn("csrftoken", self.client.cookies)
        csrf = self.client.cookies["csrftoken"].value
        response = self.client.post(self.url, HTTP_X_CSRFTOKEN=csrf)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Subscription confirmed")
        self.assertIn("no-store", response["Cache-Control"])
        self.subscriber.refresh_from_db()
        self.assertTrue(self.subscriber.active)
        replay = self.client.get(self.url)
        self.assertEqual(replay.status_code, 200)
        self.assertContains(replay, "already subscribed")
        self.assertNotContains(replay, "Yes, confirm my subscription")

    def test_signed_token_unknown_subscriber_cannot_create_one(self):
        # First obtain a real CSRF cookie while the subscriber exists.
        # Without it, the middleware correctly rejects POST with 403 before
        # the view has a chance to return the missing-record 400 response.
        landing = self.client.get(self.url)
        self.assertEqual(landing.status_code, 200)
        csrf = self.client.cookies["csrftoken"].value
        self.subscriber.delete()
        for method in ("get", "post"):
            if method == "post":
                response = self.client.post(self.url, HTTP_X_CSRFTOKEN=csrf)
            else:
                response = self.client.get(self.url)
            self.assertEqual(response.status_code, 400)
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(NewsletterSubscriber.objects.count(), 0)

    def test_forged_and_expired_tokens_do_not_confirm(self):
        forged = reverse("confirm_newsletter", kwargs={"token": "not-a-token"})
        response = self.client.get(forged)
        self.assertEqual(response.status_code, 400)
        with patch("mission.views.signing.loads", side_effect=signing.SignatureExpired("expired")):
            response = self.client.get(self.url)
            self.assertEqual(response.status_code, 400)
            self.assertIn("noindex", response["X-Robots-Tag"])
        self.subscriber.refresh_from_db()
        self.assertFalse(self.subscriber.active)

    def test_signed_non_string_payload_is_rejected(self):
        signed = signing.dumps(
            {"email": self.email}, salt="hope-newsletter-confirm-v1"
        )
        uri = reverse("confirm_newsletter", kwargs={"token": signed})
        self.assertEqual(self.client.get(uri).status_code, 400)
        self.subscriber.refresh_from_db()
        self.assertFalse(self.subscriber.active)

    @override_settings(HIM_STAGING=False)
    def test_signed_links_never_appear_in_canonical_metadata_or_analytics(self):
        site = Site.objects.get(is_default_site=True)
        identity = SiteIdentity.for_site(site)
        identity.analytics_measurement_id = "G-ABC1234567"
        identity.save(update_fields=["analytics_measurement_id"])
        get_confirmation = self.client.get(self.url)
        self.assertEqual(get_confirmation.status_code, 200)
        html = get_confirmation.content.decode()
        self.assertIn('rel="canonical" href="http://testserver/newsletter/"', html)
        self.assertNotIn('rel="canonical" href="http://testserver/api/newsletter/', html)
        self.assertNotIn("analytics-consent.js", html)
        self.assertNotIn("G-ABC1234567", html)
        self.assertEqual(get_confirmation["Referrer-Policy"], "no-referrer")

        unsubscribe_path = reverse("unsubscribe_newsletter", kwargs={
            "token": signing.dumps(self.email, salt="hope-newsletter-unsubscribe-v1")
        })
        get_unsubscribe = self.client.get(unsubscribe_path)
        self.assertEqual(get_unsubscribe.status_code, 200)
        self.assertIn('rel="canonical" href="http://testserver/newsletter/"',
                      get_unsubscribe.content.decode())
        self.assertNotIn("analytics-consent.js", get_unsubscribe.content.decode())
        self.assertEqual(get_unsubscribe["Referrer-Policy"], "no-referrer")
