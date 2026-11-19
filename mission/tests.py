from unittest.mock import patch
from django.test import TestCase, Client, override_settings
from django.urls import reverse
from .models import Enquiry, NewsletterSubscriber, SubmissionAttempt
from .views import _throttle
from django.test.client import RequestFactory
from django.core import signing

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
    @patch("mission.views.send_mail")
    def test_double_opt_in(self,mail):
        token=self.token()
        r=self.client.post("/api/newsletter/",{"email":"news@example.invalid","consent":"on"},HTTP_X_CSRFTOKEN=token,**self.common)
        self.assertEqual(r.status_code,302)
        subscriber=NewsletterSubscriber.objects.get(email="news@example.invalid")
        self.assertFalse(subscriber.active)
        mail.assert_called_once()
        signed=signing.dumps(subscriber.email,salt="hope-newsletter-confirm-v1")
        confirm=self.client.get(reverse("confirm_newsletter",kwargs={"token":signed}),**self.common)
        self.assertEqual(confirm.status_code,200)
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.active)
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
