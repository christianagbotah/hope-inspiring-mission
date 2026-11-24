from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .models import Enquiry, NewsletterSubscriber, SubmissionAttempt
from .views import _throttle
from django.test.client import RequestFactory
from django.core import signing
from django.core.management import call_command
from django.utils import timezone
from datetime import timedelta
from urllib.parse import urlparse
from .mail_config import unsubscribe_link

class PublicFormTests(TestCase):
    def setUp(self):
        self.client=Client(enforce_csrf_checks=True)
        self.host="hope-staging.163.245.212.15.sslip.io"
        self.common={"HTTP_HOST":self.host,"HTTP_X_FORWARDED_PROTO":"https","HTTP_REFERER":"https://"+self.host+"/contact/","HTTP_ORIGIN":"https://"+self.host}
        self.data={
            "kind":"contact", "name":"Test Example", "email":"example@example.invalid",
            "message":"This is a valid sample enquiry for the website test.",
            "consent":"on", "website":""
        }
    def token(self):
        response=self.client.get("/admin/login/", **self.common)
        self.assertEqual(response.status_code,200)
        cookie=response.cookies.get("csrftoken")
        if cookie: self.client.cookies["csrftoken"]=cookie.value
        return self.client.cookies["csrftoken"].value
    @override_settings(
        HIM_EMAIL_DELIVERY_ENABLED=True,
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST="smtp.example.invalid",
    )
    @patch("mission.views.send_mail")
    def test_valid_enquiry_saved(self,mail):
        token=self.token()
        r=self.client.post("/api/contact/",self.data,HTTP_X_CSRFTOKEN=token,**self.common)
        self.assertEqual(r.status_code,302)
        self.assertEqual(Enquiry.objects.count(),1)
        self.assertEqual(Enquiry.objects.first().email,"example@example.invalid")
        mail.assert_called_once()
    def test_csrf_is_required(self):
        r=self.client.post("/api/contact/",self.data,**self.common)
        self.assertEqual(r.status_code,403)
        self.assertFalse(Enquiry.objects.exists())
    def test_consent_required(self):
        token=self.token()
        data={**self.data}
        data.pop("consent")
        r=self.client.post("/api/contact/",data,HTTP_X_CSRFTOKEN=token,**self.common)
        self.assertEqual(r.status_code,400)
        self.assertFalse(Enquiry.objects.exists())
    @override_settings(
        HIM_EMAIL_DELIVERY_ENABLED=True,
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST="smtp.example.invalid",
    )
    @patch("mission.views.send_mail")
    def test_double_opt_in(self,mail):
        mail.return_value=1
        token=self.token()
        r=self.client.post("/api/newsletter/",{"email":"news@example.invalid","consent":"on"},HTTP_X_CSRFTOKEN=token,**self.common)
        self.assertEqual(r.status_code,302)
        subscriber=NewsletterSubscriber.objects.get(email="news@example.invalid")
        self.assertFalse(subscriber.active)
        mail.assert_called_once()
        self.assertIn("/api/newsletter/unsubscribe/", mail.call_args.kwargs["message"])
        signed=signing.dumps(subscriber.email,salt="hope-newsletter-confirm-v1")
        url=reverse("confirm_newsletter",kwargs={"token":signed})
        landing=self.client.get(url,**self.common)
        self.assertEqual(landing.status_code,200)
        self.assertContains(landing,"Yes, confirm my subscription")
        subscriber.refresh_from_db()
        self.assertFalse(subscriber.active)
        confirm=self.client.post(url,HTTP_X_CSRFTOKEN=token,**self.common)
        self.assertEqual(confirm.status_code,200)
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.active)
    def test_disabled_email_rejects_newsletter_without_storing_address(self):
        token=self.token()
        result=self.client.post(
            "/api/newsletter/",
            {"email":"new@example.invalid","consent":"on"},
            HTTP_X_CSRFTOKEN=token,**self.common,
        )
        self.assertEqual(result.status_code,503)
        self.assertFalse(NewsletterSubscriber.objects.exists())

    @override_settings(
        HIM_EMAIL_DELIVERY_ENABLED=True,
        EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend",
        EMAIL_HOST="smtp.example.invalid",
    )
    @patch("mission.views.send_mail",side_effect=ConnectionError("SMTP unavailable"))
    def test_failed_email_rejects_newsletter_without_storing_address(self,mail):
        token=self.token()
        result=self.client.post(
            "/api/newsletter/",
            {"email":"new@example.invalid","consent":"on"},
            HTTP_X_CSRFTOKEN=token,**self.common,
        )
        self.assertEqual(result.status_code,503)
        self.assertFalse(NewsletterSubscriber.objects.exists())
        mail.assert_called_once()

    @patch("mission.views.send_mail")
    def test_contact_is_stored_even_when_smtp_not_enabled(self,mail):
        token=self.token()
        result=self.client.post(
            "/api/contact/",self.data,HTTP_X_CSRFTOKEN=token,**self.common
        )
        self.assertEqual(result.status_code,302)
        self.assertEqual(Enquiry.objects.count(),1)
        mail.assert_not_called()

    def test_unsubscribe_requires_explicit_confirmation(self):
        address="subscribed@example.invalid"
        subscriber=NewsletterSubscriber.objects.create(email=address,active=True)
        uri=urlparse(unsubscribe_link(address,"https://"+self.host)).path
        landing=self.client.get(uri,**self.common)
        self.assertEqual(landing.status_code,200)
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.active)
        self.assertIn("noindex",landing.headers.get("X-Robots-Tag",""))
        csrf=self.token()
        action=self.client.post(uri,HTTP_X_CSRFTOKEN=csrf,**self.common)
        self.assertEqual(action.status_code,200)
        subscriber.refresh_from_db()
        self.assertFalse(subscriber.active)

    def test_unsubscribe_cannot_be_forged(self):
        response=self.client.get(
            "/api/newsletter/unsubscribe/invalid-token/",**self.common
        )
        self.assertEqual(response.status_code,400)

    def test_unsubscribe_post_requires_csrf(self):
        uri=urlparse(unsubscribe_link(
            "subscribed@example.invalid","https://"+self.host
        )).path
        NewsletterSubscriber.objects.create(
            email="subscribed@example.invalid",active=True
        )
        response=self.client.post(uri,**self.common)
        self.assertEqual(response.status_code,403)
        self.assertTrue(NewsletterSubscriber.objects.get(
            email="subscribed@example.invalid"
        ).active)

    def test_retention_prunes_expired_throttle_attempts_only(self):
        expired=SubmissionAttempt.objects.create(key="expired")
        recent=SubmissionAttempt.objects.create(key="recent")
        SubmissionAttempt.objects.filter(pk=expired.pk).update(
            created_at=timezone.now()-timedelta(days=3)
        )
        call_command("prune_submission_attempts",days=2,verbosity=0)
        self.assertFalse(SubmissionAttempt.objects.filter(pk=expired.pk).exists())
        self.assertTrue(SubmissionAttempt.objects.filter(pk=recent.pk).exists())

    def test_retention_dry_run_keeps_all_records(self):
        expired=SubmissionAttempt.objects.create(key="expired")
        SubmissionAttempt.objects.filter(pk=expired.pk).update(
            created_at=timezone.now()-timedelta(days=3)
        )
        call_command("prune_submission_attempts",days=2,dry_run=True,verbosity=0)
        self.assertTrue(SubmissionAttempt.objects.filter(pk=expired.pk).exists())

    def test_proxy_ip_is_not_global(self):
        rf=RequestFactory()
        a=rf.post("/api/contact/",REMOTE_ADDR="127.0.0.1",HTTP_X_REAL_IP="198.51.100.10")
        b=rf.post("/api/contact/",REMOTE_ADDR="127.0.0.1",HTTP_X_REAL_IP="198.51.100.11")
        self.assertTrue(_throttle(a,"enquiry"))
        self.assertTrue(_throttle(b,"enquiry"))
        self.assertEqual(SubmissionAttempt.objects.values("key").distinct().count(),2)
    def test_untrusted_proxy_header_not_used(self):
        rf=RequestFactory()
        a=rf.post("/api/contact/",REMOTE_ADDR="198.51.100.5",HTTP_X_REAL_IP="198.51.100.10")
        b=rf.post("/api/contact/",REMOTE_ADDR="198.51.100.5",HTTP_X_REAL_IP="198.51.100.11")
        self.assertTrue(_throttle(a,"enquiry"))
        self.assertTrue(_throttle(b,"enquiry"))
        self.assertEqual(SubmissionAttempt.objects.values("key").distinct().count(),1)
