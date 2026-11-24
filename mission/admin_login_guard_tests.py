"""CMS password-spray protection: real failed logins, shared counters, no PII."""
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.utils import timezone

from mission.admin_login_guard import (
    AdminLoginThrottle, FAILURE_LIMIT, _digest, _failed_count, _request_ip,
    record_failed_admin_login,
)
from mission.models import SubmissionAttempt


class AdminLoginGuardTests(TestCase):
    def setUp(self):
        self.rf = RequestFactory()
        self.ip = "198.51.100.14"
        self.host = {"REMOTE_ADDR": self.ip}

    def test_failure_is_counted_only_for_admin_password_post(self):
        request = self.rf.post("/admin/login/", **self.host)
        record_failed_admin_login(
            sender=object, credentials={"username": "do-not-store"},
            request=request,
        )
        self.assertEqual(_failed_count(request), 1)
        saved = SubmissionAttempt.objects.get()
        self.assertEqual(len(saved.key), 64)
        self.assertNotIn(self.ip, saved.key)
        self.assertNotIn("do-not-store", saved.key)
        for method, path in (
            ("get", "/admin/login/"),
            ("post", "/admin/"),
            ("post", "/api/contact/"),
            ("post", "/admin/login/attacker"),
        ):
            req = getattr(self.rf, method)(path, **self.host)
            record_failed_admin_login(
                sender=object, credentials={"password": "secret"}, request=req,
            )
        self.assertEqual(SubmissionAttempt.objects.count(), 1)
        record_failed_admin_login(sender=object, credentials={})
        self.assertEqual(SubmissionAttempt.objects.count(), 1)

    def test_real_failed_wagtail_password_attempts_activate_429(self):
        get_user_model().objects.create_superuser(
            username="guard-qa", email="guard@example.invalid",
            password="this-is-the-correct-password",
        )
        for _ in range(FAILURE_LIMIT):
            response = self.client.post(
                "/admin/login/",
                {"username": "guard-qa", "password": "wrong-password"},
                **self.host,
            )
            self.assertNotEqual(response.status_code, 429)
        request = self.rf.post("/admin/login/", **self.host)
        self.assertEqual(_failed_count(request), FAILURE_LIMIT)
        blocked = self.client.post(
            "/admin/login/",
            {"username": "guard-qa", "password": "this-is-the-correct-password"},
            **self.host,
        )
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked["Retry-After"], "900")
        self.assertIn("no-store", blocked["Cache-Control"])
        self.assertIn("noindex", blocked["X-Robots-Tag"])
        self.assertEqual(blocked["Referrer-Policy"], "no-referrer")
        self.assertNotIn("guard-qa", blocked.content.decode())
        # Reading the login page remains possible so users can seek help.
        self.assertEqual(
            self.client.get("/admin/login/", **self.host).status_code, 200
        )

    def test_separate_ip_not_blocked_and_expired_failures_ignored(self):
        blocked_ip = self.rf.post("/admin/login/", **self.host)
        for _ in range(FAILURE_LIMIT):
            SubmissionAttempt.objects.create(key=_digest(blocked_ip))
        other = self.rf.post(
            "/admin/login/", REMOTE_ADDR="203.0.113.111"
        )
        self.assertEqual(_failed_count(other), 0)
        self.assertEqual(
            self.client.post(
                "/admin/login/",
                {"username": "nonexistent", "password": "wrong"},
                REMOTE_ADDR="203.0.113.111",
            ).status_code,
            200,
        )
        SubmissionAttempt.objects.filter(key=_digest(blocked_ip)).update(
            created_at=timezone.now() - timedelta(minutes=16)
        )
        self.assertEqual(_failed_count(blocked_ip), 0)
        self.assertNotEqual(
            self.client.post(
                "/admin/login/",
                {"username": "nonexistent", "password": "wrong"},
                **self.host,
            ).status_code,
            429,
        )

    def test_django_admin_uses_same_guard(self):
        request = self.rf.post("/django-admin/login/", **self.host)
        for _ in range(FAILURE_LIMIT):
            SubmissionAttempt.objects.create(key=_digest(request))
        response = self.client.post(
            "/django-admin/login/",
            {"username": "someone", "password": "password"},
            **self.host,
        )
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "900")

    def test_reverse_proxy_ip_only_when_peer_is_loopback(self):
        proxy = self.rf.post(
            "/admin/login/", REMOTE_ADDR="127.0.0.1",
            HTTP_X_REAL_IP="203.0.113.42",
        )
        self.assertEqual(_request_ip(proxy), "203.0.113.42")
        no_proxy = self.rf.post(
            "/admin/login/", REMOTE_ADDR="198.51.100.1",
            HTTP_X_REAL_IP="203.0.113.42",
            HTTP_X_FORWARDED_FOR="1.2.3.4",
        )
        self.assertEqual(_request_ip(no_proxy), "198.51.100.1")
        forged = self.rf.post(
            "/admin/login/", REMOTE_ADDR="127.0.0.1",
            HTTP_X_REAL_IP="<invalid-data>",
        )
        self.assertEqual(_request_ip(forged), "127.0.0.1")

    def test_only_exact_admin_login_paths_intercepted(self):
        guarded = AdminLoginThrottle(lambda _request: "passed")
        for path in (
            "/admin/pages/", "/django-admin/", "/api/contact/",
            "/admin/login/unexpected",
        ):
            request = self.rf.post(path, **self.host)
            self.assertEqual(guarded(request), "passed")
        get_request = self.rf.get("/admin/login/", **self.host)
        self.assertEqual(guarded(get_request), "passed")
