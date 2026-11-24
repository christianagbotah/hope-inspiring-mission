"""Secure form handlers, opt-in confirmation and staging health endpoints."""
import hashlib
import hmac
import ipaddress
from datetime import timedelta
from urllib.parse import urlsplit

from django import forms
from django.conf import settings
from django.core import signing
from django.core.mail import send_mail
from django.db import connection, transaction
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_GET, require_POST, require_http_methods

from .models import Enquiry, NewsletterSubscriber, SubmissionAttempt, SupportClick, CampaignPage, SiteIdentity
from .mail_config import delivery_enabled, unsubscribe_link
from .lead_ops import follow_up_target
from wagtail.models import Site


class EnquiryForm(forms.Form):
    name = forms.CharField(max_length=120, min_length=2)
    email = forms.EmailField(max_length=180)
    phone = forms.CharField(max_length=40, required=False)
    subject = forms.CharField(max_length=180, required=False)
    organization = forms.CharField(max_length=180, required=False)
    interested_campaign = forms.ModelChoiceField(
        queryset=CampaignPage.objects.none(), required=False
    )
    referral_source = forms.ChoiceField(
        choices=Enquiry.SOURCE_CHOICES, required=False
    )
    outreach_campaign = forms.SlugField(max_length=80, required=False)
    message = forms.CharField(widget=forms.Textarea, min_length=10, max_length=4500)
    consent = forms.BooleanField(required=True)

    def __init__(self, *args, site=None, **kwargs):
        super().__init__(*args, **kwargs)
        # Wagtail's .public() inspects restriction tables immediately.
        # Build it at request time, never during Django URL/form import.
        campaign_qs = CampaignPage.objects.live().public()
        if site is not None:
            campaign_qs = campaign_qs.filter(path__startswith=site.root_page.path)
        else:
            campaign_qs = campaign_qs.none()
        self.fields["interested_campaign"].queryset = campaign_qs


class NewsletterForm(forms.Form):
    email = forms.EmailField(max_length=180)
    consent = forms.BooleanField(required=True)


def _safe_redirect(request, fallback):
    referer = request.headers.get("Referer", "")
    # Preserve a valid same-site public-page return URL (also used by the
    # newsletter on the homepage), but NEVER redirect to a POST-only API
    # endpoint after a visitor corrects an invalid enquiry submission.
    # Admin and private URLs are not public form landing destinations.
    referer_path = urlsplit(referer).path
    if (referer and url_has_allowed_host_and_scheme(
        referer, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ) and referer_path.startswith("/")
            and not referer_path.startswith((
                "/api/", "/admin/", "/django-admin/", "/documents/"
            ))):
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
    if kind not in ("contact", "volunteer", "partnership") or request.POST.get("website"):
        return HttpResponse("Invalid request", status=400)
    if not _throttle(request, "enquiry"):
        return HttpResponse("Too many requests; please try again later.", status=429)
    form = EnquiryForm(request.POST, site=Site.find_for_request(request))
    if not form.is_valid():
        from .enquiry_feedback import render_enquiry_errors
        return render_enquiry_errors(request, kind, form)
    data = form.cleaned_data
    enquiry = Enquiry.objects.create(
        kind=kind,
        name=data["name"].strip(),
        email=data["email"].lower().strip(),
        phone=data.get("phone", "").strip(),
        subject=data.get("subject", "").strip(),
        organization=data.get("organization", "").strip(),
        interested_campaign=data.get("interested_campaign") if kind == "partnership" else None,
        referral_source=data.get("referral_source") or "unattributed",
        outreach_campaign=data.get("outreach_campaign") or "",
        message=data["message"].strip(),
        follow_up_on=follow_up_target(timezone.localdate(),kind),
        mail_handoff_status="attempting" if delivery_enabled() else "disabled",
    )
    # The durable enquiry record is the source of truth even if SMTP fails.
    # Mail acceptance only means the configured SMTP handoff accepted the
    # message; this does not prove inbox receipt, reading, or spam placement.
    # Never store SMTP exception text (potential addresses/credentials).
    if enquiry.mail_handoff_status == "attempting":
        handoff_at = timezone.now()
        try:
            submitted = send_mail(
                subject=f"[Hope Mission] New {kind} enquiry #{enquiry.pk}",
                message=f"A new {kind} request has been received. Review it in Wagtail CMS (record {enquiry.pk}).",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.HIM_NOTIFICATION_EMAIL],
                fail_silently=False,
            )
            handoff_status = "accepted" if submitted == 1 else "failed"
        except Exception:
            handoff_status = "failed"
        Enquiry.objects.filter(pk=enquiry.pk).update(
            mail_handoff_status=handoff_status, mail_handoff_at=handoff_at,
        )
    fallback = {
        "contact": "/contact/", "volunteer": "/volunteer/",
        "partnership": "/partner-with-us/"
    }[kind]
    return redirect(_safe_redirect(request, fallback))


