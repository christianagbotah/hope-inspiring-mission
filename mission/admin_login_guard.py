"""PostgreSQL-backed, privacy-preserving CMS login password-spray guard.

Use a keyed digest of the Nginx-vetted client IP, not the raw address,
username, password, user agent or email.  Only *failed* authentication attempts
are counted and records are removed by the existing retention job.  All
workers share the same database; no process-local counters or paid service.
"""
from datetime import timedelta
from hashlib import sha256
import hmac
import ipaddress

from django.conf import settings
from django.contrib.auth.signals import user_login_failed
from django.http import HttpResponse
from django.utils import timezone

from .models import SubmissionAttempt

LOGIN_PATHS = frozenset(("/admin/login/", "/django-admin/login/"))
FAILURE_LIMIT = 10
WINDOW_MINUTES = 15


def _request_ip(request):
    # Never trust client-supplied forwarding headers from untrusted peers.
    # The local Nginx reverse proxy overwrites X-Real-IP with the remote peer.
    remote = request.META.get("REMOTE_ADDR", "")
    if remote in ("127.0.0.1", "::1"):
        forwarded = request.META.get("HTTP_X_REAL_IP", "")
        try:
            return str(ipaddress.ip_address(forwarded))
        except (ValueError, TypeError):
            pass
    try:
        return str(ipaddress.ip_address(remote))
    except (ValueError, TypeError):
        return "unknown"


def _digest(request):
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        ("cms-login:" + _request_ip(request)).encode("utf-8"),
        sha256,
    ).hexdigest()


def _failed_count(request):
    since = timezone.now() - timedelta(minutes=WINDOW_MINUTES)
    return SubmissionAttempt.objects.filter(
        key=_digest(request), created_at__gte=since
    ).count()


def record_failed_admin_login(sender, credentials, request=None, **kwargs):
    """Django's failed-login signal; never persist or inspect credentials."""
    if request is None or request.method != "POST":
        return
    if request.path not in LOGIN_PATHS:
        return
    SubmissionAttempt.objects.create(key=_digest(request))


# Dispatch UID prevents duplicate registration during Django app reloads/tests.
user_login_failed.connect(
    record_failed_admin_login,
    dispatch_uid="him.admin_login_failures.v1",
    weak=False,
)


class AdminLoginThrottle:
    """Block only POSTs to admin password forms after repeated failures."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path in LOGIN_PATHS and request.method == "POST":
            if _failed_count(request) >= FAILURE_LIMIT:
                response = HttpResponse(
                    "Too many unsuccessful administrator sign-in attempts. "
                    "Please try again in 15 minutes or contact the site owner.",
                    status=429,
                    content_type="text/plain; charset=utf-8",
                )
                response["Retry-After"] = str(WINDOW_MINUTES * 60)
                response["Cache-Control"] = "private, no-store"
                response["X-Robots-Tag"] = "noindex, nofollow"
                response["Referrer-Policy"] = "no-referrer"
                return response
        return self.get_response(request)
