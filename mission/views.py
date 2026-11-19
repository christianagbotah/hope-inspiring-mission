"""Secure form handlers, opt-in confirmation and staging health endpoints."""
import hashlib
import hmac
import ipaddress
from datetime import timedelta

from django import forms
from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.db import connection, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST

from .models import Enquiry, NewsletterSubscriber, SubmissionAttempt


class EnquiryForm(forms.Form):
    name = forms.CharField(max_length=120, min_length=2)
    email = forms.EmailField(max_length=180)
    phone = forms.CharField(max_length=40, required=False)
    subject = forms.CharField(max_length=180, required=False)
    message = forms.CharField(widget=forms.Textarea, min_length=10, max_length=4500)
    consent = forms.BooleanField(required=True)


class NewsletterForm(forms.Form):
    email = forms.EmailField(max_length=180)
    consent = forms.BooleanField(required=True)


def _safe_redirect(request, fallback):
    referer = request.headers.get("Referer", "")
    if referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        destination = referer.split("?", 1)[0]
    else:
        destination = fallback
    return destination + ("&" if "?" in destination else "?") + "sent=1"


def _throttle(request, kind):
    """Database-backed per-IP window; resilient across gunicorn workers."""
    # Only honor Nginx's X-Real-IP when the immediate peer is our local proxy.
    # Nginx overwrites this header with its own remote address; external
    # requests must never be able to forge the throttle key.
    raw = request.META.get("REMOTE_ADDR", "unknown")
    if raw in ("127.0.0.1", "::1"):
        forwarded = request.META.get("HTTP_X_REAL_IP", "")
        try:
            raw = str(ipaddress.ip_address(forwarded))
        except ValueError:
            pass
    hashed = hmac.new(settings.SECRET_KEY.encode(), f"{kind}:{raw}".encode(), hashlib.sha256).hexdigest()
    cutoff = timezone.now() - timedelta(hours=1)
    if SubmissionAttempt.objects.filter(key=hashed, created_at__gte=cutoff).count() >= 5:
        return False
    SubmissionAttempt.objects.create(key=hashed)
    return True


@require_POST
def submit_enquiry(request):
    kind = request.POST.get("kind", "")
    if kind not in ("contact", "volunteer") or request.POST.get("website"):
        return HttpResponse("Invalid request", status=400)
    if not _throttle(request, "enquiry"):
        return HttpResponse("Too many requests; please try again later.", status=429)
    form = EnquiryForm(request.POST)
    if not form.is_valid():
        return HttpResponse("Please correct the required fields.", status=400)
    data = form.cleaned_data
    enquiry = Enquiry.objects.create(
        kind=kind,
        name=data["name"].strip(),
        email=data["email"].lower().strip(),
        phone=data.get("phone", "").strip(),
        subject=data.get("subject", "").strip(),
        message=data["message"].strip(),
    )
    # Mail transport is configured separately; the database record is the durable source.
    try:
        send_mail(
            subject=f"[Hope Mission] New {kind} enquiry #{enquiry.pk}",
            message=f"A new {kind} request has been received. Review it in Wagtail CMS (record {enquiry.pk}).",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[settings.DEFAULT_FROM_EMAIL],
            fail_silently=False,
        )
    except Exception:
        pass
    return redirect(_safe_redirect(request, "/contact/" if kind == "contact" else "/volunteer/"))


@require_POST
def subscribe_newsletter(request):
    if request.POST.get("website"):
        return HttpResponse("Invalid request", status=400)
    if not _throttle(request, "newsletter"):
        return HttpResponse("Too many requests; please try again later.", status=429)
    form = NewsletterForm(request.POST)
    if not form.is_valid():
        return HttpResponse("Please enter a valid email and provide consent.", status=400)
    email = form.cleaned_data["email"].lower().strip()
    subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email, defaults={"active": False})
    if not subscriber.active:
        token = signing.dumps(email, salt="hope-newsletter-confirm-v1")
        confirm_link = request.build_absolute_uri(reverse("confirm_newsletter", kwargs={"token": token}))
        try:
            send_mail(
                subject="Confirm your Hope Inspiring Mission newsletter subscription",
                message=f"To confirm you would like to receive updates, open this link:\n{confirm_link}\n\nIf you did not request this, ignore the message.",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
        except Exception:
            pass
    return redirect(_safe_redirect(request, "/newsletter/"))


@require_GET
def confirm_newsletter(request, token):
    try:
        email = signing.loads(token, salt="hope-newsletter-confirm-v1", max_age=60 * 60 * 48)
    except signing.BadSignature:
        return HttpResponse("This confirmation link is invalid or expired.", status=400)
    subscriber = NewsletterSubscriber.objects.filter(email=email).first()
    if subscriber:
        subscriber.active = True
        subscriber.save(update_fields=["active"])
    return HttpResponse("Thank you. Your newsletter subscription is confirmed.", content_type="text/plain")


@require_GET
def healthcheck(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "unhealthy"}, status=503)
    return JsonResponse({"status": "ok", "service": "hope-mission-wagtail"})


@require_GET
def robots(request):
    if settings.HIM_STAGING:
        content = "User-agent: *\nDisallow: /\n"
    else:
        content = "User-agent: *\nAllow: /\nSitemap: " + request.build_absolute_uri("/sitemap.xml") + "\n"
    return HttpResponse(content, content_type="text/plain; charset=utf-8")