@require_POST
def subscribe_newsletter(request):
    if request.POST.get("website"):
        return HttpResponse("Invalid request", status=400)
    if not _throttle(request, "newsletter"):
        return HttpResponse("Too many requests; please try again later.", status=429)
    form = NewsletterForm(request.POST)
    if not form.is_valid():
        return HttpResponse("Please enter a valid email and provide consent.", status=400)
    if not delivery_enabled():
        return HttpResponse(
            "Newsletter subscriptions are temporarily unavailable while email delivery is configured.",
            status=503,
        )
    email = form.cleaned_data["email"].lower().strip()
    subscriber, created = NewsletterSubscriber.objects.get_or_create(
        email=email, defaults={"active": False}
    )
    if not subscriber.active:
        token = signing.dumps(email, salt="hope-newsletter-confirm-v1")
        confirm_link = request.build_absolute_uri(
            reverse("confirm_newsletter", kwargs={"token": token})
        )
        opt_out_link = unsubscribe_link(
            email, request.build_absolute_uri("/")
        )
        try:
            delivered = send_mail(
                subject="Confirm your Hope Inspiring Mission newsletter subscription",
                message=(
                    "To confirm you would like to receive updates, open this link "
                    "and select the confirmation button:\n"
                    + confirm_link
                    + "\n\nIf you did not request this, ignore the message."
                    + "\nTo opt out: " + opt_out_link
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[email],
                fail_silently=False,
            )
            if delivered != 1:
                raise RuntimeError("Email backend reported no delivered messages")
        except Exception:
            if created:
                subscriber.delete()
            return HttpResponse(
                "The confirmation email could not be delivered. Please try again later.",
                status=503,
            )
    return redirect(_safe_redirect(request, "/newsletter/"))


@require_http_methods(["GET", "POST"])
def confirm_newsletter(request, token):
    """A mail-security scanner GET must never activate a newsletter address.

    The signed 48-hour link opens a confirmation page. An explicit CSRF-
    protected POST is the only operation permitted to change subscription
    state. Do not disclose the subscriber email in the response.
    """
    try:
        email = signing.loads(
            token, salt="hope-newsletter-confirm-v1", max_age=60 * 60 * 48
        )
    except signing.BadSignature:
        email = None
    if not isinstance(email, str) or not email or len(email) > 180:
        response = HttpResponse(
            "This confirmation link is invalid or expired.", status=400
        )
    else:
        subscriber = NewsletterSubscriber.objects.filter(email=email).first()
        if subscriber is None:
            response = HttpResponse(
                "This confirmation link is invalid or expired.", status=400
            )
        elif request.method == "POST":
            NewsletterSubscriber.objects.filter(
                pk=subscriber.pk, active=False
            ).update(active=True)
            response = render(
                request, "mission/newsletter_confirmed.html",
                {"suppress_analytics": True, "canonical_url": request.build_absolute_uri("/newsletter/")},
            )
        else:
            response = render(
                request,
                "mission/confirm_newsletter.html",
                {
                    "already_confirmed": subscriber.active,
                    "suppress_analytics": True,
                    "canonical_url": request.build_absolute_uri("/newsletter/"),
                },
            )
    response["Cache-Control"] = "private, no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_http_methods(["GET", "POST"])
def unsubscribe_newsletter(request, token):
    """Require a positive confirmation action to avoid email-scanner unsubs."""
    try:
        email = signing.loads(token, salt="hope-newsletter-unsubscribe-v1")
    except signing.BadSignature:
        return HttpResponse("Invalid unsubscribe link.", status=400)
    if not isinstance(email, str) or not email or len(email) > 180:
        return HttpResponse("Invalid unsubscribe link.", status=400)
    if request.method == "POST":
        NewsletterSubscriber.objects.filter(email=email).update(active=False)
        response = HttpResponse(
            "Your email address is no longer subscribed to mission updates.",
            content_type="text/plain; charset=utf-8",
        )
    else:
        response = render(
            request, "mission/unsubscribe_newsletter.html",
            {"suppress_analytics": True, "canonical_url": request.build_absolute_uri("/newsletter/")},
        )
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response


@require_GET
def healthcheck(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        return JsonResponse({"status": "unhealthy"}, status=503)
    from .release_info import RUNNING_REVISION
    response = JsonResponse({
        "status": "ok",
        "service": "hope-mission-wagtail",
        "revision": RUNNING_REVISION,
    })
    response["Cache-Control"] = "no-store, max-age=0"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


@require_GET
def robots(request):
    if settings.HIM_STAGING:
        content = "User-agent: *\nDisallow: /\n"
    else:
        content = "User-agent: *\nAllow: /\nSitemap: " + request.build_absolute_uri("/sitemap.xml") + "\n"
    return HttpResponse(content, content_type="text/plain; charset=utf-8")


# A shared allowlist protects model validation and public redirects.
from .outbound import approved_support_url as _approved_support_url


@require_GET
def outgoing_support(request, channel, campaign_id=None):
    """Tracks an anonymous outbound CLICK, never a confirmed donation."""
    from wagtail.models import Site
    if channel not in ("paypal", "cashapp", "campaign"):
        return HttpResponse("Unknown donation channel", status=404)
    site = Site.find_for_request(request) or Site.objects.get(is_default_site=True)
    if channel == "campaign":
        campaign = get_object_or_404(
            CampaignPage.objects.live().public().filter(path__startswith=site.root_page.path),
            id=campaign_id,
        )
        target = campaign.verified_donation_url
    else:
        campaign = None
        identity = SiteIdentity.for_site(site)
        approved = (
            identity.paypal_approved if channel == "paypal"
            else identity.cashapp_approved
        )
        if not approved:
            return HttpResponse(
                "This donation channel is awaiting mission account verification. "
                "Please contact the organisation for current giving instructions.",
                status=503,
            )
        target = identity.paypal_url if channel == "paypal" else identity.cashapp_url
    if channel == "campaign" and not campaign.ready_for_giving:
        return HttpResponse("This campaign has not been approved for online donations.", status=503)
    if not target or not _approved_support_url(target):
        return HttpResponse(
            "Donation destination is not approved. Please contact the mission.",
            status=503
        )
    SupportClick.objects.create(channel=channel, campaign=campaign)
    response = redirect(target)
    response["Cache-Control"] = "no-store"
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response
